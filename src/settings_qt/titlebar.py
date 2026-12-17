"""Windows hit testing and mouse input for the QML caption."""

import ctypes
from ctypes import wintypes
from functools import cache

from .windows import GWL_STYLE, SWP_REFRESH_FRAME, WM_NCDESTROY, _bind


WM_SIZE = 0x0005
WM_CANCELMODE = 0x001F
WM_GETMINMAXINFO = 0x0024
WM_STYLECHANGING = 0x007C
WM_NCCALCSIZE = 0x0083
WM_NCHITTEST = 0x0084
WM_NCMOUSEMOVE = 0x00A0
WM_NCLBUTTONDOWN = 0x00A1
WM_NCLBUTTONDBLCLK = 0x00A3
WM_SYSCOMMAND = 0x0112
WM_MOUSEMOVE = 0x0200
WM_LBUTTONUP = 0x0202
WM_CAPTURECHANGED = 0x0215
WM_NCMOUSELEAVE = 0x02A2
HTCAPTION = 2
HTMINBUTTON = 8
HTMAXBUTTON = 9
HTCLOSE = 20
WS_THICKFRAME = 0x00040000
WS_DLGFRAME = 0x00400000

CAPTION_BUTTONS = {
    HTMINBUTTON: "captionMinimize",
    HTMAXBUTTON: "captionMaximize",
    HTCLOSE: "captionClose",
}
SYSTEM_COMMANDS = {HTMINBUTTON: 0xF020, HTMAXBUTTON: 0xF030, HTCLOSE: 0xF060}
SC_RESTORE = 0xF120
TME_LEAVE = 0x00000002
TME_NONCLIENT = 0x00000010
MONITOR_DEFAULTTONEAREST = 2


def mouse_point(lparam):
    # Screen coordinates are signed, including on monitors above or left of primary.
    return wintypes.POINT(ctypes.c_short(lparam).value, ctypes.c_short(lparam >> 16).value)


def caption_hit_test(x, y, scale, regions):
    """Identify the painted caption region at a physical client pixel."""
    # Qt paints a DIP rectangle into the pixels whose centers it covers.
    x, y = (x + 0.5) / scale, (y + 0.5) / scale
    for code, (left, top, right, bottom) in regions:
        if left <= x < right and top <= y < bottom:
            return code
    return None


# Keep each callback alive for its HWND, including across Settings hide/show.
_callbacks = {}


class TrackMouseEvent(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hwnd", wintypes.HWND), ("hover_time", wintypes.DWORD)]


class MinMaxInfo(ctypes.Structure):
    _fields_ = [(name, wintypes.POINT) for name in
                ("reserved", "max_size", "max_position", "min_track", "max_track")]


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD)]


class StyleStruct(ctypes.Structure):
    _fields_ = [("old", wintypes.DWORD), ("new", wintypes.DWORD)]


def _caption_style(style):
    # WS_CAPTION combines WS_BORDER and WS_DLGFRAME. Clear only the
    # dialog-frame bit to hide DWM's buttons while retaining the shell's
    # maximize and system-menu styles. The Mica subclass handles activation.
    return (style | WS_THICKFRAME) & ~WS_DLGFRAME


