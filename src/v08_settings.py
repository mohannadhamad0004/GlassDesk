"""Version 8 preferences and one-way import from the version 7 settings file."""

import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import config

with (Path(__file__).resolve().parents[1] / "contracts" / "tokens.json").open(encoding="utf-8") as source:
    TOKENS = json.load(source)

TINT = TOKENS["glass"]["tint_opacity"]
DEFAULT_OPACITY = round(100 * TINT["widget"])


CLEAR_RADIUS = {"dock": 26, "island": 28, "widget": 24}


def surface_style(role, profile):
    radius_key = {"recovery": "control", "search": "widget"}.get(role, role)
    tint_key = {"search": "widget", "recovery": "dock"}.get(role, role)
    opacity = profile["opacity"]
    if profile.get("role_tint") and opacity == DEFAULT_OPACITY:
        opacity = round(100 * TINT[tint_key])
    default_radius = TOKENS["radius"]["widget"]
    radius = profile.get("radius", default_radius)
    if radius == default_radius:
        radius = TOKENS["radius"][radius_key]
        if role in ("dock", "island"):
            look = profile.get(f"{role}_look", "Classic")
            if look == "Studio":
                radius = 18 if role == "dock" else 22
            elif look == "Focus":
                radius = 32
        if role in CLEAR_RADIUS and profile.get(f"{role}_glass") == "Clear":
            radius = max(radius, CLEAR_RADIUS[role])  # A softer corner gives the lens room to bend light.
    return radius, opacity

EDGES = ("top", "bottom", "left", "right")
GLASS_MODES = ("Clear", "Liquid", "Silk", "Wallpaper", "Lighting", "Original")
SURFACE_LOOKS = ("Classic", "Studio", "Focus")
RUNNING_MARKS = ("Auto", "Dot", "Line", "Off")
WIDGETS = ("Clock", "Date", "Calendar", "Battery", "Performance", "Network", "Music",
           "Weather", "Timer")
HOTKEYS = {"Ctrl+Alt+G": (3, 0x47), "Ctrl+Alt+Space": (3, 0x20), "Ctrl+Shift+F12": (6, 0x7B)}
DEFAULTS = {
    "appearance": "System",
    "material": "Acrylic",
    "intensity": 76,
    "dock_thickness": 54,
    "dock_icon": 30,
    "dock_spacing": 12,
    "dock_transparency": 46,
    "radius": TOKENS["radius"]["widget"],
    "tint": "",
    "dock_autohide": False,
    "dock_look": "Classic",
    "dock_glass": "Clear", "island_glass": "Clear", "widget_glass": "Clear",
    "lens_frost": 32, "lens_bend": 16, "lens_width": 13, "lens_light": 84,
    "graphics_policy": "Adaptive",
    "island_look": "Classic",
    "running_mark": "Auto",
    "show_level_percent": True,
    "level_timeout_ms": 1500,
    "volume_key_popup": True,
    "brightness_key_popup": True,
    "brightness_slider_popup": False,
    "island_edge": "top",
    "island_align": "center",
    "media_enabled": True,
    "clock_face": "digital",
    "animation_speed": 100,
    "startup_animation": True,
    "monitor": "Cursor",
    "suppress_fullscreen": True,
    "overlay_hotkey": "Ctrl+Alt+G",
    "widgets_locked": False,
    "widget_lock_migrated": True,
    "widget_snap": True,
    "widget_layout": {},
}


def path():
    return config.config_path().with_name("settings-v08.json")


def read(location):
    try:
        value = Path(location).read_text(encoding="utf-8-sig")
        return json.loads(value)
    except (OSError, ValueError):
        return {}


def old_tint_default(raw):
    return (isinstance(raw, dict) and "role_tint" not in raw
            and (raw.get("opacity"), raw.get("intensity")) == (100, 76))


def old_widget_lock_default(raw):
    return (isinstance(raw, dict) and raw.get("widgets_locked") is True
            and raw.get("widget_lock_migrated") is not True)


def load_current(location, normalizer):
    raw = read(location)
    values = normalizer(raw)
    migrated = {}
    if old_tint_default(raw):
        migrated.update(opacity=values["opacity"], role_tint=True)
    if old_widget_lock_default(raw):
        migrated.update(widgets_locked=False, widget_lock_migrated=True)
    if migrated:
        # Preserve unknown keys and leave the read-only legacy import untouched.
        try:
            save_normalized({**raw, **migrated}, location)
        except OSError:
            pass  # The in-memory migration also works with read-only profiles.
    return values


