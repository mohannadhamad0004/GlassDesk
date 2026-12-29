"""Single-HWND composition overlays with premultiplied content textures."""

import ctypes as C
from contextlib import contextmanager, nullcontext
from ctypes import wintypes as W
from datetime import timedelta
from functools import lru_cache
from itertools import count
import logging
import math
import os
from pathlib import Path
from time import monotonic
import traceback
import winreg

import theme
from v08_settings import TOKENS
import windows_icons

GLASS = TOKENS["glass"]
MOTION = TOKENS["motion"]
TYPE = TOKENS["type"]

# Private-use codepoints from the Segoe Fluent Icons font.
ICON_GLYPHS = {
    "chevron_up": 0xE70E, "chevron_down": 0xE70D, "chevron_left": 0xE76B, "chevron_right": 0xE76C,
    "close": 0xE8BB, "play": 0xE768, "play_solid": 0xF5B0, "pause": 0xE769, "next": 0xE893, "previous": 0xE892,
    "search": 0xE721, "calendar": 0xE787, "wifi": 0xE701, "cpu": 0xEEA1, "chip": 0xEEA1,
    "music": 0xEC4F, "settings": 0xE713, "pin": 0xE718, "home": 0xE80F,
    **{f"battery{level}": 0xE850 + level for level in range(10)}, "battery10": 0xE83F,
}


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


class TrackMouse(C.Structure):
    _fields_ = [("size", D), ("flags", D), ("hwnd", P), ("hover", D)]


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
post_message = bind(user, "PostMessageW", BOOL, P, U, W.WPARAM, W.LPARAM)
update_window = bind(user, "UpdateWindow", BOOL, P)
set_pos = bind(user, "SetWindowPos", BOOL, P, P, I, I, I, I, U)
invalidate = bind(user, "InvalidateRect", BOOL, P, RECT, BOOL)
get_cursor = bind(user, "GetCursorPos", BOOL, C.POINTER(W.POINT))
get_monitor = bind(user, "GetMonitorInfoW", BOOL, P, C.POINTER(Monitor))
monitor_at = bind(user, "MonitorFromPoint", P, W.POINT, D)
load_cursor = bind(user, "LoadCursorW", P, P, P)
load_icon = bind(user, "LoadIconW", P, P, P)
client_rect = bind(user, "GetClientRect", BOOL, P, RECT)
track_mouse = bind(user, "TrackMouseEvent", BOOL, C.POINTER(TrackMouse))
set_timer = bind(user, "SetTimer", C.c_size_t, P, C.c_size_t, U, P)
kill_timer = bind(user, "KillTimer", BOOL, P, C.c_size_t)
capture = bind(user, "SetCapture", P, P)
release = bind(user, "ReleaseCapture", BOOL)
begin = bind(user, "BeginPaint", P, P, C.POINTER(Paint))
end = bind(user, "EndPaint", BOOL, P, C.POINTER(Paint))
make_dc = bind(gdi, "CreateCompatibleDC", P, P)
delete_dc = bind(gdi, "DeleteDC", BOOL, P)
select = bind(gdi, "SelectObject", P, P, P)
delete = bind(gdi, "DeleteObject", BOOL, P)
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
notify = bind(shell, "Shell_NotifyIconW", BOOL, D, C.POINTER(NotifyIcon))
shell_message = bind(user, "RegisterWindowMessageW", U, W.LPCWSTR)("TaskbarCreated")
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
    gdip_draw_glyph = bind(gdiplus, "GdipDrawDriverString", I, P, W.LPCWSTR, I, P, P, P, I, P)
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


def surface_scale(monitor_scale):
    """Allow QA to render at 2× without changing the Windows display settings."""
    return 2.0 if os.environ.get("GLASSDESK_FORCE_SCALE") == "2" else monitor_scale


def desktop_bounds(primary=False, device=None, point=None):
    monitor = display_handles().get(device) if device else None
    if not monitor:
        monitor = monitor_at(W.POINT(*(point or ((0, 0) if primary or device else cursor()))), 2)
    info = Monitor(C.sizeof(Monitor))
    if not get_monitor(monitor, C.byref(info)):
        raise C.WinError()
    dpi = U(96)
    get_dpi = bind(C.windll.shcore, "GetDpiForMonitor", C.c_long, P, I, C.POINTER(U), C.POINTER(U))
    get_dpi(monitor, 0, C.byref(dpi), C.byref(U()))
    work, screen = info.work, info.monitor
    return ((work.left, work.top, work.right, work.bottom),
            (screen.left, screen.top, screen.right, screen.bottom), surface_scale(dpi.value / 96))


