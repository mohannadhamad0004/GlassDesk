"""Single-HWND overlay surfaces with a double-buffered GDI client."""

import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import traceback


user, gdi, dwm, shell = (getattr(C.windll, name) for name in ("user32", "gdi32", "dwmapi", "shell32"))
P = C.c_void_p
I = C.c_int
U = W.UINT
L = C.c_ssize_t
D = W.DWORD
BOOL = W.BOOL
RECT = C.POINTER(W.RECT)
WNDPROC = C.WINFUNCTYPE(L, W.HWND, U, W.WPARAM, W.LPARAM)


def bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.argtypes = args
    fn.restype = result
    return fn


class WindowClass(C.Structure):
    _fields_ = [("style", U), ("proc", WNDPROC), ("cls_extra", I), ("wnd_extra", I),
                ("instance", P), ("icon", P), ("cursor", P), ("brush", P),
                ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]


class Paint(C.Structure):
    _fields_ = [("dc", P), ("erase", BOOL), ("rect", W.RECT), ("restore", BOOL),
                ("update", BOOL), ("reserved", C.c_byte * 32)]


class Monitor(C.Structure):
    _fields_ = [("size", D), ("monitor", W.RECT), ("work", W.RECT), ("flags", D)]


class Accent(C.Structure):
    _fields_ = [("state", I), ("flags", I), ("color", D), ("animation", I)]


class CompositionData(C.Structure):
    _fields_ = [("attribute", I), ("data", P), ("size", C.c_size_t)]


class TrackMouse(C.Structure):
    _fields_ = [("size", D), ("flags", D), ("hwnd", P), ("hover", D)]


class NotifyIcon(C.Structure):
    _fields_ = [("size", D), ("hwnd", P), ("id", U), ("flags", U), ("message", U),
                ("icon", P), ("tip", W.WCHAR * 128), ("state", D), ("state_mask", D),
                ("info", W.WCHAR * 256), ("version", U), ("title", W.WCHAR * 64),
                ("info_flags", D), ("guid", C.c_byte * 16), ("balloon_icon", P)]


get_module = bind(C.windll.kernel32, "GetModuleHandleW", P, W.LPCWSTR)
create = bind(user, "CreateWindowExW", P, D, W.LPCWSTR, W.LPCWSTR, D, I, I, I, I, P, P, P, P)
default = bind(user, "DefWindowProcW", L, P, U, W.WPARAM, W.LPARAM)
destroy = bind(user, "DestroyWindow", BOOL, P)
show_window = bind(user, "ShowWindow", BOOL, P, I)
set_pos = bind(user, "SetWindowPos", BOOL, P, P, I, I, I, I, U)
set_region = bind(user, "SetWindowRgn", I, P, P, BOOL)
round_region = bind(gdi, "CreateRoundRectRgn", P, I, I, I, I, I, I)
invalidate = bind(user, "InvalidateRect", BOOL, P, RECT, BOOL)
get_cursor = bind(user, "GetCursorPos", BOOL, C.POINTER(W.POINT))
get_monitor = bind(user, "GetMonitorInfoW", BOOL, P, C.POINTER(Monitor))
monitor_at = bind(user, "MonitorFromPoint", P, W.POINT, D)
load_cursor = bind(user, "LoadCursorW", P, P, P)
load_icon = bind(user, "LoadIconW", P, P, P)
client_rect = bind(user, "GetClientRect", BOOL, P, RECT)
track_mouse = bind(user, "TrackMouseEvent", BOOL, C.POINTER(TrackMouse))
capture = bind(user, "SetCapture", P, P)
release = bind(user, "ReleaseCapture", BOOL)
begin = bind(user, "BeginPaint", P, P, C.POINTER(Paint))
end = bind(user, "EndPaint", BOOL, P, C.POINTER(Paint))
make_dc = bind(gdi, "CreateCompatibleDC", P, P)
delete_dc = bind(gdi, "DeleteDC", BOOL, P)
bitmap = bind(gdi, "CreateCompatibleBitmap", P, P, I, I)
select = bind(gdi, "SelectObject", P, P, P)
delete = bind(gdi, "DeleteObject", BOOL, P)
blit = bind(gdi, "BitBlt", BOOL, P, I, I, I, I, P, I, I, D)
make_brush = bind(gdi, "CreateSolidBrush", P, D)
make_pen = bind(gdi, "CreatePen", P, I, I, D)
stock = bind(gdi, "GetStockObject", P, I)
fill = bind(user, "FillRect", I, P, RECT, P)
rounded = bind(gdi, "RoundRect", BOOL, P, I, I, I, I, I, I)
ellipse = bind(gdi, "Ellipse", BOOL, P, I, I, I, I)
move_to = bind(gdi, "MoveToEx", BOOL, P, I, I, P)
line_to = bind(gdi, "LineTo", BOOL, P, I, I)
set_text = bind(gdi, "SetTextColor", D, P, D)
set_mode = bind(gdi, "SetBkMode", I, P, I)
draw_text = bind(user, "DrawTextW", I, P, W.LPCWSTR, I, RECT, U)
create_font = bind(gdi, "CreateFontW", P, *([I] * 5 + [D] * 8 + [W.LPCWSTR]))
draw_icon = bind(user, "DrawIconEx", BOOL, P, I, I, P, I, I, U, P, U)
dwm_attr = bind(dwm, "DwmSetWindowAttribute", C.c_long, P, D, P, D)
notify = bind(shell, "Shell_NotifyIconW", BOOL, D, C.POINTER(NotifyIcon))
shell_message = bind(user, "RegisterWindowMessageW", U, W.LPCWSTR)("TaskbarCreated")
try:
    set_accent = bind(user, "SetWindowCompositionAttribute", BOOL, P, C.POINTER(CompositionData))
