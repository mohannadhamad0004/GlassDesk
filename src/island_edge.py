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


class EdgeReveal:
    def __init__(self, host):
        self.host = host
        self.visible = False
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
        blocked = not enabled or protected_foreground(desktop.area, desktop.window_list)
        now = monotonic()
        drop_bounds = None
        if not blocked:
            point = native.cursor()
            edge = "top" if host.style() == "notch" else cfg["island_edge"]
            monitor = native.monitor_at(native.W.POINT((desktop.area[0] + desktop.area[2]) // 2,
                                                       (desktop.area[1] + desktop.area[3]) // 2), 2)
            info = native.Monitor(ctypes.sizeof(native.Monitor))
            area = desktop.area
            if native.get_monitor(monitor, ctypes.byref(info)):
                r = info.monitor
                area = r.left, r.top, r.right, r.bottom
            if mode != "Always visible" and "shelf" in host._panels and cfg.get("island_shelf", True):
                drop_bounds = edge_bounds(area, desktop.scale, edge, cfg["island_align"])
            at_edge = edge_hit(area, desktop.scale, edge, cfg["island_align"], point)
            dragging = at_edge and native.bind(native.user, "GetAsyncKeyState", ctypes.c_short, native.I)(1) < 0
            trigger = at_edge and (mode == "Edge and alerts" or dragging)
            inside = False
            if host.surface.visible:
                x, y, w, h = host.surface.position
                inside = x <= point[0] < x + w and y <= point[1] < y + h
            if trigger or inside:
                self.deadline = now + cfg.get("island_hide_ms", 700) / 1000
            panel = "shelf" if dragging else "toggles"
            if trigger and host.current() == "media" and panel in host._panels:
                self.opened_controls = panel
                host.show(panel)
        host.set_drop_edge(drop_bounds)
        if self.opened_controls and (blocked or now >= self.deadline):
            host.hide(self.opened_controls)
            self.opened_controls = False
        if blocked:
            self.deadline = 0
        wanted = not blocked and (mode == "Always visible" or now < self.deadline
                                  or host.current() != "media")
        if wanted != self.visible:
            self.visible = wanted
            desktop.place_island()
        self.timer = host.root.after(80, self.tick)

    def close(self):
        self.host.root.after_cancel(self.timer)
