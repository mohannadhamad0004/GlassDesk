"""Reversible taskbar management. The watchdog is the sole writer of shell state."""

from dataclasses import dataclass
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Event, Thread
from time import monotonic, sleep


DEFAULT = "Windows Default"
AUTOHIDE = "Auto-hide Windows Taskbar"
ONLY = "GlassDesk Only"
MODES = (DEFAULT, AUTOHIDE, ONLY)

APPBAR_CALLBACK = 0x8000 + 0x73
EDGES = ("left", "top", "right", "bottom")


class AppBarData(C.Structure):
    _fields_ = [("size", W.DWORD), ("hwnd", W.HWND), ("callback", W.UINT),
                ("edge", W.UINT), ("rect", W.RECT), ("param", C.c_ssize_t)]


def appbar_message(message, data):
    import v08_native as n
    send = n.bind(n.shell, "SHAppBarMessage", C.c_size_t, W.DWORD, C.POINTER(AppBarData))
    return send(message, C.byref(data))


WORK_AREA_READY = "GlassDesk.WorkAreaReady"


def rect_tuple(rect):
    return (rect.left, rect.top, rect.right, rect.bottom)


@dataclass(frozen=True)
class Bar:
    key: str
    hwnd: int
    pid: int
    visible: bool


def journal_path():
    return Path(os.environ["LOCALAPPDATA"]) / "GlassDesk" / "taskbar-v09-recovery.json"


def log_event(event, **details):
    path = journal_path().with_name("taskbar-v09-watchdog.log")
    entry = dict(time=datetime.now(timezone.utc).isoformat(), pid=os.getpid(), event=event, **details)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # Recovery must still run if the diagnostics directory is full.


class ExplorerUnavailable(OSError):
    """The shell or the target tray was replaced during an update."""


@dataclass
class SentArea:
    request: tuple
    at: float
    tries: int = 0
    held: float = 0
    prompt: tuple = ()