except AttributeError:
    set_accent = None


def rgb(value):
    red, green, blue = bytes.fromhex(value.removeprefix("#"))
    return red | green << 8 | blue << 16


def cursor():
    point = W.POINT()
    get_cursor(C.byref(point))
    return point.x, point.y


def desktop(primary=False):
    monitor = monitor_at(W.POINT(*((0, 0) if primary else cursor())), 2)
    info = Monitor(C.sizeof(Monitor))
    if not get_monitor(monitor, C.byref(info)):
        raise C.WinError()
    dpi = U(96)
    get_dpi = bind(C.windll.shcore, "GetDpiForMonitor", C.c_long, P, I, C.POINTER(U), C.POINTER(U))
    get_dpi(monitor, 0, C.byref(dpi), C.byref(U()))
    return (info.work.left, info.work.top, info.work.right, info.work.bottom), dpi.value / 96


def enable_dpi():
    bind(user, "SetProcessDpiAwarenessContext", BOOL, P)(P(-4))


@lru_cache(maxsize=None)
def font(size, weight, family):
    return create_font(-size, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 4, 0, family)


class Canvas:
    def __init__(self, dc, scale, width, height):
        self.dc, self.scale, self.width, self.height = dc, scale, width, height
        self.hits = []
        set_mode(dc, 1)

    def px(self, value):
        return round(value * self.scale)

    def rect(self, x, y, w, h):
        return W.RECT(self.px(x), self.px(y), self.px(x + w), self.px(y + h))

    def box(self, x, y, w, h, color, radius=0, border=None):
        rect = self.rect(x, y, w, h)
        brush = make_brush(rgb(color)) if color else None
        if not radius and brush:
            fill(self.dc, C.byref(rect), brush)
        else:
            pen = make_pen(0, 1, rgb(border)) if border else None
            old_pen = select(self.dc, pen or stock(8))
            old_brush = select(self.dc, brush or stock(5))
            diameter = self.px(radius * 2)
            rounded(self.dc, *[getattr(rect, key) for key in ("left", "top", "right", "bottom")], diameter, diameter)
            select(self.dc, old_brush)
            select(self.dc, old_pen)
            if pen:
                delete(pen)
        if brush:
            delete(brush)

    def line(self, x, y, xx, yy, color, width=1):
        pen = make_pen(0, self.px(width), rgb(color))
        old = select(self.dc, pen)
        move_to(self.dc, self.px(x), self.px(y), None)
        line_to(self.dc, self.px(xx), self.px(yy))
        select(self.dc, old)
        delete(pen)

    def text(self, x, y, w, h, value, size, color, weight=400, center=False, icon=False):
        rect = self.rect(x, y, w, h)
        family = "Segoe Fluent Icons" if icon else "Segoe UI"
        old = select(self.dc, font(self.px(size), weight, family))
        set_text(self.dc, rgb(color))
        draw_text(self.dc, value, -1, C.byref(rect), 0x8824 | int(center))
        select(self.dc, old)

    def icon(self, x, y, size, handle):
        draw_icon(self.dc, self.px(x), self.px(y), handle, self.px(size), self.px(size), 0, None, 3)

    def hit(self, x, y, w, h, action, context=None, key=None):
        self.hits.append((x, y, x + w, y + h, action, context, key))


