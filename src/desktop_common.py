"""Shared palette values and desktop geometry helpers."""

import ctypes as C
import winreg

import v08_native as native
import v08_settings as settings


PALETTES = {
    False: {"solid": "#111827", "tile": "#34415b", "text": "#f5f8ff", "muted": "#bdc9df",
            "rim": "#8a9cb9", "highlight": "#e0ecff", "accent": "#a3dbfa", "line": "#657894", "field": "#222e42"},
    True: {"solid": "#eaf0f8", "tile": "#c7d7eb", "text": "#172238", "muted": "#314763",
           "rim": "#5e7697", "highlight": "#ffffff", "accent": "#205c82", "line": "#8da1bd", "field": "#e1eaf6"},
}
TINTS = {"Midnight": (settings.TOKENS["glass"]["tint"],) * 2, "Ocean": ("#153746", "#c5efec"),
         "Violet": ("#382b4a", "#e5dcfa")}
BUILTINS = (("Browser", "browser", "\ue774"), ("Files", "files", "\ue8b7"), ("Terminal", "terminal", "\ue756"))


def personalize(name, default):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return bool(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return default


def high_contrast():
    class Contrast(C.Structure):
        _fields_ = [("size", native.U), ("flags", native.D), ("scheme", native.P)]
    value = Contrast(C.sizeof(Contrast))
    query = native.bind(native.user, "SystemParametersInfoW", native.BOOL, native.U, native.U, native.P, native.U)
    return bool(query(0x42, value.size, C.byref(value), 0) and value.flags & 1)


def edge_position(area, scale, w, h, edge, align="center", inset=12):
    l, t, r, b = area
    width, height, margin = round(w * scale), round(h * scale), round(inset * scale)
    x = {"start": l + margin, "center": (l + r - width) // 2, "end": r - width - margin}[align]
    y = {"start": t + margin, "center": (t + b - height) // 2, "end": b - height - margin}[align]
    if edge in ("top", "bottom"):
        return x, t + margin if edge == "top" else b - height - margin
    return l + margin if edge == "left" else r - width - margin, y
