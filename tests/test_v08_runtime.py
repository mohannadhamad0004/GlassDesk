import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config
import v08_settings
import window_tracker


class V08ParityTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "v0.8 desktop is Windows-only")
    def test_overlay_geometry_uses_scaled_secondary_work_area(self):
        from v08 import edge_position

        area = (-2560, -220, 0, 1180)
        self.assertEqual(edge_position(area, 1.5, 406, 210, "top"), (-1585, -202))
        self.assertEqual(edge_position(area, 1.5, 406, 210, "left", "end"), (-2542, 847))

    @unittest.skipUnless(sys.platform == "win32", "v0.8 desktop is Windows-only")
    def test_island_geometry_and_media_progress(self):
        from unittest.mock import patch
        from v08_island import COMPACT, EXPANDED, Island, timestamp
        from v08_media import Playback

        island = Island.__new__(Island)
        for percentage, expected in ((0, COMPACT), (1, EXPANDED), (.5, (311, 121))):
            island.progress = percentage
            self.assertEqual(island.dimensions(), expected)
        with patch("v08_media.monotonic", return_value=130):
            self.assertEqual(Playback(position=12, duration=120, playing=True, updated=100).elapsed(), 42)
            self.assertEqual(Playback(position=105, duration=120, playing=True, updated=100).elapsed(), 120)
            self.assertEqual(Playback(position=12, duration=120, updated=100).elapsed(), 12)
        self.assertEqual(timestamp(130), "2:10")

    @unittest.skipUnless(sys.platform == "win32", "v0.8 desktop is Windows-only")
    def test_dock_drag_moves_pin_without_swapping_other_pins(self):
        from v08_dock import move_pin

        pins = [{"name": name, "path": rf"C:\Apps\{name}.exe"} for name in "ABCD"]
        self.assertTrue(move_pin(pins, r"c:\apps\a.exe", r"C:\Apps\C.exe"))
        self.assertEqual([pin["name"] for pin in pins], ["B", "C", "A", "D"])
        self.assertFalse(move_pin(pins, r"C:\Apps\A.exe", r"C:\Apps\A.exe"))
        self.assertTrue(move_pin(pins, r"C:\Apps\D.exe", r"C:\Apps\C.exe"))
        self.assertEqual([pin["name"] for pin in pins], ["B", "D", "C", "A"])

    @unittest.skipUnless(sys.platform == "win32", "v0.8 desktop is Windows-only")
    def test_dock_controls_stay_inside_compact_hit_rectangles(self):
        from v08_dock import geometry

        items = [("App", ("custom", "app.exe"), "A"), ("Search", ("search", None), "S"),
                 ("Clock", ("setup", None), "C")]
        for vertical in (False, True):
            (width, height), boxes, divider = geometry(items, vertical)
            for x, y, w, h in boxes:
                self.assertLessEqual(x + w, width)
                self.assertLessEqual(y + h, height)
            axis = int(vertical)
            self.assertGreater(divider, boxes[0][axis] + boxes[0][axis + 2])
            self.assertLess(divider, boxes[1][axis])

    @unittest.skipUnless(sys.platform == "win32", "v0.8 desktop is Windows-only")
    def test_dock_pages_keep_builtins_and_all_pins_reachable(self):
        from v08 import BUILTINS, Desktop

        desktop = Desktop.__new__(Desktop)
        pins = [{"name": f"Pin {i}", "path": rf"C:\Apps\Pin{i}.exe"} for i in range(24)]
        desktop.cfg = {"builtins": True, "dock_position": "top", "shortcuts": pins[:7]}
        desktop.area, desktop.scale, desktop.dock_page = (0, 0, 1920, 1080), 1, 0
        self.assertEqual([name for name, _, _ in desktop.dock_items()],
                         [name for name, _, _ in BUILTINS] + [pin["name"] for pin in pins[:7]] + ["Settings"])

        desktop.cfg.update(shortcuts=pins, dock_position="left")
        desktop.area, desktop.scale = (0, 0, 800, 760), 2
        expected = [name for name, _, _ in desktop.entries()]
        seen = []
        while len(seen) < len(expected):
            items = desktop.dock_items()
            self.assertEqual(items[-1][0], "Settings")
            self.assertLessEqual(len(items) * 50 + 16 + 24, 760 / 2)
            seen.extend(name for name, _, _ in items[:-2])
            self.assertGreater(len(items), 2)
            desktop.dock_page = items[-2][1][1]
        self.assertEqual(seen, expected)
        self.assertEqual(desktop.dock_items()[0][0], expected[0])

    def test_import_preserves_legacy_settings_and_seven_pins(self):
        with TemporaryDirectory() as folder:
            legacy_path = Path(folder) / "settings.json"
            current_path = Path(folder) / "settings-v08.json"
            pins = [{"name": f"Pin {index}", "path": rf"C:\Apps\Pin{index}.exe"}
                    for index in range(7)]
            legacy = dict(config.DEFAULT, shortcuts=pins, theme="Ocean", dock_position="bottom",
                          clock_format="12", win_tap=True)
            legacy_path.write_text(json.dumps(legacy), encoding="utf-8")

            values = v08_settings.load(current_path, legacy_path)

            self.assertEqual(values["version"], 8)
            for key, value in legacy.items():
                if key != "version":
                    self.assertEqual(values[key], value, key)
            self.assertEqual(values["shortcuts"], pins)
            v08_settings.save(values, current_path)
            self.assertEqual(v08_settings.load(current_path), values)

    def test_packaged_app_windows_match_application_user_model_id(self):
        app_id = "Vendor.App_123!Main"
        windows = [
            window_tracker.Window(101, 20, r"C:\Windows\System32\ApplicationFrameHost.exe",
                                  "Store app", app_id),
            window_tracker.Window(102, 21, r"C:\Windows\System32\ApplicationFrameHost.exe",
                                  "Other app", "Vendor.Other_123!Main"),
        ]

        self.assertEqual(
            [window.hwnd for window in window_tracker.matches_app_id("vendor.app_123!main", windows)],
            [101],
        )
