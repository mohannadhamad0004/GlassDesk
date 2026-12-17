"""Exercise the Island style setting through the off-screen Settings window."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from settings_qt import pages
import v09_settings


LABELS = {"pill": "Floating pill", "notch": "Notch"}


class SettingsIslandStyleTests(unittest.TestCase):
    def test_labels_and_description(self):
        self.assertEqual({key: pages.OPTION_LABELS[key] for key in LABELS}, LABELS)
        self.assertTrue(pages.DESCRIPTIONS["island_style"].strip())

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
    def test_selector_persists_and_notifies_in_both_directions(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
               "QT_SCALE_FACTOR": "1"}
        if sys.platform == "win32":
            env["QT_QPA_FONTDIR"] = str(Path(env["WINDIR"]) / "Fonts")
        result = subprocess.run([sys.executable, __file__, "--offscreen"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)


def exercise_offscreen():
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from settings_qt.__main__ import create_window

    check = unittest.TestCase()
    app = QGuiApplication([])
    check.assertEqual(app.platformName(), "offscreen")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "settings.json"
        path.write_text('{"version": 9, "appearance": "Dark"}', encoding="utf-8")
        engine, window = create_window(app, path, safe=True)
        preferences = engine.rootContext().contextProperty("preferences")

        def descendants(item):
            yield item
            for child in item.childItems():
                yield from descendants(child)

        def click(button):
            check.assertTrue(button.isVisible())
            point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)

        try:
            window.openPage("dock")
            window.show()
            QTest.qWait(100)
            items = list(descendants(window.contentItem()))
            row, = [item for item in items if item.property("descriptionKey") == "island_style"]
            check.assertEqual(row.property("label"), "Island style")
            check.assertEqual(row.property("description"), pages.DESCRIPTIONS["island_style"])
            page = next(item for item in items if item.objectName() == "dockPage")
            viewport = page.property("contentItem")
            row_y = row.mapToItem(viewport, QPointF()).y() + viewport.property("contentY")
            max_scroll = max(0, viewport.property("contentHeight") - viewport.height())
            viewport.setProperty("contentY", min(max_scroll, max(0, row_y - viewport.height() / 2)))
            buttons = {key: next(item for item in items if item.objectName() == f"island_style_{key}")
                       for key in LABELS}
            check.assertEqual({key: button.property("text") for key, button in buttons.items()}, LABELS)

            def selected():
                return [key for key, button in buttons.items() if button.property("selected")]

            check.assertEqual(selected(), ["pill"])
            with patch("settings_qt.store.broadcast_settings_changed") as notify:
                for style in ("notch", "pill"):
                    click(buttons[style])
                    check.assertEqual(v09_settings.load(path)["island_style"], style)
                    check.assertEqual(selected(), [style])
                    notify.assert_called_once_with()
                    notify.reset_mock()

                evidence = os.environ.get("GLASSDESK_I2_UI_EVIDENCE")
                if evidence:
                    click(buttons["notch"])
                    QTest.mouseMove(window, QPointF(16, 90).toPoint())
                    output = Path(evidence)
                    output.mkdir(parents=True, exist_ok=True)
                    scale = float(os.environ["QT_SCALE_FACTOR"])
                    for mode in ("Dark", "Light"):
                        preferences.change("appearance", mode)
                        QTest.qWait(150)
                        frame = window.grabWindow()
                        check.assertEqual(window.devicePixelRatio(), scale)
                        check.assertEqual((frame.width(), frame.height()),
                                          (round(window.width() * scale), round(window.height() * scale)))
                        check.assertTrue(frame.save(str(output / f"ui-{mode.lower()}-{scale:g}x.png")))
        finally:
            window.close()
            engine.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    if sys.argv[1:] == ["--offscreen"]:
        exercise_offscreen()
    else:
        unittest.main()
