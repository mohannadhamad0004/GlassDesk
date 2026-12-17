"""Optional native glass menu for Windows session and power actions."""
import ctypes
from functools import partial
import os
from pathlib import Path
import subprocess
from tkinter import messagebox

import dock_items
import v08_native as native


ACTIONS = ("Lock", "Sleep", "Restart", "Shut down", "Sign out")
SWITCH = {"Restart": "/r", "Shut down": "/s", "Sign out": "/l"}


def execute(action):
    if action == "Lock":
        ok = ctypes.WinDLL("user32", use_last_error=True).LockWorkStation()
    elif action == "Sleep":
        suspend = ctypes.WinDLL("powrprof", use_last_error=True).SetSuspendState
        suspend.argtypes = [ctypes.c_ubyte] * 3
        suspend.restype = ctypes.c_ubyte
        ok = suspend(False, False, False)
    else:
        program = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
        args = [str(program), SWITCH[action]]
        if action != "Sign out":
            args.extend(["/t", "0"])
        subprocess.run(args, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


class PowerMenu:
    def __init__(self, dock, anchor):
        self.dock, self.desktop = dock, dock.desktop
        self.anchor = anchor
        self.timer = None
        self.surface = native.Surface("GlassDesk Power", self.paint, role="dock")
        self.surface.ui_actions = self.desktop.native_actions
        self.surface.adapt_tint = True
        self.keys = native.bind(native.user, "GetAsyncKeyState", ctypes.c_short, native.I)
        self.was_down = bool(self.keys(1) & 0x8000)

    def show(self):
        surface, dock = self.surface, self.dock.surface
        surface.style(*dock.appearance)
        surface.animation_speed = self.desktop.cfg["animation_speed"]
        scale = dock.scale
        w, h = 188, 32 + len(ACTIONS) * 36
        left, top, right, bottom = self.desktop.area
        a, b, c, d = self.anchor
        x, y = (a + c - w * scale) / 2, (b + d - h * scale) / 2
        dx, dy, dw, dh = dock.position
        edge = self.desktop.cfg["dock_position"]
        gap = round(6 * scale)
        if edge in ("top", "bottom"):
            y = dy + dh + gap if edge == "top" else dy - h * scale - gap
        else:
            x = dx + dw + gap if edge == "left" else dx - w * scale - gap
        surface.place(round(max(left, min(x, right - w * scale))),
                      round(max(top, min(y, bottom - h * scale))), w, h, scale, True)
        self.watch()

    def watch(self):
        self.timer = None
        x, y = native.cursor()
        l, t, w, h = self.surface.position
        down = bool(self.keys(1) & 0x8000)
        outside = down and not self.was_down and not (l <= x < l + w and t <= y < t + h)
        if outside or self.keys(27) < 0 or not self.dock.surface.visible or not self.desktop.cfg.get("dock_power"):
            self.close()
            return
        self.was_down = down
        self.timer = self.dock.root.after(32, self.watch)

    def paint(self, surface, canvas):
        from v08_dock import paint_control_plate

        for index, action in enumerate(ACTIONS):
            label = action + "…" if action in ("Shut down", "Restart") else action
            y = 16 + 36 * index
            paint_control_plate(surface, canvas, (16, y, 156, 34))
            self.desktop.button(canvas, 16, y, 156, 34, label,
                                partial(self.choose, action), surface)

    def choose(self, action):
        if self.dock.power_menu is not self:
            return
        self.close()
        if action in ("Restart", "Shut down") and not messagebox.askyesno(
                "GlassDesk Power", f"{action} this PC now?", default="no", parent=self.dock.root):
            return
        self.dock.worker.submit(partial(execute, action), partial(self.completed, action))

    def completed(self, action, result):
        if isinstance(result, Exception):
            messagebox.showerror("GlassDesk Power", f"{action} failed. {result}", parent=self.dock.root)

    def close(self):
        if self.timer is not None:
            self.dock.root.after_cancel(self.timer)
            self.timer = None
        self.dock.power_menu = None
        self.surface.close()


def open_menu(dock, item, anchor):
    if getattr(dock, "power_menu", None) is not None:
        dock.power_menu.close()
        return
    dock.power_menu = PowerMenu(dock, anchor)
    dock.power_menu.show()


def register():
    dock_items.register_kind("power", activate=open_menu)
