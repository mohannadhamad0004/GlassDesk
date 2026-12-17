"""Read, update, and notify listeners of changes to the shared v0.9 profile."""

import json
from pathlib import Path

import v08_settings
import v09_settings

from .windows import broadcast_settings_changed


class SettingsStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else v09_settings.path()
        self.legacy_profile = self.path.resolve() == v08_settings.path().resolve()
        self.values = self.read()

    def read(self):
        if self.legacy_profile:
            return v09_settings.normalize(v08_settings.load(self.path))
        return v09_settings.load(self.path)

    def transfer(self, path, exporting):
        if exporting:
            v08_settings.save_normalized(self.read(), path)
            return
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or data.get("version") not in (8, 9):
            raise ValueError("Choose a GlassDesk settings JSON file.")
        self.update(lambda _: data)

    def change(self, key, value):
        def apply(current):
            if key not in current or key == "version":
                raise ValueError(f"Unknown settings key: {key}")
            if key == "weather_city" and (not isinstance(value, str) or value.strip() != current[key]):
                current["weather_city_id"] = ""
            current[key] = value
            if key == "opacity":
                current["role_tint"] = False
            return current

        self.update(apply)

    def search_hotkey_collision(self):
        status = v08_settings.read(self.path.with_suffix(".runtime.json"))
        return (isinstance(status, dict)
                and status.get("search_hotkey") == self.values["search_hotkey"]
                and status.get("search_hotkey_collision") is True)

    def update(self, edit):
        self.values = self.persist(edit)

    def persist(self, edit):
        """Save against the current profile without touching the UI snapshot."""
        # Merge with a fresh read so changes from the overlay since launch survive.
        current = self.read()
        updated = v09_settings.normalize(edit(v09_settings.normalize(current)))
        written = updated != current
        if written:
            if self.legacy_profile:
                v08_settings.save({**updated, "version": 8}, self.path)
            else:
                v09_settings.save(updated, self.path)
            broadcast_settings_changed()
        return updated
