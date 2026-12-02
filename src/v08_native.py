"""Single-HWND overlay surfaces with a double-buffered GDI client."""

import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import os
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


def com_call(pointer, index, result, *args):
    entries = C.cast(pointer, C.POINTER(C.POINTER(P))).contents
    return C.WINFUNCTYPE(result, P, *args)(entries[index])


class WindowClass(C.Structure):
    _fields_ = [("style", U), ("proc", WNDPROC), ("cls_extra", I), ("wnd_extra", I),
                ("instance", P), ("icon", P), ("cursor", P), ("brush", P),
                ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]


class Paint(C.Structure):
    _fields_ = [("dc", P), ("erase", BOOL), ("rect", W.RECT), ("restore", BOOL),
                ("update", BOOL), ("reserved", C.c_byte * 32)]


class Monitor(C.Structure):
    _fields_ = [("size", D), ("monitor", W.RECT), ("work", W.RECT), ("flags", D)]


class DisplayInfo(Monitor):
    _fields_ = [("device", W.WCHAR * 32)]


class Accent(C.Structure):
    _fields_ = [("state", I), ("flags", I), ("color", D), ("animation", I)]


class CompositionData(C.Structure):
    _fields_ = [("attribute", I), ("data", P), ("size", C.c_size_t)]


class TrackMouse(C.Structure):
    _fields_ = [("size", D), ("flags", D), ("hwnd", P), ("hover", D)]


class FrameMargins(C.Structure):
    _fields_ = [("left", I), ("right", I), ("top", I), ("bottom", I)]


class GdiplusStartupInput(C.Structure):
    _fields_ = [("version", U), ("debug_callback", P), ("suppress_background", BOOL),
                ("suppress_codecs", BOOL)]


class RectF(C.Structure):
    _fields_ = [("x", C.c_float), ("y", C.c_float), ("width", C.c_float), ("height", C.c_float)]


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
animate_window = bind(user, "AnimateWindow", BOOL, P, U, U)
update_window = bind(user, "UpdateWindow", BOOL, P)
flush_gdi = bind(gdi, "GdiFlush", BOOL)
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
flush_compositor = bind(dwm, "DwmFlush", C.c_long)
extend_frame = bind(dwm, "DwmExtendFrameIntoClientArea", C.c_long, P, C.POINTER(FrameMargins))
notify = bind(shell, "Shell_NotifyIconW", BOOL, D, C.POINTER(NotifyIcon))
shell_message = bind(user, "RegisterWindowMessageW", U, W.LPCWSTR)("TaskbarCreated")
try:
    set_accent = bind(user, "SetWindowCompositionAttribute", BOOL, P, C.POINTER(CompositionData))
except AttributeError:
    set_accent = None