class Lease:
    """Persist the original state before the first mutation, and on new displays."""

    def __init__(self, shell, path, clock=monotonic):
        self.shell = shell
        self.path = path
        self.clock = clock
        self.explorer_pid = None
        self.sent_areas = {}

    def write(self, snapshot):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False, encoding="utf-8") as file:
            temp = Path(file.name)
            try:
                json.dump(snapshot, file)
                file.flush()
                os.fsync(file.fileno())
            except BaseException:
                file.close()
                temp.unlink(missing_ok=True)
                raise
        try:
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)

    def enter(self, mode, dock=None):
        self.sent_areas.clear()
        if self.path.exists():
            self.restore()
        bars = self.shell.bars()
        if not bars:
            raise ExplorerUnavailable("Waiting for Windows Explorer to create the taskbar.")
        state = self.shell.state()
        snapshot = {"state": state, "bars": {bar.key: bar.visible for bar in bars}, "hide": mode == ONLY}
        if mode == ONLY and dock:
            snapshot["dock"] = dock
            snapshot["areas"] = {key: [screen, work] for key, (screen, work)
                                 in self.shell.monitor_areas().items()}
        self.write(snapshot)
        # Explorer reveals auto-hidden trays on edge hover, even after SW_HIDE.
        target_state = (state & ~1) if mode == ONLY else (state | 1)
        if target_state != state:
            self.shell.set_state(target_state)
        self.update(snapshot)
        if snapshot["hide"]:
            deadline = monotonic() + 2
            while any(bar.visible for bar in self.shell.bars()):
                if monotonic() >= deadline:
                    raise OSError("Explorer did not confirm that the taskbar was hidden.")
                sleep(.07)
                self.update(snapshot)
        return snapshot

    def update(self, snapshot):
        if not snapshot["hide"]:
            return
        bars = self.shell.bars()
        if not bars:
            raise ExplorerUnavailable("Waiting for Windows Explorer to recreate the taskbar.")
        new = {bar.key: bar.visible for bar in bars if bar.key not in snapshot["bars"]}
        if new:
            updated = {**snapshot, "bars": {**snapshot["bars"], **new}}
            self.write(updated)
            snapshot.update(updated)
        if bars[0].pid != self.explorer_pid:
            self.sent_areas.clear()
        if bars[0].pid != self.explorer_pid or any(bar.visible for bar in bars):
            # A fresh Explorer may load its saved auto-hide preference.
            state = self.shell.state()
            target = state & ~1
            if state != target:
                self.shell.set_state(target)
            self.explorer_pid = bars[0].pid
        for bar in bars:
            if bar.visible:
                self.shell.show(bar, False)

        if "areas" in snapshot:
            areas = self.shell.monitor_areas()
            added = {key: [screen, work] for key, (screen, work) in areas.items()
                     if key not in snapshot["areas"]}
            if added:
                snapshot["areas"].update(added)
                self.write(snapshot)
            target = self.shell.requested_area(*snapshot["dock"])
            if target:
                for key in self.sent_areas.keys() - areas.keys():
                    del self.sent_areas[key]
                for key, (screen, work) in areas.items():
                    desired = target if self.contains(screen, target) else screen
                    self.keep_area(key, (screen, desired), work)

    def keep_area(self, key, request, work):
        """Ask for the area, and ask again when Explorer takes it back later.

        Explorer reclaims its strip when it restarts, and sometimes after that.
        An area that was honored and then reclaimed is taken back at once, up to
        five times in 30 seconds. Requests are broadcast to all apps, so one that
        is not honored waits longer each time and settles at one a minute.
        """
        now, sent = self.clock(), self.sent_areas.get(key)
        if sent is None or sent.request != request:
            self.sent_areas.pop(key, None)
            sent = None
        if work == request[1]:
            if sent is not None:
                sent.held = sent.held or now
                if now - sent.held > 60:
                    sent.tries = 0
            return
        tries, prompt = 0, ()
        if sent is not None:
            tries, prompt = sent.tries + 1, tuple(at for at in sent.prompt if now - at < 30)
            if sent.held and len(prompt) < 5:
                tries, prompt = 0, (*prompt, now)
            elif now - sent.at < (min(30, 1.5 * 2 ** sent.tries) if sent.tries < 4 else 60):
                return
            log_event("work-area-reclaimed", work=work, wanted=request[1], tries=sent.tries)
        if sent is not None and getattr(self.shell, "guarded", False):
            self.shell.set_work_area(request[1], quiet=True)
        else:
            self.shell.set_work_area(request[1])
        self.sent_areas[key] = SentArea(request, now, tries, prompt=prompt)

    @staticmethod
    def contains(screen, area):
        return (screen[0] <= area[0] < area[2] <= screen[2] and
                screen[1] <= area[1] < area[3] <= screen[3])

    def restore(self):
        if not self.path.exists():
            return
        snapshot = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(snapshot, dict):
            raise ValueError("Invalid GlassDesk recovery journal.")
        state, bars, hide = (snapshot.get(key) for key in ("state", "bars", "hide"))
        if type(state) is not int or state not in range(4) or type(hide) is not bool or not isinstance(bars, dict):
            raise ValueError("Invalid GlassDesk recovery journal.")
        if any(type(value) is not bool for value in bars.values()):
            raise ValueError("Invalid taskbar visibility in recovery journal.")
        if "dock" in snapshot:
            hwnd, pid = snapshot["dock"]
            if type(hwnd) is not int or type(pid) is not int or min(hwnd, pid) <= 0:
                raise ValueError("Invalid dock AppBar in recovery journal.")
            # A dead HWND can still have an Explorer registration. Never remove a
            # live window belonging to a process that subsequently reused its handle.
            if "areas" not in snapshot and self.shell.owner(hwnd) in (0, pid):
                appbar_message(1, AppBarData(C.sizeof(AppBarData), hwnd))
        deadline = monotonic() + 2
        while True:
            try:
                self.shell.set_state(state)
                if not hide:
                    break
                current = self.shell.bars()
                if not current:
                    raise ExplorerUnavailable("Waiting for the taskbar during recovery.")
                changed = [bar for bar in current if bar.key in bars and bar.visible != bars[bar.key]]
                if not changed:
                    break
                for bar in changed:
                    self.shell.show(bar, bars[bar.key])
            except ExplorerUnavailable:
                pass
            if monotonic() >= deadline:
                raise OSError("Explorer has not confirmed taskbar recovery. Keep the recovery journal.")
            sleep(.08)
        if "areas" in snapshot:
            for key, (screen, work) in self.shell.monitor_areas().items():
                if key in snapshot["areas"]:
                    old_screen, old_work = snapshot["areas"][key]
                    desired = tuple(s + w - o for s, w, o in zip(screen, old_work, old_screen))
                    if self.contains(screen, desired) and work != desired:
                        self.shell.set_work_area(desired)
        self.path.unlink()