@cache
def _native_api():
    user = ctypes.WinDLL("user32")
    controls = ctypes.WinDLL("comctl32")
    message = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    callback_type = ctypes.WINFUNCTYPE(wintypes.LPARAM, *message, ctypes.c_size_t, ctypes.c_size_t)
    for name, result, args in (
        ("DefWindowProcW", wintypes.LPARAM, message),
        ("PostMessageW", wintypes.BOOL, message),
        ("ScreenToClient", wintypes.BOOL, (wintypes.HWND, ctypes.POINTER(wintypes.POINT))),
        ("GetClientRect", wintypes.BOOL, (wintypes.HWND, ctypes.POINTER(wintypes.RECT))),
        ("TrackMouseEvent", wintypes.BOOL, (ctypes.POINTER(TrackMouseEvent),)),
        ("SetCapture", wintypes.HWND, (wintypes.HWND,)),
        ("GetCapture", wintypes.HWND, ()),
        ("ReleaseCapture", wintypes.BOOL, ()),
        ("IsZoomed", wintypes.BOOL, (wintypes.HWND,)),
        ("MonitorFromWindow", wintypes.HMONITOR, (wintypes.HWND, wintypes.DWORD)),
        ("GetDpiForWindow", wintypes.UINT, (wintypes.HWND,)),
        ("GetSystemMetricsForDpi", ctypes.c_int, (ctypes.c_int, wintypes.UINT)),
        ("MonitorFromRect", wintypes.HMONITOR, (ctypes.POINTER(wintypes.RECT), wintypes.DWORD)),
        ("GetMonitorInfoW", wintypes.BOOL, (wintypes.HMONITOR, ctypes.POINTER(MonitorInfo))),
        ("GetWindowLongW", ctypes.c_long, (wintypes.HWND, ctypes.c_int)),
        ("SetWindowLongW", ctypes.c_long, (wintypes.HWND, ctypes.c_int, ctypes.c_long)),
        ("SetWindowPos", wintypes.BOOL, (wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)),
    ):
        _bind(user, name, result, *args)
    _bind(controls, "DefSubclassProc", wintypes.LPARAM, *message)
    subclass = (wintypes.HWND, callback_type, ctypes.c_size_t)
    _bind(controls, "SetWindowSubclass", wintypes.BOOL, *subclass, ctypes.c_size_t)
    _bind(controls, "RemoveWindowSubclass", wintypes.BOOL, *subclass)
    return user, controls, callback_type


def _fit_maximized_frame(user, hwnd, lparam):
    # A hidden Explorer tray can leave the outer maximize rectangle as large
    # as the monitor. Keep both resize borders symmetric so Qt locates the
    # client correctly when the dock reserves space along one edge.
    monitor = user.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
    info = MonitorInfo(ctypes.sizeof(MonitorInfo))
    if not user.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return
    screen, work = info.monitor, info.work
    dpi = user.GetDpiForWindow(hwnd) or 96
    pad = user.GetSystemMetricsForDpi(92, dpi)  # SM_CXPADDEDBORDER
    dx = user.GetSystemMetricsForDpi(32, dpi) + pad
    dy = user.GetSystemMetricsForDpi(33, dpi) + pad
    limits = MinMaxInfo.from_address(lparam)
    limits.max_position.x = work.left - screen.left - dx
    limits.max_position.y = work.top - screen.top - dy
    limits.max_size.x = work.right - work.left + 2*dx
    limits.max_size.y = work.bottom - work.top + 2*dy


def _fit_maximized_client(user, lparam):
    # Both forms of WM_NCCALCSIZE start with the proposed window RECT.
    bounds = wintypes.RECT.from_address(lparam)
    monitor = user.MonitorFromRect(ctypes.byref(bounds), MONITOR_DEFAULTTONEAREST)
    info = MonitorInfo(ctypes.sizeof(MonitorInfo))
    if not user.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    # The invisible resize frame extends beyond the work area when maximized.
    bounds.left = max(bounds.left, info.work.left)
    bounds.top = max(bounds.top, info.work.top)
    bounds.right = min(bounds.right, info.work.right)
    bounds.bottom = min(bounds.bottom, info.work.bottom)
    return True


def _system_action(user, hwnd, code):
    command = SYSTEM_COMMANDS[code]
    if code == HTMAXBUTTON and user.IsZoomed(hwnd):
        command = SC_RESTORE
    user.PostMessageW(hwnd, WM_SYSCOMMAND, command, 0)


def toggle_native_maximized(hwnd):
    user, _, _ = _native_api()
    _system_action(user, hwnd, HTMAXBUTTON)