try:
    gdiplus = C.WinDLL("gdiplus")
    gdip_startup = bind(gdiplus, "GdiplusStartup", I, C.POINTER(C.c_size_t),
                        C.POINTER(GdiplusStartupInput), P)
    gdip_create_graphics = bind(gdiplus, "GdipCreateFromHDC", I, P, C.POINTER(P))
    gdip_delete_graphics = bind(gdiplus, "GdipDeleteGraphics", I, P)
    gdip_page_unit = bind(gdiplus, "GdipSetPageUnit", I, P, I)
    gdip_smoothing = bind(gdiplus, "GdipSetSmoothingMode", I, P, I)
    gdip_text_hint = bind(gdiplus, "GdipSetTextRenderingHint", I, P, I)
    gdip_create_family = bind(gdiplus, "GdipCreateFontFamilyFromName", I, W.LPCWSTR, P, C.POINTER(P))
    gdip_delete_family = bind(gdiplus, "GdipDeleteFontFamily", I, P)
    gdip_create_font = bind(gdiplus, "GdipCreateFont", I, P, C.c_float, I, I, C.POINTER(P))
    gdip_delete_font = bind(gdiplus, "GdipDeleteFont", I, P)
    gdip_create_brush = bind(gdiplus, "GdipCreateSolidFill", I, D, C.POINTER(P))
    gdip_delete_brush = bind(gdiplus, "GdipDeleteBrush", I, P)
    gdip_create_format = bind(gdiplus, "GdipCreateStringFormat", I, I, U, C.POINTER(P))
    gdip_set_format_flags = bind(gdiplus, "GdipSetStringFormatFlags", I, P, I)
    gdip_set_format_align = bind(gdiplus, "GdipSetStringFormatAlign", I, P, I)
    gdip_set_format_line_align = bind(gdiplus, "GdipSetStringFormatLineAlign", I, P, I)
    gdip_set_format_trimming = bind(gdiplus, "GdipSetStringFormatTrimming", I, P, I)
    gdip_delete_format = bind(gdiplus, "GdipDeleteStringFormat", I, P)
    gdip_draw_string = bind(gdiplus, "GdipDrawString", I, P, W.LPCWSTR, I, P,
                            C.POINTER(RectF), P, P)
    gdip_load_image = bind(gdiplus, "GdipLoadImageFromStream", I, P, C.POINTER(P))
    gdip_delete_image = bind(gdiplus, "GdipDisposeImage", I, P)
    gdip_draw_image = bind(gdiplus, "GdipDrawImageRectI", I, P, P, I, I, I, I)
    gdip_path = bind(gdiplus, "GdipCreatePath", I, I, C.POINTER(P))
    gdip_arc = bind(gdiplus, "GdipAddPathArcI", I, P, I, I, I, I, C.c_float, C.c_float)
    gdip_finish_path = bind(gdiplus, "GdipClosePathFigure", I, P)
    gdip_delete_path = bind(gdiplus, "GdipDeletePath", I, P)
    gdip_fill_path = bind(gdiplus, "GdipFillPath", I, P, P, P)
    gdip_draw_path = bind(gdiplus, "GdipDrawPath", I, P, P, P)
    gdip_gradient = bind(gdiplus, "GdipCreateLineBrushI", I, C.POINTER(W.POINT),
                         C.POINTER(W.POINT), D, D, I, C.POINTER(P))
    gdip_gradient_stops = bind(gdiplus, "GdipSetLinePresetBlend", I, P, C.POINTER(D),
                               C.POINTER(C.c_float), I)
    gdip_pen = bind(gdiplus, "GdipCreatePen2", I, P, C.c_float, I, C.POINTER(P))
    gdip_delete_pen = bind(gdiplus, "GdipDeletePen", I, P)
    gdip_save = bind(gdiplus, "GdipSaveGraphics", I, P, C.POINTER(U))
    gdip_restore = bind(gdiplus, "GdipRestoreGraphics", I, P, U)
    gdip_clip_path = bind(gdiplus, "GdipSetClipPath", I, P, P, I)
except (AttributeError, OSError):
    gdiplus = None

_gdiplus_token = C.c_size_t()
_gdiplus_status = None


def gdiplus_ready():
    global _gdiplus_status
    if gdiplus is None:
        return False
    if _gdiplus_status is None:
        startup = GdiplusStartupInput(1, None, False, False)
        _gdiplus_status = gdip_startup(C.byref(_gdiplus_token), C.byref(startup), None)
    return _gdiplus_status == 0


def rgb(value):
    red, green, blue = bytes.fromhex(value.removeprefix("#"))
    return red | green << 8 | blue << 16


def argb(value, opacity=255):
    red, green, blue = bytes.fromhex(value.removeprefix("#"))
    return opacity << 24 | red << 16 | green << 8 | blue


def set_desktop_acrylic(hwnd, enabled):
    """Request the documented Windows 11 system Acrylic backdrop."""
    margins = FrameMargins(-1, -1, -1, -1) if enabled else FrameMargins(0, 0, 0, 0)
    backdrop = I(3 if enabled else 1)
    if extend_frame(hwnd, C.byref(margins)) != 0:
        return False
    return dwm_attr(hwnd, 38, C.byref(backdrop), C.sizeof(backdrop)) == 0


