"""Mute or leave a call from the dock without opening the calling app.

Known calling apps are controlled through Windows UI Automation, which presses
the app's own buttons in the background. Every other app falls back to the
Windows microphone switch, which silences the microphone for all apps.
"""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import logging
import ntpath
import re
import sys
from threading import Lock, Thread
from time import monotonic, sleep

import window_tracker


_log = logging.getLogger(__name__)
# Apps whose own call buttons are known. The value names the app in messages.
APPS = {"discord.exe": "Discord", "discordcanary.exe": "Discord", "discordptb.exe": "Discord",
        "zoom.exe": "Zoom", "ms-teams.exe": "Teams", "whatsapp.exe": "WhatsApp", "whatsapp.root.exe": "WhatsApp"}
MUTE = re.compile(r"^(un)?mute(?! (all|user|server|channel|chat|group|conversation|site|tab|notifications|@))(\b|$)", re.I)
# Zoom and Teams also list a Mute button for each person. These words mark your own.
OWN_MUTE = re.compile(r"^(un)?mute\b.*(\bmy\b|\bmic|alt\+a|ctrl\+|currently)", re.I)
LEAVE = re.compile(r"^(disconnect|leave( call| meeting)?|end( call)?|hang up)(\s*[(,].*)?$", re.I)
CONFIRM = re.compile(r"^leave (meeting|call)\b", re.I)
MUTED_MEMORY = 600  # Seconds to keep showing a call that is muted and stopped using the microphone
_BUTTON, _CHECK_BOX = 50000, 50002


def supported(path):
    return ntpath.basename(path).casefold() in APPS


def is_muted(name, toggled):
    """What a mute button says about the call. Unmute offers the opposite."""
    match = MUTE.match(name.strip())
    if not match:
        return None
    return bool(match[1]) or toggled is True


class Calls:
    """Which programs use the microphone now, and what was muted from the dock."""

    def __init__(self, defer, changed, *, clock=monotonic):
        self.defer, self.changed, self.clock = defer, changed, clock
        self.users = frozenset()
        self.system_muted = False
        self.muted = {}
        self.busy = set()

    def read(self):
        """Runs on the window scanner's thread."""
        if sys.platform != "win32":
            return frozenset(), False
        try:
            return microphone_state()
        except OSError as error:
            _log.debug("Microphone state unavailable: %s", error)
            return self.users, self.system_muted

    def update(self, state, windows):
        before = self.users, self.system_muted, dict(self.muted)
        if state is not None:
            self.users, self.system_muted = state
        running = {window_tracker.program(window.path) for window in windows}
        now = self.clock()
        self.muted = {program: since for program, since in self.muted.items()
                      if program in running | self.users and (program in self.users or now - since < MUTED_MEMORY)}
        return before != (self.users, self.system_muted, self.muted)

    def active(self, path):
        program = window_tracker.program(path)
        return program in self.users or program in self.muted

    def is_muted(self, path):
        return self.system_muted or window_tracker.program(path) in self.muted

    def set_muted(self, path, muted, done=None):
        program = window_tracker.program(path)

        def work():
            if supported(path) and not (self.system_muted and not muted):
                state = press_mute(path, muted)
                if state is not None:
                    return state, self.system_muted
            # Turning the microphone back on also undoes the fallback.
            set_microphone_muted(muted)
            if not muted and supported(path):
                state = press_mute(path, False)
                return bool(state), False
            return False, muted

        def finish(result):
            app_muted, self.system_muted = result
            if app_muted:
                self.muted[program] = self.clock()
            else:
                self.muted.pop(program, None)

        self._run(program, work, finish, done)

    def refresh(self, path):
        """Read the app's own mute button so the label starts out right."""
        if supported(path):
            program = window_tracker.program(path)

            def finish(state):
                if state:
                    self.muted.setdefault(program, self.clock())
                elif state is False:
                    self.muted.pop(program, None)

            self._run(program, lambda: read_mute(path), finish, None)

    def leave(self, path, done=None):
        program = window_tracker.program(path)

        def finish(left):
            if left:
                self.muted.pop(program, None)
                self.users -= {program}

        self._run(program, lambda: press_leave(path), finish, done)

    def _run(self, program, work, finish, done):
        if program in self.busy:
            return
        self.busy.add(program)

        def complete(result):
            self.busy.discard(program)
            if isinstance(result, Exception):
                _log.warning("Call control failed: %s", result)
                result = None
            elif result is not None:
                finish(result)
            self.changed()
            if done:
                done(result)

        def run():
            try:
                result = work()
            except Exception as error:
                result = error
            self.defer(complete, result)

        Thread(target=run, name="GlassDesk call control", daemon=True).start()


# Windows microphone -------------------------------------------------------------

_muted_by_us = set()


@contextmanager
def _recorders():
    from system_levels import _audio_devices, _com, _com_pointer, _invoke, _out
    with _com(), _audio_devices() as devices, _com_pointer() as collection:
        _invoke(devices, 3, (C.c_int, W.DWORD, _out), 1, 1, C.byref(collection))  # eCapture, active
        count = W.UINT()
        _invoke(collection, 3, (C.POINTER(W.UINT),), C.byref(count))
        yield collection, count.value


