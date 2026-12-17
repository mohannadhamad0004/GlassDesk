"""Ready-to-use looks and the three Quick setup slider mappings."""

from functools import cache
from hashlib import sha256
import sys

import v08_settings

from . import windows


def preset(key, title, material, opacity, intensity, radius, appearance, animation_speed, theme):
    return {
        "key": key,
        "title": title,
        "values": {
            "material": material, "opacity": opacity, "intensity": intensity,
            "radius": radius, "appearance": appearance, "animation_speed": animation_speed,
            "theme": theme, "tint": "", "role_tint": False, "match_wallpaper": key == "wallpaper",
            "match_wallpaper_overrides": {"tint": False, "accent": False, "mode": False},
        },
    }


PRESETS = (
    preset("clear", "Clear glass", "Acrylic", 55, 48, 20, "System", 100, "Midnight"),
    preset("frosted", "Frosted", "Acrylic", 65, 90, 26, "Light", 85, "Ocean"),
    preset("minimal", "Minimal", "Solid", 62, 76, 8, "Dark", 0, "Midnight"),
    preset("vibrant", "Vibrant", "Blur", 64, 85, 32, "Dark", 125, "Violet"),
    preset("wallpaper", "Match wallpaper", "Acrylic", 62, 76, 20, "System", 100, "Midnight"),
)

PRESET_MESSAGE = "GlassDesk.QuickPreset"
PRESET_FIELDS = frozenset(PRESETS[0]["values"])


@cache
def profile_property(path):
    # Identify the same profile from standalone Settings without contacting
    # overlays using other profiles on this desktop.
    digest = sha256(str(path.resolve()).casefold().encode("utf-8")).hexdigest()
    return f"GlassDesk.QuickPreset.{digest}"


def register_receiver(hwnd, path):
    return windows._set_window_property(hwnd, profile_property(path), 1)


def preset_receivers(path, preferred=0):
    if sys.platform != "win32":
        return []
    user = windows.ctypes.windll.user32
    types = windows.wintypes
    callback = windows.ctypes.WINFUNCTYPE(types.BOOL, types.HWND, types.LPARAM)
    enumerate_windows = windows._bind(user, "EnumWindows", types.BOOL, callback, types.LPARAM)
    get_property = windows._bind(user, "GetPropW", types.HANDLE, types.HWND, types.LPCWSTR)
    prop = profile_property(path)
    if preferred and get_property(preferred, prop):
        return [preferred]
    receivers = []

    @callback
    def visit(hwnd, _):
        if get_property(hwnd, prop):
            receivers.append(hwnd)
        return True

    enumerate_windows(visit, 0)
    return receivers


def post_preset(hwnd, code, request):
    user = windows.ctypes.windll.user32
    types = windows.wintypes
    register = windows._bind(user, "RegisterWindowMessageW", types.UINT, types.LPCWSTR)
    post = windows._bind(user, "PostMessageW", types.BOOL, types.HWND, types.UINT,
                         types.WPARAM, types.LPARAM)
    message = register(PRESET_MESSAGE)
    return bool(message and post(hwnd, message, code, request))


TINT_LIMITS = v08_settings.TINT
SLIDERS = (
    {"key": "transparency", "title": "Transparency", "setting": "opacity", "unit": "%",
     "minimum": 100 - round(100 * TINT_LIMITS["max"]),
     "maximum": 100 - round(100 * TINT_LIMITS["min"])},
    {"key": "roundness", "title": "Roundness", "setting": "radius", "unit": " px",
     "minimum": 4, "maximum": 40},
    {"key": "size", "title": "Dock size", "setting": "dock_thickness", "unit": " px",
     "minimum": 44, "maximum": 86},
)
