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
                  search_web=False, search_recent=True)
    for key, choices in (("taskbar_mode", MODES), ("search_hotkey", SEARCH_HOTKEYS)):
        raw_value = raw.get(key)
        if isinstance(raw_value, str) and raw_value in choices:
            values[key] = raw_value
    for key in ("search_web", "search_recent"):
        if isinstance(raw.get(key), bool):
            values[key] = raw[key]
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