def _device_id(device):
    from system_levels import _invoke
    text = C.c_wchar_p()
    _invoke(device, 5, (C.POINTER(C.c_wchar_p),), C.byref(text))
    try:
        return text.value
    finally:
        C.windll.ole32.CoTaskMemFree(text)


def _process_path(pid):
    kernel = C.windll.kernel32
    handle = window_tracker.bind(kernel, "OpenProcess", [W.DWORD, W.BOOL, W.DWORD], W.HANDLE)(0x1000, False, pid)
    if not handle:
        return ""
    try:
        name, size = C.create_unicode_buffer(32768), W.DWORD(32768)
        read = window_tracker.bind(kernel, "QueryFullProcessImageNameW",
                                   [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)], W.BOOL)
        return name.value if read(handle, 0, name, C.byref(size)) else ""
    finally:
        window_tracker.bind(kernel, "CloseHandle", [W.HANDLE], W.BOOL)(handle)


def _sessions(device):
    """Process IDs that are recording from this device now."""
    from system_levels import _com_pointer, _guid, _invoke, _out, _ptr
    with _com_pointer() as manager, _com_pointer() as sessions:
        _invoke(device, 3, (_ptr, W.DWORD, _ptr, _out), _guid("77aa99a0-1bd6-484f-8bc7-2c654c9a9b6f"), 1, None,
                C.byref(manager))  # IAudioSessionManager2
        _invoke(manager, 5, (_out,), C.byref(sessions))
        count = C.c_int()
        _invoke(sessions, 3, (C.POINTER(C.c_int),), C.byref(count))
        for index in range(count.value):
            with _com_pointer() as control, _com_pointer() as details:
                _invoke(sessions, 4, (C.c_int, _out), index, C.byref(control))
                state, pid = C.c_int(), W.DWORD()
                _invoke(control, 3, (C.POINTER(C.c_int),), C.byref(state))
                if state.value != 1:
                    continue
                _invoke(control, 0, (_ptr, _out), _guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), C.byref(details))
                _invoke(details, 14, (C.POINTER(W.DWORD),), C.byref(pid))
                yield pid.value


@contextmanager
def _volume(device):
    from system_levels import _com_pointer, _guid, _invoke, _out, _ptr
    with _com_pointer() as endpoint:
        _invoke(device, 3, (_ptr, W.DWORD, _ptr, _out), _guid("5cdf2c82-841e-4546-9722-0cf74078229a"), 1, None,
                C.byref(endpoint))
        yield endpoint


def microphone_state():
    """Programs recording now, and whether every active microphone is muted."""
    from system_levels import _com_pointer, _invoke, _out
    users, mutes = set(), []
    with _recorders() as (collection, count):
        for index in range(count):
            with _com_pointer() as device:
                _invoke(collection, 4, (W.UINT, _out), index, C.byref(device))
                try:
                    pids = list(_sessions(device))
                except OSError:
                    pids = ()  # A virtual device can refuse to list its sessions.
                for path in filter(None, map(_process_path, pids)):
                    users.add(window_tracker.program(path))
                with _volume(device) as endpoint:
                    muted = W.BOOL()
                    _invoke(endpoint, 15, (C.POINTER(W.BOOL),), C.byref(muted))
                    mutes.append(bool(muted.value))
    return frozenset(users), bool(mutes) and all(mutes)


def set_microphone_muted(muted):
    """Mute every active microphone, or turn back on the ones muted here."""
    from system_levels import _com_pointer, _invoke, _out, _ptr
    with _recorders() as (collection, count):
        if not count:
            raise OSError("No microphone is connected.")
        for index in range(count):
            with _com_pointer() as device:
                _invoke(collection, 4, (W.UINT, _out), index, C.byref(device))
                identity = _device_id(device)
                with _volume(device) as endpoint:
                    before = W.BOOL()
                    _invoke(endpoint, 15, (C.POINTER(W.BOOL),), C.byref(before))
                    if muted and not before.value:
                        _muted_by_us.add(identity)
                    # Keep microphones off that the person had muted before.
                    if muted or not _muted_by_us or identity in _muted_by_us:
                        _invoke(endpoint, 14, (W.BOOL, _ptr), bool(muted), None)
    if not muted:
        _muted_by_us.clear()


# The app's own buttons, through UI Automation -----------------------------------

_automation_lock = Lock()


