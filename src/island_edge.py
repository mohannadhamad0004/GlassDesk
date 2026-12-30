"""Island edge hit testing, foreground exclusions and explicit-city weather."""
import ctypes
from pathlib import PureWindowsPath
from time import monotonic

from desktop_common import edge_position
import v08_native as native


def protected_foreground(area, windows=()):
    if native.fullscreen_on(area):
        return True
    hwnd = native.bind(native.user, "GetForegroundWindow", native.P)()
    if not hwnd:
        return False
    for window in windows:
        if window.hwnd == hwnd and PureWindowsPath(window.path).name.casefold() in {
            "acrord32.exe", "acrobat.exe", "sumatrapdf.exe", "foxitpdfreader.exe",
            "pdfxedit.exe", "vlc.exe", "mpv.exe",
        }:
            return True
    title = ctypes.create_unicode_buffer(1024)
    native.bind(native.user, "GetWindowTextW", native.I, native.P, native.W.LPWSTR, native.I)(
        hwnd, title, len(title))
    return any(term in title.value.casefold() for term in (
        "youtube", ".pdf", "adobe acrobat", "sumatrapdf", "foxit pdf", "pdf-xchange"))


def edge_bounds(area, scale, edge, align):
    width, height = (160, 4) if edge in ("top", "bottom") else (4, 160)
    x, y = edge_position(area, scale, width, height, edge, align, inset=0)
    return x, y, round(width * scale), round(height * scale)


def edge_hit(area, scale, edge, align, cursor):
    x, y, width, height = edge_bounds(area, scale, edge, align)
    return x <= cursor[0] < x + width and y <= cursor[1] < y + height


CONTROL_PANELS = ("toggles", "shelf", "wifi", "bluetooth", "weather")


class EdgeReveal:
    def __init__(self, host):
        self.host = host
        self.visible = False
        self.edge_active = False
        self.deadline = 0
        self.opened_controls = False
        self.timer = host.root.after(80, self.tick)

    def notify(self):
        self.deadline = monotonic() + 2

    def tick(self):
        host, desktop = self.host, self.host.desktop
        cfg = desktop.cfg
        enabled = desktop.running and desktop.summoned and cfg["notch"]
        mode = cfg.get("island_trigger", "Always visible")
        blocked = True
        now = monotonic()
        drop_bounds = indicator = None
        shelf = host._panels.get("shelf") if cfg.get("island_shelf", True) else None
        count = len(shelf.paths) if shelf else 0
        if enabled:
            point = native.cursor()
            edge = "top" if host.style() == "notch" else cfg["island_edge"]
            monitor = native.monitor_at(native.W.POINT((desktop.area[0] + desktop.area[2]) // 2,
                                                       (desktop.area[1] + desktop.area[3]) // 2), 2)
            info = native.Monitor(ctypes.sizeof(native.Monitor))
            area = desktop.area
            if native.get_monitor(monitor, ctypes.byref(info)):
                r = info.monitor
                area = r.left, r.top, r.right, r.bottom
            at_edge = edge_hit(area, desktop.scale, edge, cfg["island_align"], point)
            # Reading and fullscreen rules suppress passive notifications, not
            # a deliberate gesture after the user has summoned GlassDesk.
            manual = (cfg.get("on_demand", False) and mode == "Edge and alerts"
                      and (at_edge or self.edge_active))
            blocked = not manual and protected_foreground(desktop.area, desktop.window_list)
        if not blocked:
            if mode != "Always visible" and shelf:
                drop_bounds = edge_bounds(area, desktop.scale, edge, cfg["island_align"])
            over_shelf = False
            if count and mode != "Always visible":
                width, height = 38 + 8 * len(str(count)), 22
                x, y = edge_position(area, desktop.scale, width, height, "top", cfg["island_align"], inset=0)
                indicator = (x, y, round(width * desktop.scale), round(height * desktop.scale))
                # The counter is hidden under an open Island. Keep the very
                # edge available for controls even when the shelf has items.
                over_shelf = (not self.visible and (not at_edge or mode != "Edge and alerts")
                              and x <= point[0] < x + indicator[2] and y <= point[1] < y + indicator[3])
                at_edge |= over_shelf
            pressed = native.bind(native.user, "GetAsyncKeyState", ctypes.c_short, native.I)(1) < 0
            near_top = (area[1] <= point[1] < area[1] + round(24 * desktop.scale)
                        and area[0] <= point[0] < area[2])
            dragging = pressed and (at_edge or near_top)
            trigger = (at_edge and (mode == "Edge and alerts" or bool(count))) or (shelf and dragging)
            inside = False
            if host.surface.visible:
                x, y, w, h = host.surface.position
                inside = x <= point[0] < x + w and y <= point[1] < y + h
            scrubbing = getattr(host._panels.get(host.current()), "scrubbing", None)
            holding = (shelf and (shelf.dragging or host.shelf_drag_active())) or (scrubbing and scrubbing())
            if trigger or inside or holding:
                self.deadline = now + cfg.get("island_hide_ms", 700) / 1000
            if trigger and manual:
                self.edge_active = True
            panel = "shelf" if shelf and (dragging or over_shelf) else "toggles"
            if trigger and panel in host._panels and host.current() != panel:
                self.opened_controls = panel
                if panel == "shelf":
                    host._show_drop(shelf)
                else:
                    host.show(panel)
            if mode != "Always visible" and host.current() == "shelf":
                self.opened_controls = "shelf"
        host.set_drop_edge(drop_bounds)
        if blocked or now >= self.deadline:
            self.edge_active = False
        if self.opened_controls and (blocked or now >= self.deadline):
            # Panels opened from the control center leave together with it.
            host.hide(self.opened_controls)
            for _ in CONTROL_PANELS:
                if host.current() not in CONTROL_PANELS:
                    break
                host.hide(host.current())
            self.opened_controls = False
        if blocked:
            self.deadline = 0
        wanted = not blocked and (mode == "Always visible" or now < self.deadline
                                  or host.current() not in ("media", "levels"))
        if shelf:
            host.show_shelf_indicator(indicator if not wanted else None, count)
        elif getattr(host, "_indicator", None):
            host.show_shelf_indicator(None, 0)
        if wanted != self.visible:
            self.visible = wanted
            desktop.place_island()
        self.timer = host.root.after(80, self.tick)

    def close(self):
        self.host.root.after_cancel(self.timer)