def install_caption(window, hwnd):
    if hwnd in _callbacks:
        return True

    from PySide6.QtCore import QPointF
    from PySide6.QtQuick import QQuickItem

    user, controls, callback_type = _native_api()
    buttons = {code: window.findChild(QQuickItem, name) for code, name in CAPTION_BUTTONS.items()}
    drag_area = window.findChild(QQuickItem, "captionDragArea")
    subclass_id = 2  # The Mica activation subclass uses 1.
    hover = pressed = 0

    def regions():
        for code, item in (*buttons.items(), (HTCAPTION, drag_area)):
            position = item.mapToScene(QPointF())
            left, top = position.x(), position.y()
            right, bottom = left + item.width(), top + item.height()
            if code == HTCAPTION and not user.IsZoomed(hwnd):
                # Leave the existing QML top and left resize strips usable.
                left += window.property("resizeMargin")
                top += window.property("resizeMargin")
            yield code, (left, top, right, bottom)

    def hit(point):
        # An odd-sized HWND can round to a different width in Qt DIPs.
        bounds = wintypes.RECT()
        if (user.GetClientRect(hwnd, ctypes.byref(bounds))
                and 0 <= point.x < bounds.right and 0 <= point.y < bounds.bottom):
            return caption_hit_test(point.x, point.y, window.devicePixelRatio(), regions())

    def show_hover(code):
        nonlocal hover
        code = code if code in buttons else 0
        if code != hover:
            hover = code
            window.setProperty("nativeCaptionHover", code)

    def show_press(code):
        nonlocal pressed
        pressed = code
        window.setProperty("nativeCaptionPress", code)

    @callback_type
    def caption_proc(handle, message, wparam, lparam, subclass, _):
        if message == WM_NCDESTROY:
            controls.RemoveWindowSubclass(handle, caption_proc, subclass)
            _callbacks.pop(handle, None)
        elif message == WM_SIZE:
            # Qt can report fullscreen when the maximized client covers the
            # monitor exactly, for example on a desktop with no taskbar.
            window.setProperty("nativeMaximized", bool(user.IsZoomed(handle)))
        elif message == WM_STYLECHANGING and ctypes.c_int(wparam).value == GWL_STYLE:
            style = StyleStruct.from_address(lparam)
            style.new = _caption_style(style.new)
        elif message == WM_GETMINMAXINFO:
            result = controls.DefSubclassProc(handle, message, wparam, lparam)
            _fit_maximized_frame(user, handle, lparam)
            return result
        elif message == WM_NCCALCSIZE:
            # Qt owns the whole client, including the caption. Retain the
            # work-area inset for the invisible maximized resize frame.
            if not user.IsZoomed(handle) or _fit_maximized_client(user, lparam):
                return 0
        elif message == WM_NCHITTEST:
            point = mouse_point(lparam)
            if user.ScreenToClient(handle, ctypes.byref(point)):
                code = hit(point)
                if code is not None:
                    return code
        elif message == WM_NCMOUSEMOVE and wparam in (*buttons, HTCAPTION):
            if wparam in buttons and not hover:
                tracking = TrackMouseEvent(ctypes.sizeof(TrackMouseEvent),
                                           TME_NONCLIENT | TME_LEAVE, handle, 0)
                user.TrackMouseEvent(ctypes.byref(tracking))
            show_hover(wparam)
            return user.DefWindowProcW(handle, message, wparam, lparam)
        elif message == WM_NCMOUSELEAVE:
            show_hover(0)
        elif message in (WM_NCLBUTTONDOWN, WM_NCLBUTTONDBLCLK):
            if wparam in buttons:
                user.SetCapture(handle)
                show_hover(wparam)
                show_press(wparam)
                return 0
            if wparam == HTCAPTION:
                return user.DefWindowProcW(handle, message, wparam, lparam)
        elif pressed and message in (WM_MOUSEMOVE, WM_LBUTTONUP):
            code = hit(mouse_point(lparam))
            show_hover(code)
            if message == WM_LBUTTONUP:
                clicked = code == pressed
                show_press(0)
                user.ReleaseCapture()
                if clicked:
                    _system_action(user, handle, code)
            return 0
        elif pressed and message in (WM_CANCELMODE, WM_CAPTURECHANGED):
            show_press(0)
            show_hover(0)
            if message == WM_CANCELMODE and user.GetCapture() == handle:
                user.ReleaseCapture()
        elif message == WM_MOUSEMOVE:
            show_hover(0)
        return controls.DefSubclassProc(handle, message, wparam, lparam)

    if not controls.SetWindowSubclass(hwnd, caption_proc, subclass_id, 0):
        return False
    _callbacks[hwnd] = caption_proc
    window.setProperty("nativeMaximized", bool(user.IsZoomed(hwnd)))
    style = user.GetWindowLongW(hwnd, GWL_STYLE)
    caption_style = _caption_style(style)
    if style != caption_style:
        user.SetWindowLongW(hwnd, GWL_STYLE, caption_style)
    user.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_REFRESH_FRAME)
    return True
