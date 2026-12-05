"""SET-C1 regressions for optimistic Quick setup persistence."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import v09_settings


class SettingsContrastTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
    def test_failed_latest_preset_restores_the_last_saved_preset(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
        if sys.platform == "win32":
            env["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
        result = subprocess.run([sys.executable, __file__, "--offscreen"], env=env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def exercise_preset_recovery():
    from PySide6.QtGui import QGuiApplication
    from settings_qt.controller import SettingsController
    from settings_qt.store import SettingsStore

    app = QGuiApplication([])
    check = unittest.TestCase()
    with TemporaryDirectory() as folder:
        path = Path(folder) / "settings.json"
        v09_settings.save({"appearance": "Dark"}, path)
        store = SettingsStore(path)
        controller = SettingsController(store, safe=True)
        release = Event()
        real_save = v09_settings.save

        def save(values, location):
            if values["appearance"] == "Dark":
                raise OSError("profile busy")
            real_save(values, location)

        persist = store.persist

        def delayed_persist(edit):
            if not release.wait(3):
                raise OSError("preset save timed out")
            return persist(edit)

        observed = []
        controller.changed.connect(lambda: observed.append(controller.values["appearance"]))
        with (patch.object(store, "persist", delayed_persist),
              patch.object(v09_settings, "save", save),
              patch("settings_qt.store.broadcast_settings_changed") as notify):
            try:
                controller.applyQuickPreset("frosted")
                check.assertFalse(controller.dark)
                controller.applyQuickPreset("minimal")
                check.assertTrue(controller.dark)
                controller.reload()
                check.assertEqual(observed, ["Light", "Dark"])
                check.assertEqual(v09_settings.load(path)["material"], "Acrylic")
                notify.assert_not_called()
                real_save({**store.values, "search_web": True}, path)
            finally:
                release.set()
                controller._finish_presets(wait=True)

            notify.assert_called_once_with()
            check.assertEqual(observed, ["Light", "Dark", "Light"])
            check.assertEqual(controller.saveError, "profile busy")
            check.assertEqual(controller.values, v09_settings.load(path))
            check.assertTrue(controller.values["search_web"])
    app.shutdown()


if __name__ == "__main__":
    if sys.argv[1:] == ["--offscreen"]:
        exercise_preset_recovery()
    else:
        unittest.main()
