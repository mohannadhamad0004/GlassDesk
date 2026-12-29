"""Win32 integration for the settings process."""

import ctypes
from ctypes import wintypes
from functools import cache
import sys


SETTINGS_CHANGED = "GlassDesk.SettingsChanged"
SETTINGS_ACTION = "GlassDesk.SettingsAction"
PIN_NAVIGATION = "GlassDesk.PinNavigation"
SETTINGS_NAVIGATION_WINDOW = "GlassDesk.SettingsNavigationWindow"
SETTINGS_PAGES = ("appearance", "dock", "widgets", "clock", "startup", "search", "about")
TOGGLE_OVERLAYS = 1
EXIT_GLASSDESK = 2
HWND_BROADCAST = 0xFFFF
PER_MONITOR_AWARE_V2 = -4
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMWCP_ROUND = 2
DWMSBT_NONE = 1
DWMSBT_MAINWINDOW = 2
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CAPTION = 0x00C00000
WS_EX_LAYERED = 0x00080000
WM_NCACTIVATE = 0x0086
WM_NCDESTROY = 0x0082
SWP_REFRESH_FRAME = 0x0037  # FRAMECHANGED | NOACTIVATE | NOZORDER | NOMOVE | NOSIZE


def _bind(dll, name, result, *arguments):
    function = getattr(dll, name)
    function.restype, function.argtypes = result, arguments
    return function


def enable_per_monitor_v2():
    if sys.platform == "win32":
        user = ctypes.WinDLL("user32")
        set_context = _bind(user, "SetProcessDpiAwarenessContext", wintypes.BOOL, ctypes.c_void_p)
        # Qt also defaults to PMv2. Windows can reject a second request after initialization.
        set_context(ctypes.c_void_p(PER_MONITOR_AWARE_V2))


def broadcast_settings_changed():
    if sys.platform != "win32":
        return
    user = ctypes.WinDLL("user32")
    register = _bind(user, "RegisterWindowMessageW", wintypes.UINT, wintypes.LPCWSTR)
    post = _bind(user, "PostMessageW", wintypes.BOOL, wintypes.HWND, wintypes.UINT,
                 wintypes.WPARAM, wintypes.LPARAM)
    message = register(SETTINGS_CHANGED)
    if message:
        post(HWND_BROADCAST, message, 0, 0)


def overlay_action(hwnd, action):
    """Post a recovery action to the overlay window."""
    if sys.platform != "win32" or not hwnd:
        return 0
    user = ctypes.WinDLL("user32")
    register = _bind(user, "RegisterWindowMessageW", wintypes.UINT, wintypes.LPCWSTR)
    message = register(SETTINGS_ACTION)
    if not message:
        return 0
    post = _bind(user, "PostMessageW", wintypes.BOOL, wintypes.HWND, wintypes.UINT,
                 wintypes.WPARAM, wintypes.LPARAM)
    return post(hwnd, message, action, 0)


def _set_window_property(hwnd, name, value):
    set_property = _bind(ctypes.windll.user32, "SetPropW", wintypes.BOOL,
                         wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE)
    return bool(set_property(hwnd, name, value))


def _take_navigation_code(owner):
    remove_property = _bind(ctypes.windll.user32, "RemovePropW", wintypes.HANDLE,
                            wintypes.HWND, wintypes.LPCWSTR)
    return remove_property(owner, PIN_NAVIGATION)


def register_settings_window(owner, hwnd):
    # The reverse association prevents a recycled HWND from matching the owner.
    if _set_window_property(hwnd, SETTINGS_NAVIGATION_WINDOW, owner):
        _set_window_property(owner, SETTINGS_NAVIGATION_WINDOW, hwnd)


def request_settings_navigation(owner, page, section=None, review=False):
    """Queue the latest request and indicate whether a Settings HWND can read it."""
    if sys.platform != "win32" or not owner or page not in SETTINGS_PAGES:
        return False
    if page == "dock" and section == "pins":
        code = 2 if review else 1
    elif section is None and not review:
        code = SETTINGS_PAGES.index(page) + 3
    else:
        return False
    if not _set_window_property(owner, PIN_NAVIGATION, code):
        return False
    get_property = _bind(ctypes.windll.user32, "GetPropW", wintypes.HANDLE,
                         wintypes.HWND, wintypes.LPCWSTR)
    hwnd = get_property(owner, SETTINGS_NAVIGATION_WINDOW)
    return bool(hwnd and get_property(hwnd, SETTINGS_NAVIGATION_WINDOW) == owner)


def take_settings_navigation(owner):
    """Consume a navigation request queued on the recovery HWND."""
    if sys.platform != "win32" or not owner:
        return None
    request = _take_navigation_code(owner)
    if request in (1, 2):
        return {"page": "dock", "section": "pins", "review": request == 2}
    if request is not None and 3 <= request < len(SETTINGS_PAGES) + 3:
        return {"page": SETTINGS_PAGES[request - 3], "section": None, "review": False}
    return None


def request_pin_navigation(owner, review):
    """Keep the latest pin request on the recovery HWND, even during Qt startup."""
    _set_window_property(owner, PIN_NAVIGATION, 2 if review else 1)


def take_pin_navigation(owner):
    """Consume a request and return whether it opens review, or None if absent."""
    request = _take_navigation_code(owner)
    if request in (1, 2):
        return request == 2
    return None


