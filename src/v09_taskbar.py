"""Reversible taskbar management. The watchdog is the sole writer of shell state."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Thread
from time import monotonic, sleep


DEFAULT = "Windows Default"
AUTOHIDE = "Auto-hide Windows Taskbar"
ONLY = "GlassDesk Only"
MODES = (DEFAULT, AUTOHIDE, ONLY)


@dataclass(frozen=True)
class Bar:
    key: str
    hwnd: int
    pid: int
    visible: bool


def journal_path():
    return Path(os.environ["LOCALAPPDATA"]) / "GlassDesk" / "taskbar-v09-recovery.json"


class Lease:
    """Persist the original state before the first mutation, and on new displays."""

    def __init__(self, shell, path):
        self.shell = shell
        self.path = path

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

    def enter(self, mode):
        if self.path.exists():
            self.restore()
        bars = self.shell.bars()
        if not bars:
            raise OSError("Windows taskbar is unavailable.")
        state = self.shell.state()
        snapshot = {"state": state, "bars": {bar.key: bar.visible for bar in bars}, "hide": mode == ONLY}
        self.write(snapshot)
        if not state & 1:
            self.shell.set_state(state | 1)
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
        new = {bar.key: bar.visible for bar in bars if bar.key not in snapshot["bars"]}
        if new:
            snapshot["bars"].update(new)
            self.write(snapshot)
        for bar in bars:
            if bar.visible:
                self.shell.show(bar, False)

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
        self.shell.set_state(state)
        if hide:
            deadline = monotonic() + 2
            while True:
                changed = [bar for bar in self.shell.bars()
                           if bar.key in bars and bar.visible != bars[bar.key]]
                if not changed:
                    break
                if monotonic() >= deadline:
                    raise OSError("Explorer has not confirmed taskbar visibility. Keep the recovery journal.")
                for bar in changed:
                    self.shell.show(bar, bars[bar.key])
                sleep(.08)
        self.path.unlink()


class WindowsTaskbar:
    def __init__(self):
        import ctypes as C
        from ctypes import wintypes as W
        import v08_native as n

        class AppBar(C.Structure):
            _fields_ = [("size", n.D), ("hwnd", n.P), ("callback", n.U),
                        ("edge", n.U), ("rect", W.RECT), ("param", n.L)]

        self.C, self.W, self.n, self.AppBar = C, W, n, AppBar
        self.shell_window = n.bind(n.user, "GetShellWindow", n.P)
        self.class_name = n.bind(n.user, "GetClassNameW", n.I, n.P, W.LPWSTR, n.I)
        self.pid = n.bind(n.user, "GetWindowThreadProcessId", n.D, n.P, C.POINTER(n.D))
        self.is_visible = n.bind(n.user, "IsWindowVisible", n.BOOL, n.P)
        self.monitor_of = n.bind(n.user, "MonitorFromWindow", n.P, n.P, n.D)
        self.visibility = n.bind(n.user, "ShowWindowAsync", n.BOOL, n.P, n.I)
        self.appbar = n.bind(n.shell, "SHAppBarMessage", C.c_size_t, n.D, C.POINTER(AppBar))

    def owner(self, hwnd):
        pid = self.n.D()
        self.pid(hwnd, self.C.byref(pid))
        return pid.value

    def kind(self, hwnd):
        buffer = self.C.create_unicode_buffer(256)
        self.class_name(hwnd, buffer, len(buffer))
        return buffer.value

    def bars(self):
        C, n, W = self.C, self.n, self.W
        shell_pid = self.owner(self.shell_window())
        if not shell_pid:
            return []
        displays = {handle: name for name, handle in n.display_handles().items()}
        bars = []
        callback = C.WINFUNCTYPE(n.BOOL, n.P, W.LPARAM)

        @callback
        def visit(hwnd, _):
            kind = self.kind(hwnd)
            if kind in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd") and self.owner(hwnd) == shell_pid:
                monitor = displays.get(self.monitor_of(hwnd, 2))
                if monitor:
                    key = "Shell_TrayWnd" if kind == "Shell_TrayWnd" else f"{kind}|{monitor}"
                    bars.append(Bar(key, hwnd, shell_pid, bool(self.is_visible(hwnd))))
            return True

        n.bind(n.user, "EnumWindows", n.BOOL, callback, W.LPARAM)(visit, 0)
        return bars

    def show(self, bar, visible):
        if (self.owner(bar.hwnd) != bar.pid or self.owner(self.shell_window()) != bar.pid or
                self.kind(bar.hwnd) != bar.key.split("|", 1)[0]):
            return
        if not self.visibility(bar.hwnd, 4 if visible else 0):
            raise OSError("Explorer refused a taskbar visibility request.")

    def data(self):
        primary = next((bar for bar in self.bars() if bar.key == "Shell_TrayWnd"), None)
        if primary is None or self.owner(primary.hwnd) != primary.pid:
            raise OSError("The primary Windows taskbar is unavailable.")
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
        data.param = state
        self.appbar(10, self.C.byref(data))
        deadline = monotonic() + 2
        while self.state() != state:
            if monotonic() >= deadline:
                raise OSError("Explorer did not confirm the taskbar state.")
            sleep(.05)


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
        self.locked = self.wait(self.mutex, milliseconds) in (0, 0x80)
        return self.locked

    def signal(self, name):
        self.n.bind(self.k, name, self.n.BOOL, self.n.P)(self.event)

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


def watchdog(mode):
    """EOF is delivered by Windows even if the app was forcibly terminated."""
    path = journal_path()
    handles = SessionHandles(path)
    try:
        if not handles.lock(0):
            raise OSError("Another GlassDesk instance manages the Windows taskbar.")
        handles.signal("ResetEvent")
        stop = SimpleQueue()
        Thread(target=lambda: (os.read(sys.stdin.fileno(), 1), stop.put(True)), daemon=True).start()
        lease = Lease(WindowsTaskbar(), path)
        emergency = False
        try:
            snapshot = lease.enter(mode)
            print("active", flush=True)
            while True:
                try:
                    stop.get(timeout=.25 if mode == ONLY else .75)
                    break
                except Empty:
                    pass
                if handles.wait(handles.event, 0) == 0:
                    emergency = True
                    break
                lease.update(snapshot)
        finally:
            lease.restore()
        if emergency:
            print("emergency", flush=True)
    except (OSError, ValueError) as error:
        print("error:" + str(error), flush=True)
        return 1
    finally:
        handles.close()
    return 0


class Manager:
    def __init__(self):
        self.process = None
        self.events = SimpleQueue()

    def start(self, mode):
        self.stop()
        exe = Path(sys.executable).with_name("python.exe")
        process = self.process = subprocess.Popen(
            [str(exe), "-B", str(Path(__file__).resolve()), mode],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)

        def listen():
            for line in process.stdout:
                self.events.put((process, line.strip()))
            self.events.put((process, "exit"))
            process.stdout.close()

        Thread(target=listen, daemon=True).start()

    def stop(self):
        if self.process:
            process = self.process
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
                return event


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in (AUTOHIDE, ONLY):
        sys.exit(2)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(watchdog(sys.argv[1]))