def cursor():
    point = W.POINT()
    get_cursor(C.byref(point))
    return point.x, point.y


def display_handles():
    handles = {}
    callback = C.WINFUNCTYPE(BOOL, P, P, RECT, W.LPARAM)

    @callback
    def collect(handle, dc, rect, parameter):
        display = DisplayInfo()
        display.size = C.sizeof(display)
        if get_monitor(handle, C.cast(C.byref(display), C.POINTER(Monitor))):
            handles[display.device] = handle
        return True

    bind(user, "EnumDisplayMonitors", BOOL, P, RECT, callback, W.LPARAM)(None, None, collect, 0)
    return handles


def desktop(primary=False, device=None, point=None):
    monitor = display_handles().get(device) if device else None
    if not monitor:
        monitor = monitor_at(W.POINT(*(point or ((0, 0) if primary or device else cursor()))), 2)
    info = Monitor(C.sizeof(Monitor))
    if not get_monitor(monitor, C.byref(info)):
        raise C.WinError()
    dpi = U(96)
    get_dpi = bind(C.windll.shcore, "GetDpiForMonitor", C.c_long, P, I, C.POINTER(U), C.POINTER(U))
    get_dpi(monitor, 0, C.byref(dpi), C.byref(U()))
    return (info.work.left, info.work.top, info.work.right, info.work.bottom), dpi.value / 96


def enable_dpi():
    bind(user, "SetProcessDpiAwarenessContext", BOOL, P)(P(-4))


