"""Shared palette values and desktop geometry helpers."""

import ctypes as C
import winreg

import theme
import v08_native as native


PALETTES = {
    False: {"tile": "#34415b", "rim": "#8a9cb9", "highlight": "#e0ecff", "line": "#657894", "field": "#222e42"},
    True: {"tile": "#c7d7eb", "rim": "#5e7697", "highlight": "#ffffff", "line": "#8da1bd", "field": "#e1eaf6"},
}
for light, palette in PALETTES.items():
    selected = "light" if light else "dark"
    palette["solid"] = theme.glass_tint(selected)
    for key, token in (("text", "text_primary"), ("accent", "accent")):
        palette[key] = "#" + bytes(theme.color(token, selected)[:3]).hex()
    # Legacy painters take opaque hex colours, so blend the muted ink alone
    # to preserve its lower emphasis. Native primary text applies its own alpha.
    background = bytes.fromhex(palette["solid"][1:])
    *foreground, alpha = theme.color("text_secondary", selected)
    palette["muted"] = "#" + bytes(round(fg * alpha + bg * (1 - alpha)) for fg, bg in zip(foreground, background)).hex()

TINTS = {"Midnight": (theme.glass_tint("dark"), theme.glass_tint("light")), "Ocean": ("#153746", "#c5efec"),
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


DOCK_EDGE_MARGIN = 12


def edge_position(area, scale, w, h, edge, align="center", inset=DOCK_EDGE_MARGIN):
    l, t, r, b = area
    width, height, margin = round(w * scale), round(h * scale), round(inset * scale)
    x = {"start": l + margin, "center": (l + r - width) // 2, "end": r - width - margin}[align]
    y = {"start": t + margin, "center": (t + b - height) // 2, "end": b - height - margin}[align]
    if edge in ("top", "bottom"):
        return x, t + margin if edge == "top" else b - height - margin
    return l + margin if edge == "left" else r - width - margin, y
