import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v08_settings as settings


class SettingsTests(unittest.TestCase):
    def test_surface_style_keeps_role_defaults_and_uses_saved_radius(self):
        defaults = settings.normalize(dict(dock_glass="Original", island_glass="Original", widget_glass="Original"))
        for role in ("dock", "island", "widget"):
            self.assertEqual(settings.surface_style(role, defaults)[0], settings.TOKENS["radius"][role])
            self.assertEqual(settings.surface_style(role, {**defaults, "radius": 30})[0], 30)

    def test_display_selection_accepts_windows_device_and_named_modes(self):
        for display in ("Cursor", "Primary", r"\\.\DISPLAY2"):
            self.assertEqual(settings.normalize({"monitor": display})["monitor"], display)
        self.assertEqual(settings.normalize({"monitor": "DISPLAY2"})["monitor"], "Cursor")
        self.assertFalse(settings.normalize({"suppress_fullscreen": False})["suppress_fullscreen"])

    def test_widget_appearance_and_animation_preferences_round_trip(self):
        raw = {"version": 8, "clock_face": "analog", "material": "Blur",
               "startup_animation": False, "animation_speed": 0, "media_enabled": False,
               "widget_layout": {"Clock": {"x": 43, "y": 82, "w": 250, "h": 140, "show": True},
                                 "Network": {"show": False}}}
        values = settings.normalize(raw)
        for key, value in raw.items():
            self.assertEqual(values[key], value)
        self.assertEqual(settings.normalize({**raw, "animation_speed": 300})["animation_speed"], 200)

    def test_read_only_import_and_ordered_roundtrip(self):
        with TemporaryDirectory() as folder:
            old, new = (Path(folder) / name for name in ("settings.json", "settings-v08.json"))
            pins = [{"name": "Classic", "path": r"C:\Classic.lnk"},
                    {"name": "Store", "path": r"shell:AppsFolder\Vendor.App!Main"},
                    {"name": "Site", "path": "https://example.com/"}]
            source = json.dumps({"version": 7, "shortcuts": pins, "opacity": 87, "dock_position": "bottom",
                                 "theme": "Ocean", "clock_format": "12", "win_tap": True})
            old.write_text(source, encoding="utf-8")
            values = settings.load(new, old)
            self.assertEqual(values["shortcuts"], pins)
            self.assertEqual((values["opacity"], values["theme"], values["clock_format"]), (87, "Ocean", "12"))
            self.assertEqual((values["dock_position"], values["island_edge"]), ("bottom", "bottom"))
            self.assertTrue(values["win_tap"])
            values.update(dock_position="left", dock=False, notch=False)
            settings.save(values, new)
            self.assertEqual(settings.load(new, old), values)
            self.assertEqual(old.read_text(encoding="utf-8"), source)

    def test_invalid_settings_are_safe(self):
        values = settings.normalize({"appearance": [], "theme": {}, "radius": 500, "tint": "#broken",
                                     "widget_layout": {"Clock": {"w": -1, "x": "bad", "show": True}}})
        self.assertEqual(values["appearance"], "System")
        self.assertEqual(values["radius"], 40)
        self.assertEqual(values["tint"], "")
        self.assertEqual(values["widget_layout"]["Clock"], {"w": 156, "show": True})
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(settings.load(path), settings.normalize({}))
