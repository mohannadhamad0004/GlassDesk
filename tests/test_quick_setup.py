"""Verify Quick setup in a separate off-screen Qt process and export optional evidence."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import v09_settings


EXPECTED_PRESETS = {
    "clear": ("Acrylic", 55, 48, 20, "System", 100, "Midnight", False),
    "frosted": ("Acrylic", 65, 90, 26, "Light", 85, "Ocean", False),
    "minimal": ("Solid", 62, 76, 8, "Dark", 0, "Midnight", False),
    "vibrant": ("Blur", 64, 85, 32, "Dark", 125, "Violet", False),
    "wallpaper": ("Acrylic", 62, 76, 20, "System", 100, "Midnight", True),
}
PRESET_KEYS = ("material", "opacity", "intensity", "radius", "appearance", "animation_speed",
               "theme", "match_wallpaper")
ADVANCED_PAGES = ("appearancePage", "dockPage", "widgetPage", "clockPage", "startupPage", "searchPage")


class QuickSetupTests(unittest.TestCase):
    def test_wallpaper_preferences_default_and_normalize(self):
        defaults = v09_settings.normalize({})
        self.assertIs(defaults["match_wallpaper"], False)
        self.assertEqual(defaults["match_wallpaper_overrides"],
                         {"tint": False, "accent": False, "mode": False})
        values = v09_settings.normalize({
            "match_wallpaper": "true",
            "match_wallpaper_overrides": {"tint": True, "accent": "true", "mode": 1, "extra": True},
        })
        self.assertIs(values["match_wallpaper"], False)
        self.assertEqual(values["match_wallpaper_overrides"],
                         {"tint": True, "accent": False, "mode": False})

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
    def test_offscreen_navigation_presets_and_live_sliders(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen",
               "QT_QUICK_BACKEND": "software", "QT_SCALE_FACTOR": "1"}
        if sys.platform == "win32":
            env["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
        result = subprocess.run([sys.executable, __file__, "--offscreen"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)


def exercise_offscreen():
    from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from settings_qt.__main__ import create_window
    from settings_qt.pages import GROUPS

    check = unittest.TestCase()
    app = QGuiApplication([])
    check.assertEqual(app.platformName(), "offscreen")
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "settings.json"
        # Retain a change unrelated to presets and exercise a stale wallpaper override.
        original = v09_settings.normalize({"dock_position": "left", "appearance": "Dark",
                                           "tint": "#202020", "match_wallpaper": True,
                                           "match_wallpaper_overrides": {"tint": True}})
        v09_settings.save(original, profile)
        engine, window = create_window(app, profile, safe=True)

        def items(parent):
            yield parent
            for child in parent.childItems():
                yield from items(child)

        def item(name):
            for _ in range(100):
                result = next((obj for obj in items(window.contentItem()) if obj.objectName() == name), None)
                if result is not None:
                    return result
                QTest.qWait(10)
            check.fail(f"Missing control: {name}")

        def position(control, fraction=0.5):
            return control.mapToScene(QPointF(control.width() * fraction, control.height() / 2)).toPoint()

        def click(control):
            check.assertTrue(control.isVisible(), control.objectName())
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                             position(control))

        def check_descriptions(page):
            keys = set()
            for row in items(page):
                key = row.property("descriptionKey")
                if key is not None:
                    check.assertTrue(row.property("description").strip(), key)
                    keys.add(key)
            check.assertTrue(keys, page.objectName())
            return keys

        def capture(mode):
            QTest.mouseMove(window, item("quickSetupPage").mapToScene(QPointF(4, 4)).toPoint())
            QTest.qWait(150)
            frame = window.grabWindow()
            scale = float(os.environ["QT_SCALE_FACTOR"])
            check.assertEqual(window.devicePixelRatio(), scale)
            check.assertEqual((frame.width(), frame.height()),
                              (round(window.width() * scale), round(window.height() * scale)))
            directory = os.environ.get("GLASSDESK_Q1_EVIDENCE")
            if directory:
                output = Path(directory)
                output.mkdir(parents=True, exist_ok=True)
                check.assertTrue(frame.save(str(output / f"quick-setup-{mode}-{round(scale * 100)}.png")))

        try:
            window.show()
            QTest.qWait(80)
            check.assertEqual(check_descriptions(item("quickSetupPage")), {"transparency", "roundness", "size"})
            timings = []
            controller = engine.rootContext().contextProperty("preferences")
            with patch("settings_qt.store.broadcast_settings_changed") as notified:
                for key, values in EXPECTED_PRESETS.items():
                    card = item(f"preset_{key}")
                    check.assertTrue(card.property("description").strip(), key)
                    expected = {**original, **dict(zip(PRESET_KEYS, values, strict=True)),
                                "tint": "", "role_tint": False,
                                "match_wallpaper_overrides": {"tint": False, "accent": False, "mode": False}}
                    release, finished = Event(), Event()
                    persist = controller.store.persist

                    def slow_save(edit):
                        if not release.wait(3):
                            raise OSError("Preset save was not released")
                        result = persist(edit)
                        finished.set()
                        return result

                    before = v09_settings.load(profile)
                    with patch.object(controller.store, "persist", slow_save):
                        try:
                            started = perf_counter()
                            click(card)
                            timings.append(1000 * (perf_counter() - started))
                            check.assertTrue(card.property("selected"), key)
                            check.assertEqual(controller.values, expected, key)
                            if expected["appearance"] != "System":
                                frame = window.grabWindow()
                                check.assertFalse(frame.isNull(), key)
                                check.assertEqual(frame.pixelColor(4, 4).lightness() > 127,
                                                  expected["appearance"] == "Light", key)
                            check.assertEqual(v09_settings.load(profile), before, key)
                            notified.assert_not_called()
                        finally:
                            release.set()
                        check.assertTrue(finished.wait(3), key)
                    check.assertEqual(v09_settings.load(profile), expected, key)
                    notified.assert_called_once_with()
                    notified.reset_mock()

                for name, setting, amount in (("transparency", "opacity", 61),
                                              ("roundness", "radius", 21),
                                              ("size", "dock_thickness", 55)):
                    slider = item(f"quick_{name}")
                    slider.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                    QTest.keyClick(window, Qt.Key.Key_Right)
                    check.assertEqual(v09_settings.load(profile)[setting], amount, setting)
                    check.assertIs(v09_settings.load(profile)["match_wallpaper"], True)
                    notified.assert_called_once_with()
                    notified.reset_mock()

                slider = item("quick_size")
                handle = slider.property("handle")
                QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                                 position(handle))
                QTest.mouseMove(window, position(slider, 0.9))
                check.assertTrue(slider.property("pressed"))
                check.assertGreater(v09_settings.load(profile)["dock_thickness"], 55)
                notified.assert_called()
                QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                                   position(slider, 0.9))

                engine.rootContext().contextProperty("preferences").changeQuickSlider("size", 54)
                click(item("preset_frosted"))
                capture("light")
                click(item("preset_vibrant"))
                capture("dark")
                click(item("advancedSettings"))
                check.assertTrue(item("appearancePage").isVisible())
                advanced_keys = set()
                for index, name in enumerate(ADVANCED_PAGES):
                    click(item(f"page_{index}"))
                    advanced_page = item(name)
                    QTest.qWait(80)  # Advanced pages incubate their nested group delegates.
                    advanced_keys.update(check_descriptions(advanced_page))
                schema_keys = {row["key"] for rows in GROUPS.values() for row in rows}
                check.assertTrue(schema_keys <= advanced_keys, schema_keys - advanced_keys)
                click(item("quickSetupNavigation"))
                check.assertTrue(item("quickSetupPage").isVisible())
            print("Card click to optimistic model update (ms):", ", ".join(f"{ms:.2f}" for ms in timings))
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == "__main__":
    if sys.argv[1:] == ["--offscreen"]:
        exercise_offscreen()
    else:
        unittest.main()