def desktop(primary=False, device=None, point=None):
    work, _, scale = desktop_bounds(primary, device, point)
    return work, scale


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
        opacity = 255
        if icon and isinstance(color, (tuple, list)):
            opacity = round(color[3] * 255)
            color = "#" + bytes(color[:3]).hex()
        if self.graphics:
            family = P()
            font_handle = P()
            brush = P()
            string_format = P()
            family_name = TYPE["icon_family" if icon else "family"]
            try:
                if gdip_create_family(family_name, None, C.byref(family)) != 0:
                    fallback = TYPE["icon_fallback" if icon else "fallback"]
                    if gdip_create_family(fallback, None, C.byref(family)) != 0:
                        return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                    if icon and value == "\ueea1":
                        value = "\ue950"  # Component in the older MDL2 font
                if gdip_create_font(family, float(self.px(size)), int(weight >= 600), 2,
                                    C.byref(font_handle)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                if gdip_create_brush(argb(color, opacity), C.byref(brush)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                if icon and len(value) == 1 and ord(value) <= 0xffff:
                    # Both icon faces use a square em above a zero-descent
                    # baseline. DrawString's line layout clips its top edge.
                    em = self.px(size)
                    left = self.px(x) + ((self.px(w) - em) // 2 if center else 0)
                    baseline = self.px(y) + (self.px(h) - em) // 2 + em
                    origin = (C.c_float * 2)(left, baseline)
                    if not gdip_draw_glyph(self.graphics, value, 1, font_handle, brush, origin, 1, None):
                        return
                if gdip_create_format(0, 0, C.byref(string_format)) != 0:
                    return self._gdi_text(x, y, w, h, value, size, color, weight, center, icon)
                # Glyphs occupy a single em square. Omit the text layout's
                # overhang padding and ellipsis so the font can fill that square.
                gdip_set_format_flags(string_format, 0x1004 if icon else 0x1000)
                gdip_set_format_align(string_format, 1 if center else 0)
                gdip_set_format_line_align(string_format, 1)
                gdip_set_format_trimming(string_format, 0 if icon else 3)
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
        family = TYPE["icon_family"] if icon else "Segoe UI"
        old = select(self.dc, font(self.px(size), weight, family))
        if icon:
            face = C.create_unicode_buffer(32)
            bind(gdi, "GetTextFaceW", I, P, I, W.LPWSTR)(self.dc, len(face), face)
            if face.value != family:
                select(self.dc, font(self.px(size), weight, TYPE["icon_fallback"]))
                if value == "\ueea1":
                    value = "\ue950"
        set_text(self.dc, rgb(color))
        draw_text(self.dc, value, -1, C.byref(rect), 0x8824 | int(center))
        select(self.dc, old)

    def icon(self, name_or_codepoint, x, y, size_dip, color=None):
        """Draw a named glyph or codepoint in a pixel-snapped DIP square.

        The existing four-argument form is icon(x, y, size, hicon).
        """
        if color is None:
            return self._shell_icon(name_or_codepoint, x, y, size_dip)
        if isinstance(name_or_codepoint, int):
            glyph = chr(name_or_codepoint)
        elif len(name_or_codepoint) == 1:
            glyph = name_or_codepoint
        else:
            glyph = chr(ICON_GLYPHS[name_or_codepoint.lower().replace("-", "_")])
        self.text(x, y, size_dip, size_dip, glyph, size_dip, color, center=True, icon=True)

    def _shell_icon(self, x, y, size, handle):
        icon = handle.bitmap if isinstance(handle, windows_icons.ShellIcon) else handle
        if self.graphics and isinstance(icon, windows_icons.IconBitmap):
            left, top, target = self.px(x), self.px(y), self.px(size)
            if target <= 0:
                return
            # The pending hover handle and the eventual exact-size handle
            # must have the same edge coverage. Upload the filtered PARGB 1:1.
            with windows_icons.pixel_bitmap(icon.pixels_at(target), target, target) as bitmap:
                gdip_draw_image(self.graphics, bitmap, left, top, target, target)
            return
        if not isinstance(handle, windows_icons.IconBitmap):
            self._draw_hicon(x, y, size, handle)

    def _draw_hicon(self, x, y, size, handle):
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


def queue_pointer(surface, name, hit=None, x=0, y=0):
    args = surface, name, hit, x, y
    queue = getattr(surface, "ui_actions", None)
    if queue is not None:
        queue.put((deliver_pointer, args))
    else:
        deliver_pointer(*args)


def deliver_pointer(surface, name, hit, x, y):
    if not surface.visible:
        return
    key = hit[6] if hit else None
    if name == "leave" or (name == "move" and key != surface.hover):
        surface.hover = key
        surface.redraw()
    pressed_hit = hit[:4] + (key,) if hit else None
    if name == "down":
        surface.pressed = pressed_hit
    if name == "cancel":
        surface.pressed = None
    handled = surface.event and surface.event(name, surface, x, y)
    if name == "up":
        pressed, surface.pressed = surface.pressed, None
        if not handled and hit and hit[4] and pressed == pressed_hit:
            hit[4]()
    if name == "context" and not handled and hit and hit[5]:
        hit[5]()
    motion = getattr(surface, "_motion", None)
    if motion:
        pressed_key = surface.pressed[-1] if surface.pressed and surface.pressed[-1] == surface.hover else None
        motion.set_keys(surface.hover, pressed_key)


class _Window:
    windows = {}
    instance = None
    callback = None
    class_name = "GlassDesk.v08.Surface"
    class_style = 0
    extra_style = 0x00200000  # WS_EX_NOREDIRECTIONBITMAP

    def __init__(self, title, render, event=None, on_tray=None, *, activating=False, message_hook=None,
                 role="widget"):
        self.role, self.title = role, title
        window_type = type(self)
        if not window_type.instance:
            window_type.instance = get_module(None)
            window_type.callback = WNDPROC(Surface.dispatch)
            wc = WindowClass(self.class_style, window_type.callback, 0, 0, self.instance, None,
                             load_cursor(None, 32512), None, None, self.class_name)
            if not bind(user, "RegisterClassW", W.ATOM, C.POINTER(WindowClass))(C.byref(wc)):
                raise C.WinError()
        self.render, self.event, self.on_tray = render, event, on_tray
        self.message_hook = message_hook
        self.ui_actions = None
        self.hits = []
        self.scale = 1
        self.appearance = None
        self.animation_speed = 100
        self.bounds = None
        self.position = None
        self.glass = self.visible = self.tracking = False
        self.backdrop = "solid"
        self.hover = self.pressed = None
        self.tray = None
        # Activating search hosts a native EDIT; the other tool windows avoid activation.
        self.hwnd = create((0x80 if activating else 0x08000080) | self.extra_style, self.class_name, title, 0x80000000,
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
            queue_pointer(self, "leave")
            return 0
        if msg == 0x215:
            queue_pointer(self, "cancel")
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
            if msg == 0x201:
                capture(self.hwnd)
            queue_pointer(self, name, hit, x, y)
            if msg == 0x202:
                release()
            return 0
        if self.event and msg in (0x1A, 0x7E, 0x2E0, 0x31E, 0x320, 0x31A, 0x219):
            # A display notification can arrive inside Tk's modal menu loop.
            # Pass only the event, never the message's borrowed LPARAM.
            event = "work_area" if msg == 0x1A and wp == 0x2F else "display"
            if self.ui_actions is not None:
                self.ui_actions.put((self.event, (event, self, 0, 0)))
            else:
                self.event(event, self, 0, 0)
        return None

    def add_tray(self):
        self.tray = NotifyIcon()
        self.tray.size = C.sizeof(self.tray)
        self.tray.hwnd, self.tray.id, self.tray.flags, self.tray.message = self.hwnd, 1, 7, 0x8051
        load_image = bind(user, "LoadImageW", P, P, W.LPCWSTR, U, I, I, U)
        metric = bind(user, "GetSystemMetrics", I, I)
        icon = str(Path(__file__).with_name("assets") / "glassdesk.ico")
        self.tray.icon = (load_image(None, icon, 1, metric(49), metric(50), 0x10)  # small icon, from file
                          or load_icon(None, 32512))
        self.tray.tip = "GlassDesk"
        return bool(notify(0, C.byref(self.tray)))

    def hide(self):
        if self.visible:
            show_window(self.hwnd, 0)
            self.visible = False

    def redraw(self):
        invalidate(self.hwnd, None, False)

    def close(self):
        if self.tray:
            notify(2, C.byref(self.tray))
            self.tray = None
        self.windows.pop(self.hwnd, None)
        destroy(self.hwnd)


def fallback_reason(safe, contrast, material, transparency, backend=None):
    if safe:
        return "safe mode"
    if contrast:
        return "high contrast"
    if material == "Solid" or backend == "solid":
        return "solid material"
    if not transparency:
        return "Windows transparency disabled"
    return None


def composition_color(rgba):
    r, g, b, a = rgba
    return round(255 * a), r, g, b


def shadow_margin(scale):
    return round(max(max(abs(s["x"]), abs(s["y"])) + s["blur"] for s in GLASS["shadow"]) * scale)


def software_skin(canvas, margin, width, height, radius, solid, contrast_rim, color_mode=None, *, shape=None):
    """Rasterize the material once per size/style for an UpdateLayeredWindow host."""
    scale = canvas.scale
    x = y = margin / scale
    w, h = width / scale, height / scale
    radius = shape.radius(width, height, scale) / scale if shape else min(radius, w / 2, h / 2)
    outline = lambda *bounds: shape.path(canvas, *bounds) if shape else canvas.rounded_path(*bounds)
    with shape.shadow_clip(canvas, margin + height) if shape else nullcontext():
        for layer in reversed(GLASS["shadow"]):
            # Integrate the shadow falloff as nested AA silhouettes. The projected
            # composition scene uses native DropShadow with the same two casters.
            previous = 0
            spread = math.ceil(layer["blur"] * scale)
            for px in range(spread, -spread - 1, -1):
                delta = px / scale
                if min(w, h) + 2 * delta <= 0:
                    break
                coverage = layer["color"][3] * math.erfc(2 * px / spread) / 2
                alpha = round(255 * (coverage - previous) / (1 - previous))
                if alpha <= 0:
                    continue
                previous += (1 - previous) * alpha / 255
                path = outline(x + layer["x"] - delta, y + layer["y"] - delta,
                               w + 2 * delta, h + 2 * delta, max(1 / scale, radius + delta))
                if path:
                    try:
                        canvas.fill_shape(path, argb("#" + bytes(layer["color"][:3]).hex(), alpha))
                    finally:
                        gdip_delete_path(path)
    if shape is None:
        canvas.box(x, y, w, h, solid, radius)
    path = outline(x, y, w, h, radius)
    if not path:
        return
    try:
        if shape:
            canvas.fill_shape(path, argb(solid))
        if not contrast_rim:
            # Clamp the lower end to transparent, beyond the sheen's last stop.
            start, finish = W.POINT(0, margin), W.POINT(0, margin + height)
            brush = P()
            sheen = theme.sheen(color_mode)
            top, bottom = (_gradient_argb(sheen[key]) for key in ("top", "bottom"))
            colors = (D * 3)(top, bottom, bottom)
            stops = (C.c_float * 3)(0, GLASS["sheen"]["height_fraction"], 1)
            if not gdip_gradient(C.byref(start), C.byref(finish), colors[0], colors[2], 0, C.byref(brush)):
                try:
                    gdip_gradient_stops(brush, colors, stops, 3)
                    gdip_fill_path(canvas.graphics, brush, path)
                finally:
                    gdip_delete_brush(brush)
    finally:
        gdip_delete_path(path)
    border = theme.border(color_mode)
    stroke_width = GLASS["border"]["width"]
    inset = stroke_width / 2
    path = outline(x + inset, y + inset, w - 2 * inset, h - 2 * inset, radius - inset)
    if path:
        brush, pen = P(), P()
        start, finish = W.POINT(0, margin), W.POINT(0, margin + height)
        def stop(key):
            return argb(contrast_rim) if contrast_rim else _gradient_argb(border[key])
        try:
            if not gdip_gradient(C.byref(start), C.byref(finish), stop("top"), stop("bottom"), 0, C.byref(brush)):
                if not gdip_pen(brush, scale * stroke_width, 2, C.byref(pen)):
                    gdip_draw_path(canvas.graphics, pen, path)
        finally:
            if pen:
                gdip_delete_pen(pen)
            if brush:
                gdip_delete_brush(brush)
            gdip_delete_path(path)


def _gradient_argb(rgba):
    alpha, r, g, b = composition_color(rgba)
    return argb("#" + bytes((r, g, b)).hex(), alpha)


def monitor_wallpaper(screen):
    """Resolve the current IDesktopWallpaper source by monitor coordinates."""
    from uuid import UUID
    if not screen:
        return None
    ole = C.windll.ole32
    create_object = bind(ole, "CoCreateInstance", W.LONG, P, P, D, P, C.POINTER(P))
    free = bind(ole, "CoTaskMemFree", None, P)
    clsid = UUID("c2cf3110-460e-4fc1-b9d0-8a1c0c9cc4bd").bytes_le
    iid = UUID("b92b56a9-8b55-4e14-9a89-0199bbb6f93b").bytes_le
    obj = P()
    if create_object(clsid, None, 23, iid, C.byref(obj)) < 0:
        return None
    try:
        count = U()
        if com_call(obj, 6, I, C.POINTER(U))(obj, C.byref(count)) < 0:
            return None
        for index in range(count.value):
            device, path = P(), P()
            try:
                if com_call(obj, 5, I, U, C.POINTER(P))(obj, index, C.byref(device)) < 0:
                    continue
                rect = W.RECT()
                if com_call(obj, 7, I, P, RECT)(obj, device, C.byref(rect)) < 0:
                    continue
                if (rect.left, rect.top, rect.right, rect.bottom) != screen:
                    continue
                if com_call(obj, 4, I, P, C.POINTER(P))(obj, device, C.byref(path)) == 0 and path:
                    return C.wstring_at(path)
            finally:
                free(path)
                free(device)
    finally:
        com_call(obj, 2, W.ULONG)(obj)


def _current_wallpaper():
    path = C.create_unicode_buffer(32768)
    spi = bind(user, "SystemParametersInfoW", BOOL, U, U, P, U)
    if spi(0x73, len(path), path, 0):  # SPI_GETDESKWALLPAPER
        return path.value
    return None


@lru_cache(maxsize=4)
def _wallpaper_source(screen=None, limit=192):
    def desktop_value(name, default, subkey=r"Control Panel\Desktop"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                return winreg.QueryValueEx(key, name)[0]
        except OSError:
            return default

    active_path = _current_wallpaper()
    current = Path(active_path) if active_path else None
    original = desktop_value("WallPaper", "")
    appdata = os.environ.get("APPDATA")
    transcoded = Path(appdata) / "Microsoft/Windows/Themes/TranscodedWallpaper" if appdata else None
    style = "tile" if desktop_value("TileWallpaper", "0") == "1" else desktop_value("WallpaperStyle", "0")
    # The legacy registry value can refer to the previous static picture
    # during a slideshow or Spotlight session. Spotlight also reuses paths
    # while replacing the decoded image in the current theme.
    background = desktop_value("BackgroundType", None,
                               r"Software\Microsoft\Windows\CurrentVersion\Explorer\Wallpapers")
    candidates = (transcoded, current) if background == 3 else (current, transcoded)
    monitor_path = monitor_wallpaper(screen)
    for path in (Path(monitor_path) if monitor_path else None, *candidates, Path(original) if original else None):
        if path is not None:
            try:
                sample = _wallpaper_bitmap(path, path.stat().st_mtime_ns, limit)
            except OSError:
                continue
            if sample is not None:
                return style, sample
    return style, None


@lru_cache(maxsize=2)
def _wallpaper_bitmap(path, mtime, limit=192):
    """Decode and downsample each wallpaper file once per modification."""
    if not gdiplus_ready():
        return None
    image = P()
    if bind(gdiplus, "GdipLoadImageFromFile", I, W.LPCWSTR, C.POINTER(P))(str(path), C.byref(image)):
        return None
    try:
        w, h = U(), U()
        for axis, value in (("Width", w), ("Height", h)):
            if bind(gdiplus, f"GdipGetImage{axis}", I, P, C.POINTER(U))(image, C.byref(value)) or not value.value:
                return None
        factor = min(1, limit / max(w.value, h.value))
        width, height = max(1, round(w.value * factor)), max(1, round(h.value * factor))
        canvas = ContentCanvas(None, 1, width, height)
        try:
            bind(gdiplus, "GdipSetInterpolationMode", I, P, I)(canvas.graphics, 7)
            if gdip_draw_image(canvas.graphics, image, 0, 0, width, height):
                return None
            bind(gdiplus, "GdipFlush", I, P, I)(canvas.graphics, 1)
            return w.value, h.value, width, height, bytes(canvas.pixels)
        finally:
            canvas.close()
    finally:
        gdip_delete_image(image)


def invalidate_wallpaper():
    _wallpaper_bitmap.cache_clear()
    _wallpaper_source.cache_clear()
    _wallpaper_luma.cache_clear()


def _wallpaper_weights(start, end, size, count, tiled):
    """Return the number of covered screen pixels represented by each sample."""
    def covered(first, last, point):
        if tiled:
            repeats, within = divmod(point, size)
            return repeats * (last - first) + min(max(0, within - first), last - first)
        return min(max(0, point - first), last - first)

    step = size / count
    return [covered(i * step, (i + 1) * step, end) - covered(i * step, (i + 1) * step, start)
            for i in range(count)]


@lru_cache(maxsize=128)
def _wallpaper_luma(position, color_mode=None):
    x, y, width, height = position
    if width <= 0 or height <= 0:
        return None
    monitor = monitor_at(W.POINT(x + width // 2, y + height // 2), 0)
    if not monitor:
        return None
    info = Monitor(C.sizeof(Monitor))
    if not get_monitor(monitor, C.byref(info)):
        return None
    rect = info.monitor
    style, sample = _wallpaper_source((rect.left, rect.top, rect.right, rect.bottom))
    if sample is None:
        return None
    left, top, w, h = rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    if style == "22":  # Span the virtual desktop.
        metric = bind(user, "GetSystemMetrics", I, I)
        left, top, w, h = (metric(i) for i in (76, 77, 78, 79))
    iw, ih, columns, rows, pixels = sample
    if style == "2":  # Stretch.
        image_w, image_h = w, h
    elif style in ("6", "10", "22"):  # Fit, fill, span.
        factor = (min if style == "6" else max)(w / iw, h / ih)
        image_w, image_h = iw * factor, ih * factor
    else:
        image_w, image_h = iw, ih
    tiled = style == "tile"
    if not tiled:
        left += (w - image_w) / 2
        top += (h - image_h) / 2
    horizontal = _wallpaper_weights(x - left, x + width - left, image_w, columns, tiled)
    vertical = _wallpaper_weights(y - top, y + height - top, image_h, rows, tiled)
    coverage = sum(horizontal) * sum(vertical)
    total = width * height
    covered_columns = [(col, dx) for col, dx in enumerate(horizontal) if dx]
    outside = max(0, total - coverage)

    def region():
        for row, dy in enumerate(vertical):
            if dy:
                for col, dx in covered_columns:
                    offset = 4 * (row * columns + col)
                    b, g, r = pixels[offset:offset + 3]
                    yield (r, g, b), dx * dy

        if outside > .001:
            colorref = bind(user, "GetSysColor", D, I)(1)  # COLOR_BACKGROUND
            yield (colorref & 255, colorref >> 8 & 255, colorref >> 16 & 255), outside

    if color_mode:
        # Bound each encoded channel before mixing the tint. Grey with the
        # same WCAG luminance as a saturated pixel can predict a brighter
        # composited background than the actual pixel in Light mode.
        extreme = min if color_mode == "light" else max
        return theme._LINEAR[extreme(extreme(rgb) for rgb, _ in region())]
    light = sum(theme._luminance(rgb) * area for rgb, area in region())
    return min(1, max(0, light / total))


def layered_bitmap(hwnd, dc, pixels, w, h):
    # Top-down, 32-bit BI_RGB DIB containing premultiplied BGRA.
    header = (I * 10)(40, w, -h, (32 << 16) | 1)
    bits = P()
    dib = bind(gdi, "CreateDIBSection", P, P, P, U, C.POINTER(P), P, D)(
        dc, header, 0, C.byref(bits), None, 0)
    if not dib:
        raise C.WinError()
    mem = make_dc(dc)
    old = select(mem, dib)
    try:
        C.memmove(bits, pixels, w * h * 4)
        blend = (C.c_ubyte * 4)(0, 0, 255, 1)
        if not bind(user, "UpdateLayeredWindow", BOOL, P, P, P, P, P, P, D, P, D)(
                hwnd, None, None, C.byref(W.SIZE(w, h)), mem, C.byref(W.POINT()), 0, blend, 2):
            raise C.WinError()
    finally:
        select(mem, old)
        delete_dc(mem)
        delete(dib)


def _release_com(pointer):
    if pointer:
        com_call(pointer, 2, U)(pointer)


def _iid(value):
    import uuid
    return (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(value).bytes_le)


def _query(pointer, iid):
    result = P()
    _check(com_call(pointer, 0, I, P, C.POINTER(P))(pointer, _iid(iid), C.byref(result)))
    return result


def _check(hr):
    if hr < 0:
        raise OSError(f"Composition HRESULT 0x{hr & 0xffffffff:08x}")


class _SizeF(C.Structure):
    _fields_ = [("w", C.c_float), ("h", C.c_float)]


class _MappedSubresource(C.Structure):
    _fields_ = [("data", P), ("row_pitch", U), ("depth_pitch", U)]


class _CompositionDevice:
    """One UI-thread compositor and D3D device shared by all overlay targets."""

    def __init__(self):
        from winrt.runtime.interop import as_interface, interface_pointer
        from winrt.windows.system import DispatcherQueue
        from winrt.windows.system.interop import create_dispatcher_queue_controller
        from winrt.windows.ui.composition import Compositor
        from uuid import UUID

        self.controller = None if DispatcherQueue.get_for_current_thread() else create_dispatcher_queue_controller()
        self.compositor = compositor = Compositor()
        self.device, self.context, self.graphics = P(), P(), P()
        self.upload_texture, self.upload_size = P(), (0, 0)
        interop = as_interface(compositor, UUID("25297d5c-3ad4-4c9c-b5cf-e36a38512330"))
        comp = interface_pointer(interop)
        create_device = bind(C.windll.d3d11, "D3D11CreateDevice", I,
                             P, I, P, U, P, U, U, C.POINTER(P), P, C.POINTER(P))
        try:
            hr = create_device(None, 1, None, 0x20, None, 0, 7, C.byref(self.device), None, C.byref(self.context))
            if hr < 0:  # WARP on systems without a hardware D3D11 device
                _check(create_device(None, 5, None, 0x20, None, 0, 7, C.byref(self.device), None, C.byref(self.context)))
            _check(com_call(comp, 5, I, P, C.POINTER(P))(comp, self.device, C.byref(self.graphics)))
        except Exception:
            self.close()
            raise

    def copy_content(self, target, offset, pixels, w, h):
        # UpdateSubresource lets the driver queue new temporary upload storage
        # for every frame. A single CPU-writable staging texture bounds that
        # storage across all overlays and waits for its prior copy before reuse.
        width, height = self.upload_size
        if w > width or h > height:
            width = max(width, (w + 63) // 64 * 64)
            height = max(height, (h + 63) // 64 * 64)
            # D3D11_TEXTURE2D_DESC: one BGRA8 mip, staging usage, CPU write access.
            desc = (U * 11)(width, height, 1, 1, 87, 1, 0, 3, 0, 0x10000, 0)
            texture = P()
            _check(com_call(self.device, 5, I, P, P, C.POINTER(P))(
                self.device, desc, None, C.byref(texture)))
            _release_com(self.upload_texture)
            self.upload_texture, self.upload_size = texture, (width, height)

        context, texture = self.context, self.upload_texture
        mapped = _MappedSubresource()
        _check(com_call(context, 14, I, P, U, I, U, C.POINTER(_MappedSubresource))(  # Map (WRITE)
            context, texture, 0, 2, 0, C.byref(mapped)))
        try:
            pitch = w * 4
            source = C.cast(pixels, P).value
            if pitch == mapped.row_pitch:
                C.memmove(mapped.data, source, h * pitch)
            else:
                for row in range(h):
                    C.memmove(mapped.data + row * mapped.row_pitch, source + row * pitch, pitch)
        finally:
            com_call(context, 15, None, P, U)(context, texture, 0)  # Unmap

        box = (U * 6)(0, 0, 0, w, h, 1)
        com_call(context, 46, None, P, U, U, U, U, P, U, P)(  # CopySubresourceRegion
            context, target, 0, offset.x, offset.y, 0, texture, 0, box)

    def close(self):
        for key in ("upload_texture", "graphics", "context", "device"):
            _release_com(getattr(self, key))
            setattr(self, key, P())
        self.upload_size = (0, 0)


class _ContentTexture:
    def __init__(self, device, brush):
        from uuid import UUID
        from winrt.runtime.interop import as_interface, interface_pointer

        self.device = device
        self.brush_abi = as_interface(brush, UUID("ad016d79-1e4c-4c0d-9c29-83338c87c162"))
        self.brush = interface_pointer(self.brush_abi)
        self.drawing, self.pending_source, self.size = P(), P(), None
        self.uploaded_pixels = None

    def resize(self, w, h, *, in_place=False):
        if self.size == (w, h):
            return

        if in_place and self.drawing:
            # ICompositionDrawingSurfaceInterop::Resize keeps the existing
            # brush source and drawing interface across successive morph frames.
            _check(com_call(self.drawing, 5, I, W.SIZE)(self.drawing, W.SIZE(w, h)))
        else:
            self.replace_surface(w, h)
        self.size = (w, h)
        self.uploaded_pixels = None

    def replace_surface(self, w, h):
        surface = P()
        # ICompositionGraphicsDevice.CreateDrawingSurface, BGRA8 / premultiplied
        _check(com_call(self.device.graphics, 6, I, _SizeF, I, I, C.POINTER(P))(
            self.device.graphics, _SizeF(w, h), 87, 1, C.byref(surface)))
        try:
            source = _query(surface, "1527540d-42c7-47a6-a408-668f79a90dfb")
            try:
                drawing = _query(surface, "fd04e6e3-fe0c-4c3c-ab19-a07601a576ee")
            except Exception:
                _release_com(source)
                raise
        finally:
            _release_com(surface)
        _release_com(self.drawing)
        _release_com(self.pending_source)
        self.drawing, self.pending_source = drawing, source

    def publish(self):
        if self.pending_source:
            _check(com_call(self.brush, 13, I, P)(self.brush, self.pending_source))
            _release_com(self.pending_source)
            self.pending_source = P()

    def upload(self, pixels, w, h, *, defer_texture=False):
        # A deferred widget resize keeps the old brush source visible until
        # the caller has applied the new host geometry and calls publish().
        self.resize(w, h, in_place=not defer_texture)
        frame = C.string_at(pixels, w * h * 4)
        # A repaint can update hit targets or host geometry with identical pixels.
        # Keep only the last successful upload for this drawing surface.
        if self.uploaded_pixels != frame:
            self.uploaded_pixels = None
            texture, offset = P(), W.POINT()
            # ICompositionDrawingSurfaceInterop.BeginDraw can return an atlas offset.
            _check(com_call(self.drawing, 3, I, P, P, C.POINTER(P), C.POINTER(W.POINT))(
                self.drawing, None, _iid("6f15aaf2-d208-4e89-9ab4-489535d34f9c"), C.byref(texture), C.byref(offset)))
            try:
                self.device.copy_content(texture, offset, frame, w, h)
            finally:
                _release_com(texture)
                _check(com_call(self.drawing, 4, I)(self.drawing))
            self.uploaded_pixels = frame
        if not defer_texture:
            self.publish()

    def close(self):
        _release_com(self.drawing)
        _release_com(self.pending_source)
        self.drawing, self.pending_source = P(), P()
        self.uploaded_pixels = None
        self.brush_abi = None


class ContentCanvas(Canvas):
    """GDI+ draws into real PArgb pixels instead of a GDI-compatible RGB DC."""

    def __init__(self, dc, scale, w, h):
        self.dc, self.scale = dc, scale
        self.width, self.height = w / scale, h / scale
        self.graphics, self.bitmap = P(), P()
        self.hits = []
        self.text_backend = "GDI+"
        self.ink = "#" + bytes(TOKENS["color"]["text_primary"][:3]).hex()
        self.pixels = (C.c_ubyte * (w * h * 4))()
        make = bind(gdiplus, "GdipCreateBitmapFromScan0", I, I, I, I, I, P, C.POINTER(P))
        if make(w, h, w * 4, 0xE200B, self.pixels, C.byref(self.bitmap)):
            raise OSError("GDI+ could not allocate the content bitmap")
        if bind(gdiplus, "GdipGetImageGraphicsContext", I, P, C.POINTER(P))(self.bitmap, C.byref(self.graphics)):
            gdip_delete_image(self.bitmap)
            raise OSError("GDI+ could not open the content bitmap")
        gdip_page_unit(self.graphics, 2)
        gdip_smoothing(self.graphics, 4)
        gdip_text_hint(self.graphics, 3)  # grayscale AA on transparent pixels

    def close(self):
        super().close()
        gdip_delete_image(self.bitmap)

    def text(self, x, y, w, h, value, size, color, weight=400, center=False, icon=False):
        if icon or not self.crisp_text((x, y, w, h), value, size, weight, color, 255, center):
            super().text(x, y, w, h, value, size, color, weight, center, icon)

    def crisp_text(self, bounds, value, size, weight, color, opacity, center):
        """Draw with DirectWrite, which shapes small and semibold type more sharply than GDI+."""
        left, top, width, height = (self.px(edge) for edge in bounds)
        if not value or width <= 0 or height <= 0 or not self.graphics:
            return not value
        from v08_widgets import _cached_widget_pixels, _draw_text_bitmap
        try:
            pixels = _cached_widget_pixels(width, height, value, max(1, self.px(size)), weight, color,
                                           opacity, False, False, center)
            _draw_text_bitmap(self, left, top, width, height, pixels)
        except (OSError, AttributeError):
            return False
        return True

    def line(self, x, y, xx, yy, color, width=1):
        pen = P()
        if bind(gdiplus, "GdipCreatePen1", I, D, C.c_float, I, C.POINTER(P))(
                argb(color), max(1, self.scale * width), 2, C.byref(pen)) == 0:
            try:
                bind(gdiplus, "GdipDrawLineI", I, P, P, I, I, I, I)(
                    self.graphics, pen, self.px(x), self.px(y), self.px(xx), self.px(yy))
            finally:
                gdip_delete_pen(pen)

    def ellipse(self, x, y, diameter, color):
        self.plate(x, y, diameter, diameter, color, diameter / 2, 255)

    def box(self, x, y, w, h, color, radius=0, border=None):
        path = self.rounded_path(x, y, w, h, radius)
        if not path:
            path = P()
            if gdip_path(0, C.byref(path)):
                return
            bind(gdiplus, "GdipAddPathRectangleI", I, P, I, I, I, I)(
                path, self.px(x), self.px(y), self.px(w), self.px(h))
        try:
            if color:
                self.fill_shape(path, argb(color))
            if border:
                pen = P()
                if not bind(gdiplus, "GdipCreatePen1", I, D, C.c_float, I, C.POINTER(P))(
                        argb(border), self.scale, 2, C.byref(pen)):
                    try:
                        gdip_draw_path(self.graphics, pen, path)
                    finally:
                        gdip_delete_pen(pen)
        finally:
            gdip_delete_path(path)

    def fill_shape(self, path, color):
        brush = P()
        if not gdip_create_brush(color, C.byref(brush)):
            try:
                gdip_fill_path(self.graphics, brush, path)
            finally:
                gdip_delete_brush(brush)

    def _draw_hicon(self, x, y, size, handle):
        image = P()
        if not bind(gdiplus, "GdipCreateBitmapFromHICON", I, P, C.POINTER(P))(handle, C.byref(image)):
            try:
                gdip_draw_image(self.graphics, image, self.px(x), self.px(y), self.px(size), self.px(size))
            finally:
                gdip_delete_image(image)

    def clock_text(self, value, caption):
        class LogFont(C.Structure):
            _fields_ = [(k, W.LONG) for k in ("height", "width", "escapement", "orientation", "weight")] + [
                ("flags", C.c_ubyte * 8), ("face", W.WCHAR * 32)]

        make_font = bind(gdiplus, "GdipCreateFontFromLogfontW", I, P, P, C.POINTER(P))
        measure = bind(gdiplus, "GdipMeasureString", I, P, W.LPCWSTR, I, P,
                       C.POINTER(RectF), P, C.POINTER(RectF), P, P)
        fmt = P()
        if bind(gdiplus, "GdipStringFormatGetGenericTypographic", I, C.POINTER(P))(C.byref(fmt)):
            return
        gdip_set_format_flags(fmt, 0x1000 | 0x800 | 0x4000)  # no wrap, measure spaces, no clip
        pad = self.px(TOKENS["space"]["widget_padding"])
        available = self.px(self.width) - 2 * pad

        def draw(text, size, weight, alpha, y, tabular=False, icon=False, inset=0):
            lf = LogFont()
            lf.height, lf.weight = -self.px(size), weight
            lf.face = TYPE["icon_family" if icon else "family"]
            font_handle, brush = P(), P()
            if make_font(self.dc, C.byref(lf), C.byref(font_handle)):
                lf.face = TYPE["icon_fallback" if icon else "fallback"]
                if make_font(self.dc, C.byref(lf), C.byref(font_handle)):
                    return
            try:
                if gdip_create_brush(argb(self.ink, round(255 * alpha)), C.byref(brush)):
                    return
                def extent(s):
                    box = RectF()
                    measure(self.graphics, s, len(s), font_handle, C.byref(RectF(0, 0, 8192, 8192)),
                            fmt, C.byref(box), None, None)
                    return box.width

                if not tabular and not icon and extent(text) > available - inset:
                    while text and extent(text.rstrip() + "…") > available - inset:
                        text = text[:-1]
                    text = text.rstrip() + "…"
                advances = [extent(ch) for ch in text] if tabular else [extent(text)]
                if tabular:
                    digit_width = max(extent(digit) for digit in "0123456789")
                    widths = [digit_width if ch.isdecimal() else a for ch, a in zip(text, advances)]
                else:
                    widths = advances
                if tabular and sum(widths) > available and size > TYPE["caption"]["size"]:
                    draw(text, max(TYPE["caption"]["size"], size * available / sum(widths) - .5),
                         weight, alpha, y, True)
                    return
                x = float(pad + inset)
                for ch, width, advance in zip(text if tabular else [text], widths, advances):
                    rect = RectF(x + (width - advance) / 2, y, max(width + pad, 1), self.px(self.height))
                    gdip_draw_string(self.graphics, ch, len(ch), font_handle, C.byref(rect), fmt, brush)
                    x += width
            finally:
                if brush:
                    gdip_delete_brush(brush)
                gdip_delete_font(font_handle)

        try:
            body_height = self.px(self.height)
            # Vertically center the two baselines as a group inside the padding.
            time_line = self.px(TYPE["clock"]["size"] * 1.25)
            caption_line = self.px(TYPE["caption"]["size"] * 1.5) if caption else 0
            top = max(pad, (body_height - time_line - caption_line) / 2)
            draw(value, TYPE["clock"]["size"], TYPE["clock"]["weight"], TOKENS["color"]["text_primary"][3], top, True)
            if caption:
                y = top + time_line
                draw("\ue787", TOKENS["space"]["icon_small"], 400, TOKENS["color"]["label"][3], y, icon=True)
                draw(caption.upper(), TYPE["caption"]["size"], TYPE["caption"]["weight"],
                     TOKENS["color"]["text_secondary"][3], y, inset=self.px(TOKENS["space"]["icon_small"] + TOKENS["space"]["grid"]))
        finally:
            gdip_delete_format(fmt)


def motion_ms(token, speed):
    return round(MOTION[token] * 100 / speed) if speed else 0


class Motion:
    """Keyed hover/press progress for content painters. Only active keys need frames."""

    TIMER = 2

    def __init__(self, surface):
        self.surface = surface
        self.keys = (None, None)
        self.transitions = {}
        self.timer = 0

    def progress(self, key, now):
        target = tuple(float(key is not None and key == current) for current in self.keys)
        transition = self.transitions.get(key)
        if transition is None:
            return target
        start, began, duration = transition
        elapsed = (now - began) / duration
        if elapsed >= 1:
            return target
        from v08_dock import ease
        fraction = ease(elapsed)
        return tuple(a + (b - a) * fraction for a, b in zip(start, target))

    def hover(self, key):
        return self.progress(key, monotonic())[0]

    def press(self, key):
        return self.progress(key, monotonic())[1]

    def set_keys(self, hover, press):
        keys = hover, press
        if keys == self.keys:
            return
        now = monotonic()
        duration = motion_ms("hover_ms", self.surface.animation_speed) / 1000
        for key in (set(self.keys) | set(keys)) - {None}:
            before = tuple(key == item for item in self.keys)
            after = tuple(key == item for item in keys)
            if before != after and duration:
                self.transitions[key] = self.progress(key, now), now, duration
        self.keys = keys
        if not duration:
            self.transitions.clear()
        if self.transitions and not self.timer:
            self.timer = set_timer(self.surface.hwnd, self.TIMER, 16, None)
            if not self.timer:
                self.transitions.clear()
        self.frame()

    def frame(self):
        now = monotonic()
        for key, (_, began, duration) in list(self.transitions.items()):
            if now - began >= duration:
                del self.transitions[key]
        if not self.transitions and self.timer:
            kill_timer(self.surface.hwnd, self.timer)
            self.timer = 0
        self.surface.redraw()

    def reset(self):
        if self.timer:
            kill_timer(self.surface.hwnd, self.timer)
            self.timer = 0
        self.transitions.clear()
        self.keys = None, None


class Surface(_Window):
    """Material, content and both shadows share the scene and the host HWND."""

    _device = None
    _hide_ids = count(1)
    _hide_complete = 0x8052
    card_shape = None
    optics = optical_layer = None
    pointer_light = covered = False
    halo = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.texture = self.target = self.card_pixels = None
        self.margin = 0
        self.hide_batch = None
        self._motion = None
        self.prepared = False
        self.content_dirty = True
        self._pending_placements = None
        self.ink = None
        self.renderer_error = None
        self.skin = None
        self.adapt_tint = False
        self.chart_contrast = self.role == "widget"
        self.tint_color = None
        self.lifted = self.pressing = False
        try:
            from winrt.windows.ui.composition.interop import create_desktop_window_target
            if Surface._device is None:
                Surface._device = _CompositionDevice()
            self.compositor = c = Surface._device.compositor
            # The search EDIT child and DWM thumbnails must be above this tree.
            self.target = create_desktop_window_target(c, self.hwnd, is_topmost=False)
            self.root_visual = c.create_container_visual()
            self.target.root = self.root_visual
            self.root_visual.opacity = 0
            factor = MOTION["press_scale"]
            self.root_visual.scale = (factor, factor, 1)
            self.interaction = c.create_container_visual()
            self.root_visual.children.insert_at_top(self.interaction)
            self.card = c.create_sprite_visual()
            self.geometry = c.create_rounded_rectangle_geometry()
            self.card.clip = c.create_geometric_clip(self.geometry)
            self.live = c.create_host_backdrop_brush()
            self.tint = c.create_sprite_visual()
            self.tint.brush = c.create_color_brush()
            self.card.children.insert_at_top(self.tint)
            self.sheen = c.create_sprite_visual()
            self.sheen.brush = self.gradient(theme.sheen())
            self.card.children.insert_at_top(self.sheen)

            self.mask = c.create_shape_visual()
            shape = c.create_sprite_shape(self.geometry)
            shape.fill_brush = c.create_color_brush((255, 255, 255, 255))
            self.mask.shapes.append(shape)
            self.mask_surface = c.create_visual_surface()
            self.mask_surface.source_visual = self.mask
            mask_brush = c.create_surface_brush(self.mask_surface)
            self.casters = []
            for layer in reversed(GLASS["shadow"]):
                shadow = c.create_drop_shadow()
                shadow.mask, shadow.color = mask_brush, composition_color(layer["color"])
                caster = c.create_sprite_visual()
                caster.shadow = shadow
                self.interaction.children.insert_at_top(caster)
                self.casters.append((caster, shadow, layer))
            self.interaction.children.insert_at_top(self.card)

            self.rim = c.create_shape_visual()
            self.rim_geometry = c.create_rounded_rectangle_geometry()
            self.stroke = c.create_sprite_shape(self.rim_geometry)
            self.stroke.stroke_brush = self.gradient(theme.border())
            self.rim.shapes.append(self.stroke)
            self.card.children.insert_at_top(self.rim)

            self.face = c.create_sprite_visual()
            brush = c.create_surface_brush()
            self.texture = _ContentTexture(Surface._device, brush)
            self.face.brush = brush
            try:
                # Fractional offsets would resample the text and make it soft.
                brush.snap_to_pixels = True
            except (AttributeError, NotImplementedError, OSError):
                pass  # Windows 10 before version 1903
            self.halo = self.text_halo(brush)
            self.card.children.insert_at_top(self.face)
            easing = tuple(MOTION["easing"])
            self.easing = c.create_cubic_bezier_easing_function(easing[:2], easing[2:])
            self.can_sample = dwm_attr(self.hwnd, 17, C.byref(I(1)), 4) == 0  # USE_HOSTBACKDROPBRUSH
            dwm_attr(self.hwnd, 33, C.byref(I(1)), 4)  # scene supplies its own corners
        except Exception as error:
            self.use_layered(error)

    def text_halo(self, brush):
        """A soft shadow in the shape of the content, shown only on Clear glass."""
        try:
            halo, shadow = self.compositor.create_sprite_visual(), self.compositor.create_drop_shadow()
            shadow.mask = brush
            shadow.color = (150, 0, 0, 0)
            halo.shadow = shadow
            halo.is_visible = False
            self.card.children.insert_at_top(halo)
        except Exception:  # Decoration only, so never lose the composition renderer over it.
            logging.getLogger(__name__).info("Text shadow unavailable", exc_info=True)
            return None
        self.halo_shadow = shadow
        return halo

    def gradient(self, tokens):
        c = self.compositor
        gradient = c.create_linear_gradient_brush()
        gradient.start_point, gradient.end_point = (0, 0), (0, 1)
        for point, stop in ((0, "top"), (1, "bottom")):
            gradient.color_stops.append(c.create_color_gradient_stop(point, composition_color(tokens[stop])))
        return gradient

    def use_layered(self, error):
        if self.optical_layer:
            from liquid_layer import remove
            remove(self)
        if self.target:
            try:
                self.target.root = None
            except OSError:
                pass  # A device removal can already have disconnected the target.
            self.target = None
        if self.texture:
            self.texture.close()
            self.texture = None
        self.renderer_error = f"composition unavailable ({error})"
        get_style = bind(user, "GetWindowLongW", W.LONG, P, I)
        set_style = bind(user, "SetWindowLongW", W.LONG, P, I, W.LONG)
        style = get_style(self.hwnd, -20)
        set_style(self.hwnd, -20, (style & ~self.extra_style) | 0x80000)  # WS_EX_LAYERED

    def style(self, tint, opacity, radius, solid, reason=None, contrast_rim=None, color_mode=None):
        color_mode = color_mode or theme.mode()
        value = tint, opacity, radius, solid, reason, contrast_rim, color_mode
        if value == self.appearance:
            self.update_tint(self.position)
            return
        radius_changed = self.appearance is not None and self.radius != radius
        self.appearance = value
        self.prepared = False
        self.radius, self.skin = radius, None
        cause = reason or self.renderer_error
        if self.target and not self.can_sample:
            cause = cause or "host backdrop unavailable"
        self.glass = cause is None
        self.backdrop = "host-backdrop" if self.glass else "solid"
        self.fallback = cause
        renderer = "composition" if self.target else "layered"
        logging.getLogger(__name__).info("%s [%s] %s/%s%s", self.title, self.role, renderer, self.backdrop,
                                         f" ({cause})" if cause else "")
        if self.target:
            try:
                self.card.brush = self.live if self.glass else self.compositor.create_color_brush((255, *bytes.fromhex(solid[1:])))
                self.tint.is_visible = self.glass
                self.stroke.stroke_brush = (self.compositor.create_color_brush((255, *bytes.fromhex(contrast_rim[1:])))
                                            if contrast_rim else self.gradient(theme.border(color_mode)))
                self.sheen.brush = self.gradient(theme.sheen(color_mode))
                if self.halo is not None:
                    self.halo_shadow.color = (120, 255, 255, 255) if color_mode == "light" else (150, 0, 0, 0)
                self.sheen.is_visible = not contrast_rim
                if radius_changed and self.card_pixels:
                    self.resize_scene(*self.card_pixels)
            except OSError as error:
                self.recover_composition(error)
                return
        self.update_tint(self.position)
        self.redraw()

    def update_tint(self, position):
        if not self.glass or not self.target:
            return
        tint, opacity, _, _, _, _, color_mode = self.appearance
        base = opacity / 100
        backdrop = None
        if self.adapt_tint and position is not None:
            backdrop = _wallpaper_luma(position, color_mode)
            if backdrop is None:
                backdrop = 0 if color_mode == "light" else 1
        rgb, alpha = theme.glass_brush(self.role, backdrop, color_mode, tint=tint, base=base,
                                       charts=self.chart_contrast)
        color = (alpha, *rgb)
        if self.tint_color != color:
            try:
                self.tint.brush = self.compositor.create_color_brush(color)
            except OSError as error:
                self.recover_composition(error)
            else:
                self.tint_color = color

    def recover_composition(self, error):
        style, self.appearance = self.appearance, None
        self.use_layered(error)
        self.style(*style)

    @property
    def content_origin(self):
        """Card origin in host client pixels after placement, including the shadow gutter."""
        return self.margin, self.margin

    @property
    def motion(self):
        """Opt in from a content painter via surface.motion.hover(key) / press(key)."""
        if self._motion is None:
            self._motion = Motion(self)
        return self._motion

    def prepare(self, w, h, scale, *, defer_scene=False):
        """Upload a complete frame without showing or moving the HWND."""
        scale = surface_scale(scale)
        size = round(w * scale), round(h * scale)
        self.margin = shadow_margin(scale)
        self.card_pixels, self.scale = (size, scale), scale
        dc = bind(user, "GetDC", P, P)(self.hwnd)
        try:
            self.draw_content(dc, defer_texture=defer_scene)
        finally:
            bind(user, "ReleaseDC", I, P, P)(self.hwnd, dc)
        if self.target and not defer_scene:
            try:
                self.resize_scene(size, scale)
            except OSError as error:
                self.recover_composition(error)
                return self.prepare(w, h, scale)
        self.prepared = True

    @contextmanager
    def prepare_placement(self, placements):
        """Let the normal layout resolve a position and DPI without showing the HWND."""
        self._pending_placements = placements
        try:
            yield
        finally:
            self._pending_placements = None

    def place(self, x, y, w, h, scale, topmost):
        scale = surface_scale(scale)
        size = round(w * scale), round(h * scale)
        position = x, y, *size
        self.update_tint(position)
        if self._pending_placements is not None:
            self.prepare(w, h, scale)
            self._pending_placements.append((self, (x, y, w, h, scale, topmost)))
            return
        new_size = self.card_pixels != (size, scale)
        first_frame = new_size or not self.visible
        live_widget = self.visible and self.role == "widget"
        if new_size or (not self.visible and not self.prepared):
            self.prepare(w, h, scale, defer_scene=live_widget)
        bounds = x - self.margin, y - self.margin, size[0] + 2 * self.margin, size[1] + 2 * self.margin, scale, topmost
        moved = self.bounds != bounds
        self.position = position
        if self.optics:
            from liquid_layer import sync
            sync(self)
        if not self.visible:
            self.cancel_hide()
            # Queue the fade with the first shown frame, before the overlay commit.
            self.fade(True)
        if moved or not self.visible:
            resize = not self.bounds or self.bounds[2:4] != bounds[2:4]
            flags = 0x10 | (0x100 if resize else 0x1)  # NOACTIVATE; NOCOPYBITS on resize, NOSIZE on move
            if resize and live_widget and self.target:
                # Keep the previous frame intact while updating its host bounds.
                flags |= 0x8  # SWP_NOREDRAW
            if not self.visible:
                flags |= 0x40  # SHOWWINDOW: reveal and position the retained scene together.
            if self.bounds and self.bounds[-1] == topmost and self.visible:
                flags |= 0x4  # NOZORDER
            if not set_pos(self.hwnd, P(-1 if topmost else -2), *bounds[:4], flags):
                raise C.WinError()
            self.bounds = bounds
        if live_widget and self.prepared and self.target:
            # No message dispatch between these visual mutations. The compositor
            # submits the new clip, rim, casters and populated texture together.
            try:
                self.resize_scene(size, scale)
                self.texture.publish()
            except OSError as error:
                self.recover_composition(error)
                self.prepare(w, h, scale)
        # Resizing replaces the texture in the same UI-thread turn as geometry.
        # A pure move repositions only the one HWND carrying the entire scene.
        if not first_frame and not moved:
            self.redraw()
        self.visible = True
        self.prepared = False
        if first_frame and not self.content_dirty:
            bind(user, "ValidateRect", BOOL, P, RECT)(self.hwnd, None)

    def resize_scene(self, size, scale):
        width, height = size
        radius = min(self.radius * scale, width / 2, height / 2)
        border = GLASS["border"]["width"] * scale
        origin = (self.margin, self.margin, 0)
        self.card.offset = origin
        self.card.size = self.geometry.size = size
        self.interaction.center_point = self.root_visual.center_point = (self.margin + width / 2, self.margin + height / 2, 0)
        self.tint.size = self.face.size = self.rim.size = self.mask.size = self.mask_surface.source_size = size
        if self.halo is not None:
            self.halo.size = size
            self.halo_shadow.blur_radius = 6 * scale
            self.halo_shadow.offset = (0, scale, 0)
        self.sheen.size = (width, height * GLASS["sheen"]["height_fraction"])
        self.geometry.corner_radius = (radius, radius)
        self.rim_geometry.size = (width - border, height - border)
        self.rim_geometry.offset = (border / 2, border / 2)
        inner_radius = max(0, radius - border / 2)
        self.rim_geometry.corner_radius = (inner_radius, inner_radius)
        self.stroke.stroke_thickness = border
        for caster, shadow, layer in self.casters:
            caster.offset, caster.size = origin, size
            shadow.blur_radius = layer["blur"] * scale
            shadow.offset = (layer["x"] * scale, layer["y"] * scale, 0)
        if self.card_shape is not None:
            self.card_shape.resize_scene(self, size, scale)

    def transform(self, key, value):
        if not self.target:
            return
        if self.animation_speed:
            animation = self.compositor.create_vector3_key_frame_animation()
            animation.duration = timedelta(milliseconds=motion_ms("hover_ms", self.animation_speed))
            animation.insert_key_frame(1, value, self.easing)
            self.interaction.start_animation(key, animation)
        else:
            self.interaction.stop_animation(key)
            setattr(self.interaction, key.lower(), value)

    def set_hover(self, lifted):
        if lifted != self.lifted:
            self.lifted = lifted
            self.transform("Offset", (0, round(MOTION["hover_lift"] * self.scale) if lifted else 0, 0))

    def set_press(self, pressing):
        if pressing != self.pressing:
            self.pressing = pressing
            factor = MOTION["press_scale"] if pressing else 1
            self.transform("Scale", (factor, factor, 1))

    def message(self, msg, wp, lp):
        if msg == 0x113 and self._motion and wp == self._motion.timer:
            self._motion.frame()
            return 0
        if msg == self._hide_complete:
            self.finish_hide(wp)
            return 0
        if self.position and self.hide_batch and msg == 0x84:
            return -1
        if self.position and msg == 0x84:  # WM_NCHITTEST, screen coordinates
            x, y, w, h = self.position
            px, py = C.c_short(lp & 65535).value - x, C.c_short((lp >> 16) & 65535).value - y
            if self.card_shape is None:
                r = min(self.radius * self.scale, w / 2, h / 2)
                dx, dy = max(r - px, 0, px - (w - r)), max(r - py, 0, py - (h - r))
                inside = dx * dx + dy * dy <= r * r
            else:
                inside = self.card_shape.contains(w, h, self.scale, px, py)
            if not inside:
                return -1  # HTTRANSPARENT in the shadow gutter and cut-away corners
        if self.position and msg in (0x200, 0x201, 0x202, 0x205):
            x = C.c_short(lp & 65535).value - self.margin
            y = C.c_short((lp >> 16) & 65535).value - self.margin
            lp = (x & 65535) | ((y & 65535) << 16)
            if msg == 0x200 and self.optical_layer and self.pointer_light and self.visible:
                from liquid_layer import sync
                sync(self, (x, y))
            if msg == 0x200 and self.role == "widget":
                self.set_hover(True)
        if msg == 0x2A3:
            if self.optical_layer and self.pointer_light:
                from liquid_layer import sync
                self.optical_layer.last = None
                sync(self)
            self.set_hover(False)
        if self.role == "widget" and msg in (0x201, 0x202, 0x215):
            self.set_press(msg == 0x201)
        return super().message(msg, wp, lp)

    def paint(self):
        ps = Paint()
        dc = begin(self.hwnd, C.byref(ps))
        try:
            # Exposing an HWND can generate WM_PAINT long after place() returns.
            # Both composition and layered windows retain the last uploaded image.
            if self.card_pixels and self.content_dirty:
                self.draw_content(dc)
        finally:
            end(self.hwnd, C.byref(ps))

    def redraw(self):
        self.content_dirty = True
        if self.prepared and not self.visible:
            # Hidden HWNDs need not receive WM_PAINT. Refresh their retained
            # content when a clock boundary or a completed icon load changes it.
            (w, h), scale = self.card_pixels
            self.prepare(w / scale, h / scale, scale)
        else:
            super().redraw()

    def draw_content(self, dc, *, defer_texture=False):
        (w, h), scale = self.card_pixels
        self.content_dirty = True
        canvas = ContentCanvas(dc, scale, w, h)
        self.content_dirty = False
        try:
            if self.ink:
                canvas.ink = self.ink
            self.render(self, canvas)
            self.hits = canvas.hits
            bind(gdiplus, "GdipFlush", I, P, I)(canvas.graphics, 1)
            if self.target:
                try:
                    self.texture.upload(canvas.pixels, w, h, defer_texture=defer_texture)
                except OSError as error:
                    self.recover_composition(error)
            if not self.target:
                self.paint_layered(canvas, w, h)
        except Exception:
            self.content_dirty = True
            raise
        finally:
            canvas.close()

    def paint_layered(self, face, w, h):
        m = self.margin
        width, height = w + 2 * m, h + 2 * m
        frame = ContentCanvas(face.dc, self.scale, width, height)
        try:
            if self.skin is None or self.skin[0] != self.card_pixels:
                software_skin(frame, m, w, h, self.radius, self.appearance[3], self.appearance[5],
                              self.appearance[6], shape=self.card_shape)
                bind(gdiplus, "GdipFlush", I, P, I)(frame.graphics, 1)
                self.skin = self.card_pixels, bytes(frame.pixels)
            else:
                C.memmove(frame.pixels, self.skin[1], len(frame.pixels))
            # A translated texture brush clips content against the same AA
            # silhouette as the material, including during a resize.
            x, y, width_dip, height_dip = (value / self.scale for value in (m, m, w, h))
            if self.card_shape is None:
                path = frame.rounded_path(x, y, width_dip, height_dip, self.radius)
            else:
                radius = self.card_shape.radius(w, h, self.scale) / self.scale
                path = self.card_shape.path(frame, x, y, width_dip, height_dip, radius)
            brush = P()
            try:
                if path and not bind(gdiplus, "GdipCreateTexture", I, P, I, C.POINTER(P))(
                        face.bitmap, 4, C.byref(brush)):
                    bind(gdiplus, "GdipTranslateTextureTransform", I, P, C.c_float, C.c_float, I)(brush, m, m, 0)
                    gdip_fill_path(frame.graphics, brush, path)
            finally:
                if brush:
                    gdip_delete_brush(brush)
                if path:
                    gdip_delete_path(path)
            bind(gdiplus, "GdipFlush", I, P, I)(frame.graphics, 1)
            layered_bitmap(self.hwnd, face.dc, frame.pixels, width, height)
        finally:
            frame.close()

    def fade(self, opening):
        if not self.target:
            return 0
        speed = self.animation_speed
        # Give Clock open room for the compositor's first and last display samples.
        if opening and self.title == "GlassDesk Clock":
            duration = round(150 * 100 / speed) if speed else 0
        else:
            duration = motion_ms("open_close_ms", speed)
        factor = 1 if opening else MOTION["press_scale"]
        scale = (factor, factor, 1)
        if not duration:
            self.root_visual.stop_animation("Opacity")
            self.root_visual.stop_animation("Scale")
            self.root_visual.opacity = float(opening)
            self.root_visual.scale = scale
            return 0
        opacity = self.compositor.create_scalar_key_frame_animation()
        zoom = self.compositor.create_vector3_key_frame_animation()
        for key, animation, value in (("Opacity", opacity, float(opening)), ("Scale", zoom, scale)):
            # An implicit starting keyframe continues from the current presentation
            # value, including when a second hotkey reverses an unfinished fade.
            animation.duration = timedelta(milliseconds=duration)
            animation.insert_key_frame(1, value, self.easing)
            self.root_visual.start_animation(key, animation)
        return duration

    def cancel_hide(self):
        if self.hide_batch:
            batch, token, _ = self.hide_batch
            self.hide_batch = None
            batch.remove_completed(token)

    def finish_hide(self, sequence):
        if self.hide_batch and sequence == self.hide_batch[2]:
            self.cancel_hide()
            show_window(self.hwnd, 0)

    def hide(self):
        if not self.visible:
            return
        self.set_hover(False)
        self.set_press(False)
        self.hover = self.pressed = None
        if self._motion:
            self._motion.reset()
        if self.target and self.animation_speed:
            from winrt.windows.ui.composition import CompositionBatchTypes
            batch = self.compositor.create_scoped_batch(CompositionBatchTypes.ANIMATION)
            sequence = next(self._hide_ids)

            def completed(*_):
                if self.ui_actions is not None:
                    self.ui_actions.put((self.finish_hide, (sequence,)))
                else:
                    post_message(self.hwnd, self._hide_complete, sequence, 0)

            self.hide_batch = batch, batch.add_completed(completed), sequence
            self.visible = False
            try:
                self.fade(False)
            finally:
                batch.end()
        else:
            self.fade(False)
            super().hide()

    def close(self):
        if self.optical_layer:
            from liquid_layer import remove
            remove(self)
        self.cancel_hide()
        if self._motion:
            self._motion.reset()
        if self.target:
            self.target.root = None
        if self.texture:
            self.texture.close()
        super().close()
        if not self.windows and Surface._device:
            Surface._device.close()
            Surface._device = None


# Compatibility for the digital clock content painter.
CompositionClock = Surface
