"""Safety, persistence and performance checks for the desktop changes."""
from pathlib import Path
from queue import SimpleQueue
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows desktop")
class DesktopPolishTests(unittest.TestCase):
    def test_location_match_persists_and_manual_edit_releases_location(self):
        from settings_qt import location
        from settings_qt.store import SettingsStore
        with patch.object(location.subprocess, "run", return_value=SimpleNamespace(stdout=b"48.8566 2.3522")):
            code, label = location.locate()
        self.assertEqual(label, "Paris, FR")
        self.assertEqual(location.city_center(code)[0], "Paris")
        with TemporaryDirectory() as folder, patch("settings_qt.store.broadcast_settings_changed"):
            path = Path(folder) / "profile.json"
            store = SettingsStore(path)
            store.update(lambda data: {**data, "weather_city": label, "weather_city_id": code})
            store = SettingsStore(path)
            self.assertEqual(store.values["weather_city_id"], code)
            self.assertNotIn("48.8566", path.read_text(encoding="utf-8"))
            store.change("weather_city", "Cairo")
            self.assertEqual(SettingsStore(path).values["weather_city_id"], "")

    def test_style_preferences_round_trip_and_ignore_malformed_values(self):
        import v09_settings
        invalid = v09_settings.normalize({"dock_look": [], "island_look": "bad", "running_mark": True,
                                         "level_timeout_ms": -300, "show_level_percent": "yes"})
        self.assertEqual((invalid["dock_look"], invalid["island_look"], invalid["running_mark"]),
                         ("Classic", "Classic", "Auto"))
        self.assertTrue(invalid["show_level_percent"])
        self.assertEqual(invalid["level_timeout_ms"], 700)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            settings = dict(dock_look="Studio", island_look="Focus", running_mark="Line",
                            level_timeout_ms=2450, show_level_percent=False, island_style="notch")
            v09_settings.save(settings, path)
            restored = v09_settings.load(path)
            self.assertEqual(settings, {key: restored[key] for key in settings})

    def test_system_bar_geometry_excludes_task_switcher_and_ordinary_popups(self):
        from native_flyout import level_bar
        screen = (0, 0, 1920, 1080)
        self.assertTrue(level_bar((810, 943, 1110, 1013), screen, 120))
        self.assertFalse(level_bar(screen, screen, 96))
        self.assertFalse(level_bar((30, 943, 330, 1013), screen, 120))
        self.assertFalse(level_bar((810, 460, 1110, 530), screen, 120))

    def test_title_only_change_keeps_menu_current_with_no_dock_redraw(self):
        from desktop_windows import WindowsMixin
        from window_tracker import Window
        model = WindowsMixin()
        model.running = True
        model.window_results = SimpleQueue()
        model.resolved, model.window_list = {}, []
        model.dock = Mock(visible=True, prepared=False)
        model.dock_controller, model.cfg = Mock(), {}
        model.calls = Mock(update=Mock(return_value=False))
        for name in ("First tab", "Second tab", "Third tab"):
            model.window_results.put(({}, [Window(124, 3, "app.exe", name)], {}, None, None))
            model.poll_windows()
            self.assertEqual(model.app_windows("app.exe")[0].title, name)
        model.dock.redraw.assert_called_once()
        model.window_results.put(({}, [], {}, None, None))
        model.poll_windows()
        self.assertEqual(model.dock.redraw.call_count, 2)