def _windows_of(path):
    """Every titled top-level window of a program, visible ones first."""
    user = C.windll.user32
    target, paths, found = window_tracker.program(path), {}, []
    pid_of = window_tracker.bind(user, "GetWindowThreadProcessId", [W.HWND, C.POINTER(W.DWORD)], W.DWORD)
    length = window_tracker.bind(user, "GetWindowTextLengthW", [W.HWND], C.c_int)
    visible = window_tracker.bind(user, "IsWindowVisible", [W.HWND], W.BOOL)

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(hwnd, _):
        if length(hwnd):
            pid = W.DWORD()
            pid_of(hwnd, C.byref(pid))
            if pid.value not in paths:
                paths[pid.value] = _process_path(pid.value)
            if paths[pid.value] and window_tracker.program(paths[pid.value]) == target:
                found.append((not visible(hwnd), len(found), int(hwnd)))
        return True

    window_tracker.bind(user, "EnumWindows", [type(visit), W.LPARAM], W.BOOL)(visit, 0)
    return [hwnd for _, _, hwnd in sorted(found)]


class _Button:
    def __init__(self, element):
        self.element = element

    def _pattern(self, identity):
        from system_levels import _com_pointer, _invoke, _out
        pointer = _com_pointer()
        found = pointer.__enter__()
        try:
            _invoke(self.element, 16, (C.c_int, _out), identity, C.byref(found))
        except OSError:
            pass
        return pointer, found

    def toggled(self):
        from system_levels import _invoke
        holder, pattern = self._pattern(10015)
        try:
            if not pattern:
                return None
            state = C.c_int()
            _invoke(pattern, 4, (C.POINTER(C.c_int),), C.byref(state))
            return state.value == 1
        finally:
            holder.__exit__(None, None, None)

    def press(self):
        from system_levels import _invoke
        for identity, slot in ((10000, 3), (10015, 3), (10018, 4)):  # Invoke, Toggle, default action
            holder, pattern = self._pattern(identity)
            try:
                if pattern:
                    _invoke(pattern, slot, ())
                    return True
            except OSError:
                continue
            finally:
                holder.__exit__(None, None, None)
        return False


@contextmanager
def _automation():
    from system_levels import _com, _instance
    with _automation_lock, _com(), _instance("ff48dba4-60ef-4201-aa87-54103eef594e",
                                             "30cbe57d-d9d0-452a-ab13-7ac5ac4825ee") as automation:
        yield automation


def _find(automation, hwnd, words, pattern, use):
    """Call use(name, button) for the first enabled button whose name matches."""
    from system_levels import _Variant, _VT_BSTR, _bstr, _com_pointer, _free_string, _invoke, _out, _ptr
    with _com_pointer() as root:
        _invoke(automation, 6, (_ptr, _out), hwnd, C.byref(root))
        if not root:
            return None
        for word in words:
            with _bstr(word) as text, _com_pointer() as condition, _com_pointer() as matches:
                value = _Variant()
                value.type, value.value.string = _VT_BSTR, text
                # UIA_NamePropertyId, ignoring case and matching a part of the name.
                _invoke(automation, 24, (C.c_int, _Variant, C.c_int, _out), 30005, value, 3, C.byref(condition))
                _invoke(root, 6, (C.c_int, _ptr, _out), 4, condition, C.byref(matches))
                count = C.c_int()
                if matches:
                    _invoke(matches, 3, (C.POINTER(C.c_int),), C.byref(count))
                for index in range(count.value):
                    with _com_pointer() as element:
                        _invoke(matches, 4, (C.c_int, _out), index, C.byref(element))
                        kind, name = C.c_int(), _ptr()
                        _invoke(element, 21, (C.POINTER(C.c_int),), C.byref(kind))
                        _invoke(element, 23, (_out,), C.byref(name))
                        label = C.wstring_at(name.value).strip() if name else ""
                        _free_string(name)
                        if kind.value in (_BUTTON, _CHECK_BOX) and pattern.match(label):
                            return use(label, _Button(element))
    return None


def _search(path, words, patterns, use, seconds):
    """Electron apps build their accessibility tree on first use, so try for a moment."""
    with _automation() as automation:
        end = monotonic() + seconds
        while True:
            for hwnd in _windows_of(path)[:6]:
                for pattern in patterns:
                    try:
                        result = _find(automation, hwnd, words, pattern, use)
                    except OSError as error:
                        _log.debug("UI Automation skipped a window: %s", error)
                        break
                    if result is not None:
                        return result
            if monotonic() >= end:
                return None
            sleep(.2)


def read_mute(path):
    """True or False for a call button that was found, otherwise None."""
    return _search(path, ("mute",), (OWN_MUTE, MUTE), lambda name, button: is_muted(name, button.toggled()), 1.5)


def press_mute(path, muted):
    """Bring the app's own mute button to this state. None when it has no such button."""
    def use(name, button):
        if is_muted(name, button.toggled()) != muted and not button.press():
            return None
        return muted

    return _search(path, ("mute",), (OWN_MUTE, MUTE), use, 2.5)


def press_leave(path):
    """Press Leave, and the confirmation that Zoom shows after it."""
    if not supported(path):
        return False
    if not _search(path, ("disconnect", "leave", "end", "hang up"), (LEAVE,), lambda _name, button: button.press(), 2.5):
        return False
    if APPS[ntpath.basename(path).casefold()] == "Zoom":
        _search(path, ("leave",), (CONFIRM,), lambda _name, button: button.press(), 2)
    return True
