"""Send native mouse and keyboard input for Windows QA."""

import ctypes as C
from ctypes import wintypes as W
import time

from .display import bind


class MouseInput(C.Structure):
    _fields_ = [
        ("dx", W.LONG), ("dy", W.LONG), ("data", W.DWORD), ("flags", W.DWORD),
        ("time", W.DWORD), ("extra", C.c_size_t),
    ]


class KeyboardInput(C.Structure):
    _fields_ = [
        ("key", W.WORD), ("scan", W.WORD), ("flags", W.DWORD),
        ("time", W.DWORD), ("extra", C.c_size_t),
    ]


class InputData(C.Union):
    _fields_ = [("mouse", MouseInput), ("keyboard", KeyboardInput)]


class Input(C.Structure):
    _fields_ = [("type", W.DWORD), ("data", InputData)]


class NativePointer:
    def __init__(self, desktop):
        user = desktop.user
        self.send_input = bind(user, "SendInput", W.UINT, W.UINT, C.POINTER(Input), C.c_int)
        self.window_at = bind(user, "WindowFromPoint", W.HWND, W.POINT)
        self.root = bind(user, "GetAncestor", W.HWND, W.HWND, W.UINT)
        metric = bind(user, "GetSystemMetrics", C.c_int, C.c_int)
        self.virtual_screen = tuple(metric(index) for index in (76, 77, 78, 79))

    def _send(self, *inputs):
        events = (Input * len(inputs))(*inputs)
        if self.send_input(len(events), events, C.sizeof(Input)) != len(events):
            raise C.WinError(C.get_last_error())

    def mouse(self, flags, x=0, y=0):
        self._send(Input(0, InputData(mouse=MouseInput(x, y, 0, flags))))

    def key(self, key):
        self.chord((key,))

    def chord(self, keys):
        keys = tuple(keys)
        if not keys:
            return
        events = [Input(1, InputData(keyboard=KeyboardInput(key))) for key in keys]
        events.extend(Input(1, InputData(keyboard=KeyboardInput(key, 0, 2)))
                      for key in reversed(keys))
        self._send(*events)

    def move(self, point):
        x, y = point
        left, top, width, height = self.virtual_screen
        if not (left <= x < left + width and top <= y < top + height):
            raise ValueError(f"Pointer point {point} is outside the virtual screen")
        # SendInput's absolute coordinates address the whole virtual desktop.
        self.mouse(0xC001, ((x - left) * 65536 + width // 2) // width,
                   ((y - top) * 65536 + height // 2) // height)

    def require_target(self, window, point):
        hit = self.window_at(W.POINT(*point))
        if not hit or self.root(hit, 2) != window:  # GA_ROOT
            raise RuntimeError(f"Point {point} no longer belongs to QA window {window}")

    def click(self, window, point, *, right=False):
        self.move(point)
        self.require_target(window, point)
        down, up = (8, 16) if right else (2, 4)
        try:
            self.mouse(down)
        finally:
            self.mouse(up)

    def drag(self, source, start, target, end):
        self.require_target(target, end)
        self.move(start)
        self.require_target(source, start)
        try:
            self.mouse(2)
            time.sleep(0.16)
            for step in range(1, 25):
                self.move(tuple(round(a + (b - a) * step / 24) for a, b in zip(start, end)))
                time.sleep(0.03)
            time.sleep(0.4)
            self.require_target(target, end)
        except BaseException:
            self.key(0x1B)  # Cancel the active OLE drag before releasing the button.
            raise
        finally:
            self.mouse(4)