class WindowsTaskbar:
    guarded = True  # Real tray windows, which TrayGuard can watch.

    def __init__(self):
        import ctypes as C
        from ctypes import wintypes as W
        import v08_native as n

        n.enable_dpi()
        self.C, self.W, self.n, self.AppBar = C, W, n, AppBarData
        self.shell_window = n.bind(n.user, "GetShellWindow", n.P)
        self.class_name = n.bind(n.user, "GetClassNameW", n.I, n.P, W.LPWSTR, n.I)
        self.pid = n.bind(n.user, "GetWindowThreadProcessId", n.D, n.P, C.POINTER(n.D))
        self.is_visible = n.bind(n.user, "IsWindowVisible", n.BOOL, n.P)
        self.monitor_of = n.bind(n.user, "MonitorFromWindow", n.P, n.P, n.D)
        self.visibility = n.bind(n.user, "ShowWindowAsync", n.BOOL, n.P, n.I)
        self.appbar = n.bind(n.shell, "SHAppBarMessage", C.c_size_t, n.D, C.POINTER(AppBarData))

    def monitor_areas(self):
        areas = {}
        for device, handle in self.n.display_handles().items():
            info = self.n.Monitor(C.sizeof(self.n.Monitor))
            if self.n.get_monitor(handle, C.byref(info)):
                areas[device] = rect_tuple(info.monitor), rect_tuple(info.work)
        return areas

    def requested_area(self, hwnd, pid):
        if self.owner(hwnd) != pid:
            return None
        ready = self.n.bind(self.n.user, "GetPropW", W.HANDLE, W.HWND, W.LPCWSTR)
        rect = W.RECT()
        if ready(hwnd, WORK_AREA_READY) and self.n.user.GetWindowRect(W.HWND(hwnd), C.byref(rect)):
            return rect_tuple(rect)

    def set_work_area(self, area, quiet=False):
        # Re-read the target monitor at the write boundary, including on restore.
        # SPI_GETWORKAREA returns only the primary monitor's rectangle.
        left, top, right, bottom = area
        monitor = self.n.monitor_at(W.POINT((left + right) // 2, (top + bottom) // 2), 0)
        info = self.n.Monitor(C.sizeof(self.n.Monitor))
        if not monitor or not self.n.get_monitor(monitor, C.byref(info)):
            raise ExplorerUnavailable("The work-area monitor is no longer available.")
        if not Lease.contains(rect_tuple(info.monitor), area):
            raise ExplorerUnavailable("The work-area monitor changed during placement.")
        current = info.work
        if info.flags & 1:
            current = W.RECT()
            if not self.n.user.SystemParametersInfoW(0x0030, 0, C.byref(current), 0):
                raise C.WinError()
        before = rect_tuple(current)
        if before == area:
            return
        rect = W.RECT(*area)
        if quiet:
            # Without a broadcast Explorer has nothing to react to, so it keeps still.
            if not self.n.user.SystemParametersInfoW(0x002F, 0, C.byref(rect), 0):
                raise C.WinError()
            self.expand_windows(before, area)
            return
        if not self.n.user.SystemParametersInfoW(0x002F, 0, C.byref(rect), 2):
            raise C.WinError()
        # Explorer may synchronously reapply its hidden tray height in response
        # to the broadcast. Correct it once, without another settings broadcast.
        if not self.n.get_monitor(monitor, C.byref(info)) or not Lease.contains(rect_tuple(info.monitor), area):
            return
        actual = info.work
        if info.flags & 1:
            actual = W.RECT()
            if not self.n.user.SystemParametersInfoW(0x0030, 0, C.byref(actual), 0):
                return
        if rect_tuple(actual) != area:
            corrected = W.RECT(*area)
            if not self.n.user.SystemParametersInfoW(0x002F, 0, C.byref(corrected), 0):
                raise C.WinError()
            self.expand_windows(rect_tuple(actual), area)

    def expand_windows(self, before, area):
        """Give maximized windows the space that Explorer's strip had taken from them."""
        grown = area[0] <= before[0] and area[1] <= before[1] and area[2] >= before[2] and area[3] >= before[3]
        if not grown or not hasattr(self, "C"):
            return
        n = self.n
        zoomed = n.bind(n.user, "IsZoomed", n.BOOL, n.P)
        rect_of = n.bind(n.user, "GetWindowRect", n.BOOL, n.P, C.POINTER(W.RECT))
        move = n.bind(n.user, "SetWindowPos", n.BOOL, n.P, n.P, n.I, n.I, n.I, n.I, n.U)

        @C.WINFUNCTYPE(n.BOOL, n.P, W.LPARAM)
        def visit(hwnd, _):
            rect = W.RECT()
            if self.is_visible(hwnd) and zoomed(hwnd) and rect_of(hwnd, C.byref(rect)):
                frame = [edge - old for edge, old in zip(rect_tuple(rect), before)]
                if all(abs(border) <= 24 for border in frame):
                    left, top, right, bottom = (new + border for new, border in zip(area, frame))
                    # Keep the order and focus, and never wait for a busy app.
                    move(hwnd, None, left, top, right - left, bottom - top, 0x4 | 0x10 | 0x200 | 0x4000)
            return True

        n.bind(n.user, "EnumWindows", n.BOOL, type(visit), W.LPARAM)(visit, 0)

    def owner(self, hwnd):
        pid = self.n.D()
        self.pid(hwnd, self.C.byref(pid))
        return pid.value

    def kind(self, hwnd):
        buffer = self.C.create_unicode_buffer(256)
        self.class_name(hwnd, buffer, len(buffer))
        return buffer.value

    def bars(self):
        n, W = self.n, self.W
        shell_pid = self.owner(self.shell_window())
        if not shell_pid:
            return []
        displays = {handle: name for name, handle in n.display_handles().items()}
        bars = []
        # EnumWindows leaves the taskbar out while the Start menu is open, because
        # Windows moves it to a higher band. FindWindowEx still returns it.
        find = n.bind(n.user, "FindWindowExW", n.P, n.P, n.P, W.LPCWSTR, W.LPCWSTR)
        for kind in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            hwnd = None
            for _ in range(16):
                hwnd = find(None, hwnd, kind, None)
                if not hwnd:
                    break
                monitor = displays.get(self.monitor_of(hwnd, 2))
                if monitor and self.owner(hwnd) == shell_pid:
                    key = kind if kind == "Shell_TrayWnd" else f"{kind}|{monitor}"
                    bars.append(Bar(key, hwnd, shell_pid, bool(self.is_visible(hwnd))))
        return bars

    def show(self, bar, visible):
        if (self.owner(bar.hwnd) != bar.pid or self.owner(self.shell_window()) != bar.pid or
                self.kind(bar.hwnd) != bar.key.split("|", 1)[0]):
            return
        if not self.visibility(bar.hwnd, 4 if visible else 0):
            current = next((b for b in self.bars() if (b.hwnd, b.pid) == (bar.hwnd, bar.pid)), None)
            if current is None:
                raise ExplorerUnavailable("Explorer replaced the taskbar during a visibility request.")
            if current.visible != visible:
                raise OSError("Explorer refused a taskbar visibility request.")

    def data(self):
        primary = next((bar for bar in self.bars() if bar.key == "Shell_TrayWnd"), None)
        if primary is None or self.owner(primary.hwnd) != primary.pid:
            raise ExplorerUnavailable("The primary Windows taskbar is unavailable.")
        data = self.AppBar()
        data.size = self.C.sizeof(data)
        data.hwnd = primary.hwnd
        return data

    def state(self):
        return int(self.appbar(4, self.C.byref(self.data()))) & 3

    def set_state(self, state):
        if self.state() == state:
            return
        data = self.data()
        owner = self.owner(data.hwnd)
        data.param = state
        self.appbar(10, self.C.byref(data))
        deadline = monotonic() + 2
        while self.state() != state:
            if monotonic() >= deadline:
                if self.owner(self.shell_window()) != owner or self.data().hwnd != data.hwnd:
                    raise ExplorerUnavailable("Explorer replaced the taskbar during a state change.")
                raise OSError("Explorer did not confirm the taskbar state.")
            sleep(.05)


class TrayGuard:
    """Hide the taskbar as soon as Explorer shows it, instead of at the next poll."""

    CLASSES = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd")

    def __init__(self, shell):
        self.shell, self.active, self.thread_id = shell, False, 0
        self.thread = Thread(target=self.run, daemon=True)

    def start(self):
        self.active = True
        self.thread.start()

    def run(self):
        try:
            user = C.WinDLL("user32")
            callback = C.WINFUNCTYPE(None, W.HANDLE, W.DWORD, W.HWND, W.LONG, W.LONG, W.DWORD, W.DWORD)
            name = C.create_unicode_buffer(64)
            user.GetClassNameW.argtypes = W.HWND, W.LPWSTR, C.c_int
            user.ShowWindowAsync.argtypes = W.HWND, C.c_int
            user.SetWinEventHook.restype = W.HANDLE
            user.SetWinEventHook.argtypes = (W.DWORD, W.DWORD, W.HMODULE, callback, W.DWORD, W.DWORD, W.DWORD)
            user.UnhookWinEvent.argtypes = W.HANDLE,

            @callback
            def shown(_hook, _event, hwnd, item, child, _thread, _time):
                if self.active and hwnd and item == 0 and child == 0:
                    user.GetClassNameW(hwnd, name, len(name))
                    if name.value in self.CLASSES:
                        user.ShowWindowAsync(hwnd, 0)

            self.thread_id = C.WinDLL("kernel32").GetCurrentThreadId()
            hook = user.SetWinEventHook(0x8002, 0x8002, None, shown, 0, 0, 2)  # EVENT_OBJECT_SHOW, skip own process
            message = W.MSG()
            while self.active and user.GetMessageW(C.byref(message), None, 0, 0) > 0:
                user.DispatchMessageW(C.byref(message))
            if hook:
                user.UnhookWinEvent(hook)
        except (AttributeError, OSError, ValueError) as error:
            log_event("tray-guard-unavailable", reason=str(error))  # Polling still hides it.

    def stop(self):
        """Stop first, so recovery can show the taskbar again."""
        self.active = False
        if self.thread_id:
            C.WinDLL("user32").PostThreadMessageW(self.thread_id, 0x12, 0, 0)
        if self.thread.is_alive():
            self.thread.join(timeout=1)


class SessionHandles:
    def __init__(self, path):
        import ctypes as C
        import v08_native as n
        self.n = n
        self.k = C.WinDLL("kernel32", use_last_error=True)
        identity = hashlib.sha256(str(path.resolve()).casefold().encode()).hexdigest()[:24]
        name = "Local\\GlassDeskTaskbar-" + identity
        self.mutex = n.bind(self.k, "CreateMutexW", n.P, n.P, n.BOOL, n.W.LPCWSTR)(None, False, name)
        self.event = n.bind(self.k, "CreateEventW", n.P, n.P, n.BOOL, n.BOOL, n.W.LPCWSTR)(
            None, True, False, name + "-Restore")
        if not self.event or not self.mutex:
            self.close()
            raise OSError("Could not open the taskbar recovery controls.")
        self.wait = n.bind(self.k, "WaitForSingleObject", n.D, n.P, n.D)
        self.locked = False

    def lock(self, milliseconds):
        result = self.wait(self.mutex, milliseconds)
        if result not in (0, 0x80, 0x102):
            raise OSError(f"Could not check taskbar ownership (wait result {result}).")
        self.locked = result in (0, 0x80)
        return self.locked

    def signal(self, name):
        if not self.n.bind(self.k, name, self.n.BOOL, self.n.P)(self.event):
            raise OSError(f"{name} failed for the taskbar recovery event.")

    def close(self):
        if getattr(self, "locked", False):
            self.n.bind(self.k, "ReleaseMutex", self.n.BOOL, self.n.P)(self.mutex)
        for handle in (self.mutex, self.event):
            if handle:
                self.n.bind(self.k, "CloseHandle", self.n.BOOL, self.n.P)(handle)


def restore_now(signal=True):
    path = journal_path()
    handles = SessionHandles(path)
    try:
        if signal:
            log_event("restore-request", reason="Explicit taskbar recovery requested")
            handles.signal("SetEvent")
        if not handles.lock(5000 if signal else 0):
            if signal:
                raise OSError("The taskbar watchdog is busy. Try recovery again.")
            return
        if path.exists():
            Lease(WindowsTaskbar(), path).restore()
        handles.signal("ResetEvent")
    finally:
        handles.close()


def watchdog_running():
    handles = SessionHandles(journal_path())
    try:
        return not handles.lock(0)
    finally:
        handles.close()


def watchdog(mode, dock_hwnd=None):
    """EOF is delivered by Windows even if the app was forcibly terminated."""
    path = journal_path()

    def emit(event):
        log_event(event, mode=mode, parent_pid=os.getppid())
        try:
            print(event, flush=True)
        except OSError:
            pass  # The parent can disappear before restoration completes.

    handles = None
    try:
        handles = SessionHandles(path)
        if not handles.lock(0):
            emit("busy:Another GlassDesk instance is already managing the Windows taskbar.")
            return 1
        handles.signal("ResetEvent")
        stop = SimpleQueue()

        def wait_for_parent():
            try:
                data = os.read(sys.stdin.fileno(), 1)
                reason = "Stop requested" if data else "Parent pipe closed"
            except OSError as error:
                reason = f"Parent pipe disconnected: {error}"
            stop.put(reason)

        Thread(target=wait_for_parent, daemon=True).start()
        lease = Lease(WindowsTaskbar(), path)
        guard = None
        emergency = False
        try:
            # Logon tasks can start before the primary Explorer tray exists.
            while True:
                try:
                    snapshot = lease.enter(mode, (dock_hwnd, os.getppid()) if dock_hwnd else None)
                    break
                except ExplorerUnavailable:
                    if handles.wait(handles.event, 0) == 0:
                        emit("emergency")
                        return 0
                    try:
                        stop.get(timeout=.05)
                        return 0
                    except Empty:
                        pass
            emit("active")
            if mode == ONLY and getattr(lease.shell, "guarded", False):
                guard = TrayGuard(lease.shell)
                guard.start()
            waiting = False
            while True:
                try:
                    reason = stop.get(timeout=.25 if mode == ONLY else .75)
                    log_event("stopping", reason=reason, mode=mode)
                    break
                except Empty:
                    pass
                if handles.wait(handles.event, 0) == 0:
                    log_event("stopping", reason="Recovery event signaled", mode=mode)
                    emergency = True
                    break
                try:
                    lease.update(snapshot)
                except ExplorerUnavailable as error:
                    if not waiting:
                        emit(f"waiting:{error}")
                    waiting = True
                else:
                    if waiting:
                        emit("resumed")
                    waiting = False
        finally:
            if guard:
                guard.stop()
            try:
                lease.restore()
            except Exception as error:
                cause = error.__context__
                if cause:
                    raise OSError(f"{cause}. Taskbar recovery also failed: {error}") from error
                raise
            log_event("restored", mode=mode)
        if emergency:
            emit("emergency")
    except Exception as error:
        emit(f"error:{type(error).__name__}: {error}")
        return 1
    finally:
        if handles:
            handles.close()
    return 0


def unreserved_edge(screen):
    """Check actual Explorer state, including settings changed outside GlassDesk."""
    shell = WindowsTaskbar()
    left, top, right, bottom = screen
    monitor = shell.n.monitor_at(shell.W.POINT((left + right) // 2, (top + bottom) // 2), 2)
    bars = [bar for bar in shell.bars() if shell.monitor_of(bar.hwnd, 2) == monitor]
    if not bars:
        return False
    if not any(bar.visible for bar in bars):
        return True
    try:
        return bool(shell.state() & 1)
    except ExplorerUnavailable:
        return False


class Manager:
    def __init__(self, dock_hwnd=None):
        self.dock_hwnd = dock_hwnd
        self.work_area = None
        self.active = False
        self.process = None
        self.events = SimpleQueue()
        self.initial_state = Event()

    def set_work_area(self, area):
        import v08_native as n
        if self.work_area == area:
            return
        left, top, right, bottom = area
        if not n.set_pos(self.dock_hwnd, None, left, top, right-left, bottom-top, 0x14):
            raise C.WinError()
        ready = n.bind(n.user, "SetPropW", W.BOOL, W.HWND, W.LPCWSTR, W.HANDLE)
        if not ready(self.dock_hwnd, WORK_AREA_READY, 1):
            raise C.WinError()
        self.work_area = area

    def start(self, mode):
        self.stop()
        self.initial_state.clear()
        exe = Path(sys.executable).with_name("python.exe")
        args = [str(exe), "-B", str(Path(__file__).resolve()), mode]
        if mode == ONLY and self.dock_hwnd:
            args.append(str(self.dock_hwnd))
        process = self.process = subprocess.Popen(
            args,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)

        def listen():
            terminal = False
            diagnostic = ""
            for line in process.stdout:
                event = line.strip()
                if event not in ("active", "emergency", "resumed") and not event.startswith(("error:", "busy:", "waiting:")):
                    diagnostic = event or diagnostic
                    log_event("watchdog-output", watchdog_pid=process.pid, message=event)
                    continue
                terminal |= event == "emergency" or event.startswith(("error:", "busy:"))
                self.events.put((process, event))
                self.initial_state.set()
            code = process.wait()
            log_event("exit", watchdog_pid=process.pid, code=code, mode=mode)
            if not terminal:
                reason = f"Taskbar watchdog exited with code {code}."
                self.events.put((process, f"exit:{reason} {diagnostic}".rstrip()))
            self.initial_state.set()
            process.stdout.close()

        Thread(target=listen, daemon=True).start()

    def await_initial_state(self):
        # Never strand the recovery UI if Explorer is slow or unavailable.
        if self.initial_state.wait(2):
            event = self.event()
            if event and event != "active":
                self.events.put((self.process, event))

    def stop(self):
        self.active = False
        if self.work_area is not None:
            import v08_native as n
            n.bind(n.user, "RemovePropW", W.HANDLE, W.HWND, W.LPCWSTR)(self.dock_hwnd, WORK_AREA_READY)
            self.work_area = None
        if self.process:
            process = self.process
            if not process.stdin.closed:
                try:
                    os.write(process.stdin.fileno(), b"s")
                except OSError:
                    pass  # An already-exited watchdog has closed the pipe.
                finally:
                    process.stdin.close()
            code = process.wait(timeout=5)
            self.process = None
            if code and journal_path().exists():
                restore_now(signal=False)

    def event(self):
        while True:
            try:
                process, event = self.events.get_nowait()
            except Empty:
                return None
            if process is self.process:
                self.active = event in ("active", "resumed")
                return event


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in (AUTOHIDE, ONLY):
        sys.exit(2)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(watchdog(sys.argv[1], int(sys.argv[2]) if len(sys.argv) == 3 else None))
