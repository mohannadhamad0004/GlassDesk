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
