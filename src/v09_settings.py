"""Version 9 settings and read-only migration of prior profiles."""

from pathlib import Path

import config
import v08_settings as previous
from v09_taskbar import DEFAULT as TASKBAR_DEFAULT, MODES


SEARCH_HOTKEYS = {"Ctrl+Alt+F": (3, 0x46), "Ctrl+Alt+K": (3, 0x4B),
                  "Ctrl+Shift+Space": (6, 0x20), "Disabled": None}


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
    for key in ("search_web", "search_recent"):
        if isinstance(raw.get(key), bool):
            values[key] = raw[key]
    values["match_wallpaper"] = raw.get("match_wallpaper") is True
    overrides = raw.get("match_wallpaper_overrides")
    overrides = overrides if isinstance(overrides, dict) else {}
    values["match_wallpaper_overrides"] = {
        key: overrides.get(key) is True for key in ("tint", "accent", "mode")
    }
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
    previous.save_normalized(normalize(values), location)