def fullscreen_on(area):
    foreground = bind(user, "GetForegroundWindow", P)()
    shell_window = bind(user, "GetShellWindow", P)()
    if not foreground or foreground == shell_window:
        return False
    pid = D()
    if not bind(user, "GetWindowThreadProcessId", D, P, C.POINTER(D))(foreground, C.byref(pid)):
        return False
    if pid.value == os.getpid():
        return False
    style = bind(user, "GetWindowLongW", C.c_long, P, I)(foreground, -16)
    if style & 0x00C00000 and bind(user, "IsZoomed", BOOL, P)(foreground):
        return False
    left, top, right, bottom = area
    monitor = monitor_at(W.POINT((left + right) // 2, (top + bottom) // 2), 2)
    info = Monitor(C.sizeof(Monitor))
    rect = W.RECT()
    if not get_monitor(monitor, C.byref(info)):
        return False
    if not bind(user, "GetWindowRect", BOOL, P, RECT)(foreground, C.byref(rect)):
        return False
    screen = info.monitor
    return (rect.left <= screen.left and rect.top <= screen.top and
            rect.right >= screen.right and rect.bottom >= screen.bottom)


@lru_cache(maxsize=None)
def font(size, weight, family):
    return create_font(-size, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 4, 0, family)


class Artwork:
    def __init__(self, data):
        self.image, self.stream = P(), None
        if data and gdiplus_ready():
            stream = bind(C.windll.shlwapi, "SHCreateMemStream", P, P, U)
            self.stream = stream(C.create_string_buffer(data), len(data))
            if self.stream:
                gdip_load_image(self.stream, C.byref(self.image))

    def close(self):
        if self.image:
            gdip_delete_image(self.image)
            self.image = P()
        if self.stream:
            com_call(self.stream, 2, U)(self.stream)
            self.stream = None


class Canvas:
    def __init__(self, dc, scale, width, height):
        self.dc, self.scale, self.width, self.height = dc, scale, width, height
        self.hits = []
        self.graphics = None
        self.text_backend = "GDI"
        if gdiplus_ready():
            graphics = P()
            if gdip_create_graphics(dc, C.byref(graphics)) == 0:
                self.graphics = graphics
                self.text_backend = "GDI+"
                gdip_page_unit(graphics, 2)
                gdip_smoothing(graphics, 4)
                gdip_text_hint(graphics, 3)
        set_mode(dc, 1)

    def px(self, value):
        return round(value * self.scale)

    def close(self):
        if self.graphics:
            gdip_delete_graphics(self.graphics)
            self.graphics = None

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

    def rounded_path(self, x, y, w, h, radius):
        path = P()
        x, y, w, h = self.px(x), self.px(y), self.px(w), self.px(h)
        diameter = min(self.px(radius * 2), w, h)
        if diameter < 1 or gdip_path(0, C.byref(path)):
            return None
        for xx, yy, angle in ((x, y, 180), (x + w - diameter, y, 270),
                              (x + w - diameter, y + h - diameter, 0), (x, y + h - diameter, 90)):
            gdip_arc(path, xx, yy, diameter, diameter, angle, 90)
        gdip_finish_path(path)
        return path

    def plate(self, x, y, w, h, color, radius=8, opacity=180):
        path = self.rounded_path(x, y, w, h, radius) if self.graphics else None
        if not path:
            if w > 0 and h > 0:
                self.box(x, y, w, h, color, radius)
            return
        brush = P()
        try:
            if not gdip_create_brush(argb(color, opacity), C.byref(brush)):
                gdip_fill_path(self.graphics, brush, path)
        finally:
            if brush:
                gdip_delete_brush(brush)
            gdip_delete_path(path)

    def glass_rim(self, radius, highlight, shade):
        path = self.rounded_path(1, 1, self.width - 2, self.height - 2, radius) if self.graphics else None
        if not path:
            self.box(1, 1, self.width - 2, self.height - 2, None, radius, shade)
            return
        brush, pen = P(), P()
        top, bottom = W.POINT(0, self.px(1)), W.POINT(0, max(2, self.px(self.height - 1)))
        colors = (D * 3)(argb(highlight, 158), argb(shade, 65), argb(shade, 98))
        stops = (C.c_float * 3)(0, .47, 1)
        try:
            if not gdip_gradient(C.byref(top), C.byref(bottom), colors[0], colors[2], 0, C.byref(brush)):
                gdip_gradient_stops(brush, colors, stops, len(stops))
                if not gdip_pen(brush, max(1, self.scale * .8), 2, C.byref(pen)):
                    gdip_draw_path(self.graphics, pen, path)
        finally:
            if pen:
                gdip_delete_pen(pen)
            if brush:
                gdip_delete_brush(brush)
            gdip_delete_path(path)

    def line(self, x, y, xx, yy, color, width=1):
        pen = make_pen(0, self.px(width), rgb(color))
        old = select(self.dc, pen)
        move_to(self.dc, self.px(x), self.px(y), None)
        line_to(self.dc, self.px(xx), self.px(yy))
        select(self.dc, old)
        delete(pen)

    def ellipse(self, x, y, diameter, color):
        rect = self.rect(x, y, diameter, diameter)
        brush = make_brush(rgb(color))
        old = select(self.dc, brush)
        ellipse(self.dc, rect.left, rect.top, rect.right, rect.bottom)
        select(self.dc, old)
        delete(brush)

    def text(self, x, y, w, h, value, size, color, weight=400, center=False, icon=False):
        if self.graphics:
            family = P()
            font_handle = P()
            brush = P()
            string_format = P()
            family_name = "Segoe Fluent Icons" if icon else "Segoe UI"
            try:
                if gdip_create_family(family_name, None, C.byref(family)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                if gdip_create_font(family, float(self.px(size)), int(weight >= 600), 2,
                                    C.byref(font_handle)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                if gdip_create_brush(argb(color), C.byref(brush)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                if gdip_create_format(0, 0, C.byref(string_format)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                gdip_set_format_flags(string_format, 0x1000)
                gdip_set_format_align(string_format, 1 if center else 0)
                gdip_set_format_line_align(string_format, 1)
                gdip_set_format_trimming(string_format, 3)
                bounds = RectF(self.px(x), self.px(y), self.px(w), self.px(h))
                if gdip_draw_string(self.graphics, value, -1, font_handle, C.byref(bounds),
                                    string_format, brush) != 0:
                    self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
            finally:
                if string_format:
                    gdip_delete_format(string_format)
                if brush:
                    gdip_delete_brush(brush)
                if font_handle:
                    gdip_delete_font(font_handle)
                if family:
                    gdip_delete_family(family)
            return
        self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)

    def _gdi_text(self, x, y, w, h, value, size, color, weight, center, icon):
        rect = self.rect(x, y, w, h)
        family = "Segoe Fluent Icons" if icon else "Segoe UI"
        old = select(self.dc, font(self.px(size), weight, family))
        set_text(self.dc, rgb(color))
        draw_text(self.dc, value, -1, C.byref(rect), 0x8824 | int(center))
        select(self.dc, old)

    def icon(self, x, y, size, handle):
        draw_icon(self.dc, self.px(x), self.px(y), handle, self.px(size), self.px(size), 0, None, 3)

    def artwork(self, x, y, size, artwork, radius=0):
        if not self.graphics or not artwork.image:
            return False
        clip = self.rounded_path(x, y, size, size, radius) if radius else None
        state = U()
        saved = clip and gdip_save(self.graphics, C.byref(state)) == 0
        try:
            if saved:
                gdip_clip_path(self.graphics, clip, 1)
            return gdip_draw_image(self.graphics, artwork.image, self.px(x), self.px(y),
                                   self.px(size), self.px(size)) == 0
        finally:
            if saved:
                gdip_restore(self.graphics, state)
            if clip:
                gdip_delete_path(clip)

    def hit(self, x, y, w, h, action, context=None, key=None):
        self.hits.append((x, y, x + w, y + h, action, context, key))


class Surface:
    windows = {}
    instance = None
    callback = None
    class_name = "GlassDesk.v08.Surface"

    def __init__(self, title, render, event=None, on_tray=None, *, activating=False, message_hook=None):
        if not Surface.instance:
            Surface.instance = get_module(None)
            Surface.callback = WNDPROC(Surface.dispatch)
            wc = WindowClass(0x00020000, Surface.callback, 0, 0, self.instance, None,
                             load_cursor(None, 32512), None, None, self.class_name)
            if not bind(user, "RegisterClassW", W.ATOM, C.POINTER(WindowClass))(C.byref(wc)):
                raise C.WinError()
        self.render, self.event, self.on_tray = render, event, on_tray
        self.message_hook = message_hook
        self.hits = []
        self.scale = 1
        self.appearance = None
        self.animation_speed = 100
        self.buffer = None
        self.bounds = None
        self.position = None
        self.glass = self.visible = self.tracking = False
        self.backdrop = "solid"
        self.hover = self.pressed = None
        self.tray = None
        # TOOLWINDOW | NOACTIVATE, using an ordinary, non-layered top-level HWND.
        self.hwnd = create(0x80 if activating else 0x08000080, self.class_name, title, 0x80000000,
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
        if self.message_hook is not None:
            result = self.message_hook(msg, wp, lp)
            if result is not None:
                return result
        if msg == 0x233 and getattr(self, "on_drop", None):
            self.on_drop(wp)
            return 0
        if msg == 0x10 and getattr(self, "on_close", None):
            self.on_close()
            return 0
        if msg == 0x312:
            handler = getattr(self, "hotkey_handlers", {}).get(wp)
            if handler:
                handler()
                return 0
            if wp == 1 and getattr(self, "on_hotkey", None):
                self.on_hotkey()
                return 0
        if msg == 0x0F:
            self.paint()
            return 0
        if msg == 0x14:  # The paint buffer covers the whole client.
            return 1
        if msg == 0x21:
            return 1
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
                if not self.tracking and self.position:
                    screen_x, screen_y = cursor()
                    left, top, width, height = self.position
                    if left <= screen_x < left + width and top <= screen_y < top + height:
                        self.tracking = bool(track_mouse(C.byref(
                            TrackMouse(C.sizeof(TrackMouse), 2, self.hwnd, 0))))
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

    def style(self, acrylic, tint, intensity, radius, light, backend="accent"):
        if backend not in ("accent", "blur", "desktop", "solid"):
            raise ValueError(f"Unknown glass backend: {backend}")
        value = acrylic, tint, intensity, radius, light, backend
        if self.appearance == value:
            return
        self.appearance = value
        self.backdrop = "solid"
        if acrylic and backend == "desktop":
            self.glass = set_desktop_acrylic(self.hwnd, True)
            self.backdrop = "desktop" if self.glass else "solid"
        elif acrylic and backend in ("accent", "blur"):
            material = 4 if backend == "accent" else 3
            policy = Accent(material, 0, rgb(tint) | round(intensity * 2.55) << 24, 0)
            self.glass = bool(set_accent and set_accent(
                self.hwnd, C.byref(CompositionData(19, C.addressof(policy), C.sizeof(policy)))))
            self.backdrop = backend if self.glass else "solid"
        else:
            self.glass = False
            set_desktop_acrylic(self.hwnd, False)
            if set_accent:
                policy = Accent(0, 0, 0, 0)
                set_accent(self.hwnd, C.byref(CompositionData(19, C.addressof(policy), C.sizeof(policy))))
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
        resize = False
        if self.bounds != bounds or not self.visible:
            resize = self.bounds is None or self.bounds[2:5] != bounds[2:5]
            was_visible = self.visible
            self.bounds, self.scale = bounds, scale
            if resize:
                self.clip()
            flags = 0x10 | (0x100 if resize else 0)  # NOACTIVATE, and discard pixels from the old size.
            set_pos(self.hwnd, P(-1 if topmost else -2), *bounds[:4], flags)
            self.position = bounds[:4]
            if not was_visible:
                if not self.animate(140, 0x40004):
                    show_window(self.hwnd, 4)
            self.visible = True
        self.redraw()
        if resize:
            update_window(self.hwnd)
            flush_gdi()

    def hide(self):
        if self.visible:
            if not self.animate(120, 0x00050008):
                show_window(self.hwnd, 0)
            self.visible = False
            self.release_buffer()

    def animate(self, duration, flags):
        return self.animation_speed and animate_window(
            self.hwnd, min(320, round(duration * 100 / self.animation_speed)), flags)

    def redraw(self):
        invalidate(self.hwnd, None, False)

    def paint(self):
        ps = Paint()
        dc = begin(self.hwnd, C.byref(ps))
        try:
            rect = W.RECT()
            client_rect(self.hwnd, C.byref(rect))
            w, h = rect.right, rect.bottom
            if not w or not h:
                return
            mem = self.buffer_for(dc, w, h)
            canvas = Canvas(mem or dc, self.scale, w / self.scale, h / self.scale)
            try:
                self.render(self, canvas)
                self.hits = canvas.hits
            finally:
                canvas.close()
            if mem:
                blit(dc, 0, 0, w, h, mem, 0, 0, 0x00CC0020)
        finally:
            end(self.hwnd, C.byref(ps))

    def buffer_for(self, dc, width, height):
        if self.buffer and self.buffer[:2] == (width, height):
            return self.buffer[2]
        self.release_buffer()
        mem = make_dc(dc)
        if not mem:
            return None
        bmp = bitmap(dc, width, height)
        old = select(mem, bmp) if bmp else None
        if old and old != P(-1).value:
            self.buffer = width, height, mem, bmp, old
            return mem
        if bmp:
            delete(bmp)
        delete_dc(mem)
        return None

    def release_buffer(self):
        if self.buffer:
            _, _, mem, bmp, old = self.buffer
            self.buffer = None
            select(mem, old)
            delete(bmp)
            delete_dc(mem)

    def close(self):
        self.release_buffer()
        if self.tray:
            notify(2, C.byref(self.tray))
            self.tray = None
        self.windows.pop(self.hwnd, None)
        destroy(self.hwnd)
