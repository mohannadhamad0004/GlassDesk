"""Hide summoned overlays when the person clicks another program's window."""

import ntpath
import sys
from time import monotonic

import v08_native as native
import window_tracker

# Clicks here do not count: the bare desktop, where the widgets are, and the Windows taskbar.
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
                 "TopLevelWindowForOverflowXamlIsland"}
_paths = {}


def buttons():
    """(held now, clicked since the last call) for the left and right mouse buttons."""
    read = native.bind(native.user, "GetAsyncKeyState", native.C.c_short, native.I)
    states = [read(1), read(2)]
    return any(state < 0 for state in states), any(state & 1 for state in states)


def _root(hwnd):
    return native.bind(native.user, "GetAncestor", native.P, native.P, native.U)(hwnd, 2) or hwnd


def window_under_pointer():
    point = native.W.POINT(*native.cursor())
    hwnd = native.bind(native.user, "WindowFromPoint", native.P, native.W.POINT)(point)
    return _root(hwnd) if hwnd else None


def foreground_window():
    return native.bind(native.user, "GetForegroundWindow", native.P)()


def foreign(hwnd):
    """Whether this window belongs to another program, not to GlassDesk or the desktop itself."""
    if not hwnd:
        return False
    name = native.C.create_unicode_buffer(256)
    native.bind(native.user, "GetClassNameW", native.I, native.P, native.W.LPWSTR, native.I)(hwnd, name, len(name))
    if name.value in SHELL_CLASSES:
        return False
    pid = native.D()
    native.bind(native.user, "GetWindowThreadProcessId", native.D, native.P, native.C.POINTER(native.D))(
        hwnd, native.C.byref(pid))
    if (hwnd, pid.value) not in _paths:
        from call_controls import _process_path
        if len(_paths) > 200:
            _paths.clear()
        _paths[hwnd, pid.value] = window_tracker.key(_process_path(pid.value))
    # Settings and Studio are separate processes in the same runtime folder.
    return ntpath.dirname(_paths[hwnd, pid.value]) != ntpath.dirname(window_tracker.key(sys.executable))


class ClickAway:
    """Turns polled mouse state into one answer: did a click land on another program?

    A click counts when the button is released, so a file can still be dragged
    from another window onto the island or the dock.
    """

    PAUSE = .2  # Seconds without a poll that mean a GlassDesk menu or dialog was open

    def __init__(self, clock=monotonic):
        self.clock, self.last = clock, 0
        self.reset()

    def reset(self):
        self.ready = False
        self.pressed_on = None  # Where the held button went down: another program or not
        self.front = None

    def poll(self):
        held, clicked = buttons()
        front = foreground_window()
        now, before = self.clock(), self.last
        self.last = now
        if not self.ready or now - before > self.PAUSE:
            # Clear what happened before GlassDesk opened, or while its own menu took the clicks.
            self.ready, self.front = True, front
            self.pressed_on = False if held else None
            return False
        moved_front, self.front = front != self.front, front
        if held:
            if self.pressed_on is None:
                self.pressed_on = foreign(window_under_pointer())
            return False
        started, self.pressed_on = self.pressed_on, None
        if started is None and not clicked:
            # Windows hides clicks in administrator windows. Their window still comes forward.
            return bool(moved_front and front and _root(front) == window_under_pointer() and foreign(_root(front)))
        return started is not False and foreign(window_under_pointer())