class Surface:
    windows = {}
    instance = None
    callback = None
    class_name = "GlassDesk.v08.Surface"

    def __init__(self, title, render, event=None, on_tray=None):
        if not Surface.instance:
            Surface.instance = get_module(None)
            Surface.callback = WNDPROC(Surface.dispatch)
            wc = WindowClass(0, Surface.callback, 0, 0, self.instance, None,
                             load_cursor(None, 32512), None, None, self.class_name)
            if not bind(user, "RegisterClassW", W.ATOM, C.POINTER(WindowClass))(C.byref(wc)):
                raise C.WinError()
        self.render, self.event, self.on_tray = render, event, on_tray
        self.hits = []
        self.scale = 1
        self.appearance = None
        self.bounds = None
        self.glass = self.visible = self.tracking = False
        self.hover = self.pressed = None
        self.tray = None
        # TOOLWINDOW | NOACTIVATE, using an ordinary, non-layered top-level HWND.
        self.hwnd = create(0x08000080, self.class_name, title, 0x80000000,
                           0, 0, 1, 1, None, None, self.instance, None)
        if not self.hwnd:
            raise C.WinError()
        self.windows[self.hwnd] = self

    @staticmethod
    def dispatch(hwnd, msg, wp, lp):
        surface = Surface.windows.get(hwnd)
        if surface:
            try:
                result = surface.message(msg, wp, lp)
                if result is not None:
                    return result
            except Exception:
                traceback.print_exc()
        return default(hwnd, msg, wp, lp)

    def message(self, msg, wp, lp):
        if msg == 0x312 and wp == 1 and getattr(self, "on_hotkey", None):
            self.on_hotkey()
            return 0
        if msg == 0x0F:
            self.paint()
            return 0
        if msg == 0x14:  # The paint buffer covers the whole client.
            return 1
        if msg == 0x21:
            return 3
        if self.tray and msg == shell_message:
            notify(0, C.byref(self.tray))
        if self.tray and msg == 0x8051 and lp in (0x202, 0x205):
            self.on_tray(lp == 0x205)
            return 0
        if msg == 0x2A3:
            self.tracking = False
            self.hover = None
            if self.event:
                self.event("leave", self, 0, 0)
            self.redraw()
            return 0
        if msg == 0x215:
            self.pressed = None
            if self.event:
                self.event("cancel", self, 0, 0)
        if msg in (0x200, 0x201, 0x202, 0x205):
            x = C.c_short(lp & 65535).value / self.scale
            y = C.c_short((lp >> 16) & 65535).value / self.scale
            hit = next((item for item in reversed(self.hits) if item[0] <= x < item[2] and item[1] <= y < item[3]), None)
            name = {0x200: "move", 0x201: "down", 0x202: "up", 0x205: "context"}[msg]
            if msg == 0x200:
                if not self.tracking:
                    self.tracking = bool(track_mouse(C.byref(TrackMouse(C.sizeof(TrackMouse), 2, self.hwnd, 0))))
                hover = hit[6] if hit else None
                if hover != self.hover:
                    self.hover = hover
                    self.redraw()
            if msg == 0x201:
                self.pressed = hit[:4] + (hit[6],) if hit else None
                capture(self.hwnd)
            pressed = self.pressed
            handled = self.event and self.event(name, self, x, y)
            if msg == 0x202:
                self.pressed = None
                release()
                if not handled and hit and hit[4] and pressed == hit[:4] + (hit[6],):
                    hit[4]()
            if msg == 0x205 and not handled and hit and hit[5]:
                hit[5]()
            return 0
        if self.event and msg in (0x1A, 0x7E, 0x2E0, 0x31E, 0x320, 0x31A, 0x219):
            self.event("display", self, 0, 0)
        return None

    def add_tray(self):
        self.tray = NotifyIcon()
        self.tray.size = C.sizeof(self.tray)
        self.tray.hwnd, self.tray.id, self.tray.flags, self.tray.message = self.hwnd, 1, 7, 0x8051
        self.tray.icon, self.tray.tip = load_icon(None, 32512), "GlassDesk · Desktop overlays"
        return bool(notify(0, C.byref(self.tray)))

    def style(self, acrylic, tint, intensity, radius, light):
        value = acrylic, tint, intensity, radius, light
        if self.appearance == value:
            return
        self.appearance = value
        policy = Accent(4 if acrylic else 0, 0, rgb(tint) | round(intensity * 2.55) << 24, 0)
        self.glass = bool(set_accent and set_accent(
            self.hwnd, C.byref(CompositionData(19, C.addressof(policy), C.sizeof(policy))))) and acrylic
        corner = 1 if not self.glass else 3 if radius < 15 else 2
        dwm_attr(self.hwnd, 33, C.byref(I(corner)), 4)
        dwm_attr(self.hwnd, 20, C.byref(I(not light)), 4)
        self.clip()
        self.redraw()

    def clip(self):
        if not self.bounds:
            return
        if self.glass:
            set_region(self.hwnd, None, True)
            return
        _, _, w, h, _, _ = self.bounds
        diameter = min(round(self.appearance[3] * self.scale * 2), w, h)
        region = round_region(0, 0, w + 1, h + 1, diameter, diameter)
        if region and not set_region(self.hwnd, region, True):
            delete(region)

    def place(self, x, y, w, h, scale, topmost):
        bounds = x, y, round(w * scale), round(h * scale), scale, topmost
        if self.bounds != bounds or not self.visible:
            resize = self.bounds is None or self.bounds[2:5] != bounds[2:5]
            self.bounds, self.scale = bounds, scale
            if resize:
                self.clip()
            set_pos(self.hwnd, P(-1 if topmost else -2), *bounds[:4], 0x50)
            self.visible = True
        self.redraw()

    def hide(self):
        if self.visible:
            show_window(self.hwnd, 0)
            self.visible = False

    def redraw(self):
        invalidate(self.hwnd, None, False)

    def paint(self):
        ps = Paint()
        dc = begin(self.hwnd, C.byref(ps))
        mem = bmp = old = None
        try:
            rect = W.RECT()
            client_rect(self.hwnd, C.byref(rect))
            w, h = rect.right, rect.bottom
            mem = make_dc(dc)
            bmp = bitmap(dc, w, h) if mem and w and h else None
            old = select(mem, bmp) if bmp else None
            canvas = Canvas(mem if old else dc, self.scale, w / self.scale, h / self.scale)
            self.render(self, canvas)
            self.hits = canvas.hits
            if old:
                blit(dc, 0, 0, w, h, mem, 0, 0, 0x00CC0020)
        finally:
            if old:
                select(mem, old)
            if bmp:
                delete(bmp)
            if mem:
                delete_dc(mem)
            end(self.hwnd, C.byref(ps))

    def close(self):
        if self.tray:
            notify(2, C.byref(self.tray))
            self.tray = None
        self.windows.pop(self.hwnd, None)
        destroy(self.hwnd)
