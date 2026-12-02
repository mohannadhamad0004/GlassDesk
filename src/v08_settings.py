"""Version 8 preferences and one-way import from the version 7 settings file."""

import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import config


EDGES = ("top", "bottom", "left", "right")
WIDGETS = ("Clock", "Date", "Calendar", "Battery", "Performance", "Network", "Music")
HOTKEYS = {"Ctrl+Alt+G": (3, 0x47), "Ctrl+Alt+Space": (3, 0x20), "Ctrl+Shift+F12": (6, 0x7B)}
DEFAULTS = {
    "appearance": "System",
    "material": "Acrylic",
    "intensity": 76,
    "dock_thickness": 54,
    "dock_icon": 30,
    "dock_spacing": 12,
    "dock_transparency": 46,
    "radius": 20,
    "tint": "",
    "dock_autohide": False,
    "island_edge": "top",
    "island_align": "center",
    "media_enabled": True,
    "clock_face": "digital",
    "animation_speed": 100,
    "startup_animation": True,
    "monitor": "Cursor",
    "suppress_fullscreen": True,
    "overlay_hotkey": "Ctrl+Alt+G",
    "widgets_locked": True,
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
            "clock_face": ("digital", "analog"),
            "dock_position": EDGES,
            "island_edge": EDGES,
            "island_align": ("start", "center", "end"),
            "overlay_hotkey": tuple(HOTKEYS),
        }.items():
            if raw.get(key) in options:
                result[key] = raw[key]
        for key in ("dock_autohide", "media_enabled", "widgets_locked", "startup_animation", "suppress_fullscreen"):
            if isinstance(raw.get(key), bool):
                result[key] = raw[key]
        for key, low, high in (("radius", 4, 40), ("intensity", 40, 95), ("animation_speed", 0, 200),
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
    layouts = raw.get("widget_layout")
    if isinstance(layouts, dict):
        for name, entry in layouts.items():
            if name not in WIDGETS or not isinstance(entry, dict):
                continue
            clean = {}
            for key, lo, hi in (("x", 0, 10000), ("y", 0, 10000), ("w", 156, 480), ("h", 100, 420)):
                if type(entry.get(key)) is int:
                    clean[key] = min(hi, max(lo, entry[key]))
            if isinstance(entry.get("show"), bool):
                clean["show"] = entry["show"]
            result["widget_layout"][name] = clean
    return result


def load(location=None, legacy_path=None):
    location = Path(location) if location is not None else path()
    if location.exists():
        return normalize(read(location))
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
