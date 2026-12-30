"""Version 9 settings and read-only migration of prior profiles."""

from pathlib import Path

import config
import v08_settings as previous
from v09_taskbar import DEFAULT as TASKBAR_DEFAULT, MODES


SEARCH_HOTKEYS = {"Ctrl+Alt+F": (3, 0x46), "Ctrl+Alt+K": (3, 0x4B),
                  "Ctrl+Shift+Space": (6, 0x20), "Disabled": None}


GLASS_VERSION = 35

# What the dock shows: its pins with everything that is open, a set number of
# both with the rest behind an arrow, or only the pins.
DOCK_APPS = ("Pinned and open", "Fixed number", "Pinned only")

ELEMENTS = {
    "dock_browser": "Browser", "dock_files": "Files", "dock_terminal": "Terminal",
    "dock_clock": "Clock", "dock_search": "Search", "dock_badges": "Notification badges",
    "dock_show_stacks": "Stacks", "island_toggles": "Quick controls", "island_wifi": "Wi-Fi panel",
    "island_bluetooth": "Bluetooth panel", "island_weather": "Weather panel",
    "island_shelf": "File shelf", "island_levels": "System levels",
}


def path():
    return previous.path().with_name("settings-v09.json")


def normalize(raw, legacy=False):
    raw = raw if isinstance(raw, dict) else {}
    base = {**raw, "version": 8} if raw.get("version") == 9 else raw
    values = previous.normalize(base, legacy=legacy)
    values.update(version=9, taskbar_mode=TASKBAR_DEFAULT, search_hotkey="Ctrl+Alt+F",
                  search_web=False, search_recent=True, island_style="pill", dock_stacks=[])
    for key, choices in (("taskbar_mode", MODES), ("search_hotkey", SEARCH_HOTKEYS),
                         ("island_style", ("pill", "notch"))):
        raw_value = raw.get(key)
        if isinstance(raw_value, str) and raw_value in choices:
            values[key] = raw_value
    for key in ELEMENTS:
        values[key] = raw.get(key) is not False
    align = raw.get("dock_align")
    values["dock_align"] = align if align in ("start", "center", "end") else "center"
    scale = raw.get("island_size")
    values["island_size"] = max(65, min(150, scale)) if type(scale) is int else 100
    trigger = raw.get("island_trigger")
    triggers = ("Edge and alerts", "Alerts only", "Always visible")
    values["island_trigger"] = trigger if trigger in triggers else triggers[0]
    delay = raw.get("island_hide_ms")
    values["island_hide_ms"] = max(150, min(3000, delay)) if type(delay) is int else 700
    city = raw.get("weather_city")
    values["weather_city"] = city.strip()[:80] if isinstance(city, str) else ""
    city_id = raw.get("weather_city_id")
    values["weather_city_id"] = (city_id if values["weather_city"] and isinstance(city_id, str)
                                    and city_id.isdecimal() and len(city_id) <= 12 else "")
    for key in ("search_web", "search_recent"):
        if isinstance(raw.get(key), bool):
            values[key] = raw[key]
    values["recovery_button"] = raw.get("recovery_button") is True
    values["dismiss_on_click"] = raw.get("dismiss_on_click") is not False
    # 3.5.0 turned the screen edge on for everyone. Only a choice made since then counts.
    values["edge_summon"] = raw.get("edge_summon") is True and "dismiss_on_click" in raw
    apps = raw.get("dock_apps")
    values["dock_apps"] = apps if apps in DOCK_APPS else DOCK_APPS[0]
    count = raw.get("dock_count")
    values["dock_count"] = max(3, min(30, count)) if type(count) is int else 12
    values["dock_previews"] = raw.get("dock_previews") is not False
    values["windows_behind_dock"] = raw.get("windows_behind_dock") is True
    values["dock_power"] = raw.get("dock_power") is True
    values["match_wallpaper"] = raw.get("match_wallpaper") is True
    overrides = raw.get("match_wallpaper_overrides")
    overrides = overrides if isinstance(overrides, dict) else {}
    values["match_wallpaper_overrides"] = {
        key: overrides.get(key) is True for key in ("tint", "accent", "mode")
    }
    # Clear glass replaces the two standard materials once. Any choice saved by
    # this version, and the more specific materials, stay as they are.
    if raw.get("version") == 9 and raw.get("glass_version") != GLASS_VERSION:
        for key in ("dock_glass", "island_glass"):
            if raw.get(key, "Original") in ("Original", "Liquid"):
                values[key] = "Clear"
        if values["widget_layout"]:
            # Introduce the new cards beside the ones already on the desktop.
            for name in ("Weather", "Timer") if values["weather_city"] else ("Timer",):
                values["widget_layout"].setdefault(name, {"show": True})
    values["glass_version"] = GLASS_VERSION
    layout = raw.get("stack_layout")
    values["stack_layout"] = layout if layout in ("arc", "v", "grid") else "arc"
    stacks = raw.get("dock_stacks")
    if isinstance(stacks, list):
        for stack in stacks:
            if not isinstance(stack, dict):
                continue
            stack_id, name, members, position = (stack.get(key) for key in ("id", "name", "members", "position"))
            if (isinstance(stack_id, str) and stack_id.strip() and isinstance(name, str) and name.strip()
                    and isinstance(members, list) and type(position) is int and position >= 0):
                paths = [member for member in members if isinstance(member, str) and member.strip()]
                values["dock_stacks"].append(dict(id=stack_id, name=name, members=paths, position=position))
    values["studio_history"] = raw.get("studio_history") is True
    values["studio_schedule"] = raw.get("studio_schedule") is True
    values["power_notices"] = raw.get("power_notices") is True
    values["stack_previews"] = raw.get("stack_previews") is True
    face = raw.get("studio_font")
    values["studio_font"] = face if isinstance(face,str) and len(face) <= 31 and face.isprintable() else ""
    icons = raw.get("studio_icons")
    values["studio_icons"] = {key:path for key,path in list(icons.items())[:256]
        if isinstance(key,str) and isinstance(path,str) and path.lower().endswith(".ico")
        and len(path) < 1024 and len(path)>3 and path[1:3] == ":\\" and "\0" not in path} if isinstance(icons,dict) else {}
    return values


def load(location):
    location = Path(location)
    if location.is_file():
        return previous.load_current(location, normalize)
    if location.resolve() == path().resolve():
        if previous.path().is_file():
            return normalize(previous.read(previous.path()))
        if config.config_path().is_file():
            return normalize(previous.read(config.config_path()), legacy=True)
    return normalize({})


def save(values, location):
    location = Path(location)
    if location.resolve() in (previous.path().resolve(), config.config_path().resolve()):
        raise ValueError("Choose a separate settings file for GlassDesk v0.9.")
    normalized = normalize(values)
    before = previous.read(location) if normalized.get("studio_history") else {}
    previous.save_normalized(normalized, location)
    if isinstance(before,dict) and before and before != normalized and before.get("studio_history"):
        from studio_model import snapshot
        try:
            snapshot(location, before)
        except OSError:
            import logging
            logging.getLogger(__name__).warning("Configuration history unavailable")