def normalize(raw, legacy=False):
    raw = raw if isinstance(raw, dict) else {}
    base = dict(raw)
    if not isinstance(base.get("theme"), str):
        base.pop("theme", None)
    if base.get("version") == 8:
        base["version"] = 7
    result = config.normalize(base)
    result.update(DEFAULTS, version=8, widget_layout={})
    if not legacy:
        if isinstance(raw.get("notch"), bool):
            result["notch"] = raw["notch"]
        for key, options in {
            "appearance": ("System", "Dark", "Light"),
            "material": ("Acrylic", "Blur", "Solid"),
            "dock_look": SURFACE_LOOKS,
            "dock_glass": GLASS_MODES,
            "island_glass": GLASS_MODES,
            "widget_glass": GLASS_MODES,
            "graphics_policy": ("Adaptive", "Quality", "Economy"),
            "island_look": SURFACE_LOOKS,
            "running_mark": RUNNING_MARKS,
            "clock_face": ("digital", "analog"),
            "dock_position": EDGES,
            "island_edge": EDGES,
            "island_align": ("start", "center", "end"),
            "overlay_hotkey": tuple(HOTKEYS),
        }.items():
            if raw.get(key) in options:
                result[key] = raw[key]
        for key in ("dock_autohide", "media_enabled", "widget_snap", "startup_animation", "suppress_fullscreen",
                    "volume_key_popup", "brightness_key_popup", "brightness_slider_popup", "show_level_percent"):
            if isinstance(raw.get(key), bool):
                result[key] = raw[key]
        # The existing Settings toggle can still round-trip its preference.
        # The widget gesture handler uses the per-widget lock exclusively.
        if raw.get("widget_lock_migrated") is True and isinstance(raw.get("widgets_locked"), bool):
            result["widgets_locked"] = raw["widgets_locked"]
        for key, low, high in (("lens_frost", 0, 90), ("lens_bend", 0, 34), ("lens_width", 3, 24), ("lens_light", 0, 160),
                               ("level_timeout_ms", 700, 4000), ("radius", 4, 40), ("intensity", 40, 95), ("animation_speed", 0, 200),
                               ("dock_thickness", 44, 86), ("dock_icon", 20, 48),
                               ("dock_spacing", 4, 26), ("dock_transparency", 0, 90), ("opacity", 10, 100)):
            if type(raw.get(key)) is int:
                result[key] = max(low, min(high, raw[key]))
        monitor = raw.get("monitor")
        if isinstance(monitor, str) and (monitor in ("Primary", "Cursor") or re.fullmatch(r"\\\\\.\\DISPLAY[1-9][0-9]*", monitor)):
            result["monitor"] = monitor
        tint = raw.get("tint")
        if isinstance(tint, str) and len(tint) == 7 and tint.startswith("#"):
            if all(char in "0123456789abcdefABCDEF" for char in tint[1:]):
                result["tint"] = tint
    else:
        result["island_edge"] = result["dock_position"]
        result["material"] = "Acrylic" if result["acrylic"] else "Solid"
    # A numeric slider value alone cannot distinguish an explicit 62% override
    # from the widget default (dock and island have their own default).
    opacity = raw.get("opacity")
    if type(opacity) is not int or old_tint_default(raw):
        result.update(opacity=DEFAULT_OPACITY, role_tint=True)
    else:
        if "version" not in raw and "role_tint" not in raw and not legacy:
            result["opacity"] = min(round(100 * TINT["max"]), max(round(100 * TINT["min"]), opacity))
        result["role_tint"] = raw.get("role_tint") is True and opacity == DEFAULT_OPACITY
    layouts = raw.get("widget_layout")
    if isinstance(layouts, dict):
        for name, entry in layouts.items():
            if name not in WIDGETS or not isinstance(entry, dict):
                continue
            clean = {}
            for key, lo, hi in (("x", 0, 10000), ("y", 0, 10000), ("w", 156, 480), ("h", 100, 420)):
                if type(entry.get(key)) is int:
                    clean[key] = min(hi, max(lo, entry[key]))
            for key in ("show", "locked"):
                if isinstance(entry.get(key), bool):
                    clean[key] = entry[key]
            if all(type(entry.get(key)) is int for key in ("screen_x", "screen_y")):
                clean.update(screen_x=entry["screen_x"], screen_y=entry["screen_y"])
                if isinstance(entry.get("display"), str):
                    clean["display"] = entry["display"]
            result["widget_layout"][name] = clean
    return result


def load(location=None, legacy_path=None):
    location = Path(location) if location is not None else path()
    if location.exists():
        return load_current(location, normalize)
    if legacy_path is not None:
        return normalize(read(legacy_path), legacy=True)
    if location == path() and config.config_path().is_file():
        return normalize(read(config.config_path()), legacy=True)
    return normalize({})


def save(values, location):
    location = Path(location)
    if location.resolve() == config.config_path().resolve():
        raise ValueError("Choose a separate settings file for GlassDesk v0.8.")
    save_normalized(normalize(values), location)


def save_normalized(values, location):
    location.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", dir=location.parent, encoding="utf-8", delete=False) as output:
            temporary = Path(output.name)
            json.dump(values, output, indent=2, ensure_ascii=False)
            output.write("\n")
        os.replace(temporary, location)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
