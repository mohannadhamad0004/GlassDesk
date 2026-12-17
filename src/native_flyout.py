"""Dismiss a visible, matching Explorer level bar only during a GlassDesk popup."""
import ctypes as C
from ctypes import wintypes as W
import sys


def level_bar(rect, monitor, dpi):
    # Reject the task switcher, notification center, volume mixer and other islands.
    x, y, right, bottom = rect
    left, top, end, base = monitor
    scale = dpi / 96
    w, h = (right - x) / scale, (bottom - y) / scale
    return (180 <= w <= 420 and 36 <= h <= 105 and 3 <= w / h <= 8
            and abs(x + right - left - end) <= 16 * scale
            and 0 <= min(y - top, base - bottom) <= 180 * scale)


def dismiss_level_bar():
    """Fail open for unknown hosts. Never change shell styles or persistent settings."""
    if sys.platform != "win32":
        return False
    user = C.WinDLL("user32")
    def api(name, result, *args):
        fn = getattr(user, name)
        fn.argtypes, fn.restype = args, result
        return fn

    find = api("FindWindowExW", W.HWND, W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR)
    visible = api("IsWindowVisible", W.BOOL, W.HWND)
    owner = api("GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
    explorer = W.DWORD()
    shell = api("GetShellWindow", W.HWND)()
    if not shell or not owner(shell, C.byref(explorer)):
        return False
    for name in ("XamlExplorerHostIslandWindow", "XamlExplorerHostIslandWindow_WASDK"):
        hwnd = None
        for _ in range(16):
            hwnd = find(None, hwnd, name, "")
            if not hwnd:
                break
            pid = W.DWORD()
            if not visible(hwnd) or not owner(hwnd, C.byref(pid)) or pid.value != explorer.value:
                continue
            if not any(find(hwnd, None, bridge, None) for bridge in (
                "Windows.UI.Composition.DesktopWindowContentBridge",
                "Microsoft.UI.Content.DesktopChildSiteBridge"
            )):
                continue
            rect = W.RECT()
            if not api("GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))(hwnd, C.byref(rect)):
                continue
            class Info(C.Structure):
                _fields_ = [("size", W.DWORD), ("bounds", W.RECT), ("work", W.RECT), ("flags", W.DWORD)]
            info = Info(C.sizeof(Info))
            monitor = api("MonitorFromWindow", W.HANDLE, W.HWND, W.DWORD)(hwnd, 0)
            if not monitor or not api("GetMonitorInfoW", W.BOOL, W.HANDLE, C.POINTER(Info))(monitor, C.byref(info)):
                continue
            dpi = api("GetDpiForWindow", W.UINT, W.HWND)(hwnd)
            bounds = info.bounds
            if dpi and level_bar((rect.left, rect.top, rect.right, rect.bottom),
                                 (bounds.left, bounds.top, bounds.right, bounds.bottom), dpi):
                return bool(api("ShowWindowAsync", W.BOOL, W.HWND, C.c_int)(hwnd, 0))
    return False