def focus_settings_window(pid):
    """Restore and activate the top-level window of the launched Settings process."""
    user = ctypes.WinDLL("user32")
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    enumerate_windows = _bind(user, "EnumWindows", wintypes.BOOL, callback_type, wintypes.LPARAM)
    process_id = _bind(user, "GetWindowThreadProcessId", wintypes.DWORD, wintypes.HWND,
                       ctypes.POINTER(wintypes.DWORD))
    visible = _bind(user, "IsWindowVisible", wintypes.BOOL, wintypes.HWND)
    minimized = _bind(user, "IsIconic", wintypes.BOOL, wintypes.HWND)
    show = _bind(user, "ShowWindowAsync", wintypes.BOOL, wintypes.HWND, ctypes.c_int)
    foreground = _bind(user, "SetForegroundWindow", wintypes.BOOL, wintypes.HWND)

    @callback_type
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        process_id(hwnd, ctypes.byref(owner))
        if owner.value != pid or not visible(hwnd):
            return True
        if minimized(hwnd):
            show(hwnd, 9)  # SW_RESTORE
        foreground(hwnd)
        return False

    enumerate_windows(visit, 0)


def overlay_window_exists(hwnd):
    is_window = _bind(ctypes.windll.user32, "IsWindow", wintypes.BOOL, wintypes.HWND)
    return bool(is_window(hwnd))


@cache
def _mica_caption_subclass():
    controls = ctypes.WinDLL("comctl32")
    user = ctypes.WinDLL("user32")
    result = wintypes.LPARAM
    message_args = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    callback_type = ctypes.WINFUNCTYPE(result, *message_args, ctypes.c_size_t, ctypes.c_size_t)
    install = _bind(controls, "SetWindowSubclass", wintypes.BOOL,
                    wintypes.HWND, callback_type, ctypes.c_size_t, ctypes.c_size_t)
    remove = _bind(controls, "RemoveWindowSubclass", wintypes.BOOL,
                   wintypes.HWND, callback_type, ctypes.c_size_t)
    next_proc = _bind(controls, "DefSubclassProc", result, *message_args)
    default_proc = _bind(user, "DefWindowProcW", result, *message_args)

    @callback_type
    def caption_proc(hwnd, message, wparam, lparam, subclass_id, _):
        if message == WM_NCACTIVATE:
            # Qt consumes this message on frameless windows. Update DWM's
            # activation state without repainting the caption over QML.
            return default_proc(hwnd, message, wparam, -1)
        if message == WM_NCDESTROY:
            remove(hwnd, caption_proc, subclass_id)
        return next_proc(hwnd, message, wparam, lparam)

    return install, remove, caption_proc


def _enable_mica_caption(hwnd, get_style, set_style, refresh_frame):
    install, remove, caption_proc = _mica_caption_subclass()
    subclass_id = 1
    if not install(hwnd, caption_proc, subclass_id, 0):
        return False
    style = get_style(hwnd, GWL_STYLE)
    if style & WS_CAPTION == WS_CAPTION:
        return True
    # DWM needs the caption style for activation. Qt still owns the client
    # bounds and hit testing through its FramelessWindowHint.
    if set_style(hwnd, GWL_STYLE, style | WS_CAPTION):
        if refresh_frame(hwnd, None, 0, 0, 0, 0, SWP_REFRESH_FRAME):
            return True
        set_style(hwnd, GWL_STYLE, style)
    remove(hwnd, caption_proc, subclass_id)
    return False


def apply_mica(hwnd, backdrop, dark, *, refresh_tone=False):
    if sys.platform != "win32" or backdrop != "mica":
        return False

    class Margins(ctypes.Structure):
        _fields_ = [(edge, ctypes.c_int) for edge in ("left", "right", "top", "bottom")]

    dwm = ctypes.WinDLL("dwmapi")
    set_attribute = _bind(dwm, "DwmSetWindowAttribute", ctypes.c_long, wintypes.HWND,
                          wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    extend_frame = _bind(dwm, "DwmExtendFrameIntoClientArea", ctypes.c_long, wintypes.HWND,
                         ctypes.POINTER(Margins))

    def set_value(attribute, value):
        data = ctypes.c_int(value)
        return set_attribute(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data))

    if refresh_tone and set_value(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_NONE) >= 0:
        # Recreate the backdrop in the new tone in this dispatch. Changing
        # the tone on the existing backdrop starts a DWM color transition.
        updated = set_value(DWMWA_USE_IMMERSIVE_DARK_MODE, int(dark))
        restored = set_value(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW)
        if updated >= 0 and restored >= 0:
            return True

    set_value(DWMWA_USE_IMMERSIVE_DARK_MODE, int(dark))
    set_value(DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND)
    # Qt adds WS_EX_LAYERED for alpha on a frameless HWND. Leave the
    # backdrop and corner composition to DWM instead.
    user = ctypes.WinDLL("user32")
    get_style = _bind(user, "GetWindowLongW", ctypes.c_long, wintypes.HWND, ctypes.c_int)
    set_style = _bind(user, "SetWindowLongW", ctypes.c_long, wintypes.HWND, ctypes.c_int, ctypes.c_long)
    refresh_frame = _bind(user, "SetWindowPos", wintypes.BOOL, wintypes.HWND, wintypes.HWND,
                          ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
    style = get_style(hwnd, GWL_EXSTYLE)
    if style & WS_EX_LAYERED:
        if not set_style(hwnd, GWL_EXSTYLE, style & ~WS_EX_LAYERED):
            return False
        if not refresh_frame(hwnd, None, 0, 0, 0, 0, SWP_REFRESH_FRAME):
            return False

    if extend_frame(hwnd, ctypes.byref(Margins(-1, -1, -1, -1))) < 0:
        return False
    if set_value(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW) < 0:
        return False
    return _enable_mica_caption(hwnd, get_style, set_style, refresh_frame)
