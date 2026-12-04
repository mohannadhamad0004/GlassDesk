"""Offscreen coverage of choice captions and their persisted values."""

import importlib.util
import json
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
import v09_taskbar


DISPLAY = r"\\.\DISPLAY10"


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class SettingsLabelsTests(unittest.TestCase):
    def test_every_choice_caption_and_profile_value(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
        if sys.platform == "win32":
            env.setdefault("QT_QPA_FONTDIR", str(Path(env["WINDIR"]) / "Fonts"))
        result = subprocess.run([sys.executable, __file__, "--exercise"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)

    def exercise(self, location):
        from PySide6.QtCore import Q_ARG, QMetaObject, QObject
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtTest import QTest
        from settings_qt.__main__ import create_window

        app = QGuiApplication([])
        v09_settings.save({"monitor": DISPLAY}, location)
        with patch("settings_qt.controller.v09_settings.path", return_value=location):
            engine, window = create_window(app, location)
        controller = engine.rootContext().contextProperty("preferences")

        def descendants(parent):
            for child in parent.childItems():
                yield child
                yield from descendants(child)

        def open_page(index, name, keys):
            window.setProperty("pageIndex", index)
            for _ in range(150):
                for item in descendants(window.contentItem()):
                    if item.objectName() == name:
                        controls = list(descendants(item))
                        if keys <= {control.property("settingKey") for control in controls}:
                            return controls
                QTest.qWait(10)
            self.fail(f"Page did not load: {name}")

        def saved(key):
            return json.loads(location.read_text(encoding="utf-8"))[key]

        def check_combo(control, key):
            model = list(control.property("model"))
            if key == "monitor":
                self.assertEqual(model, ["Cursor", "Primary", DISPLAY])
                labels = ["Follow cursor", "Primary display", "Display 10"]
            else:
                labels = [pages.OPTION_LABELS[value] for value in model]
            self.assertEqual(len(set(labels)), len(model), key)

            popup = control.findChild(QObject, key + "Popup")
            self.assertIsNotNone(popup, key)
            self.assertTrue(QMetaObject.invokeMethod(popup, "open"), key)
            QTest.qWait(30)
            list_content = popup.property("contentItem").property("contentItem")
            popup_labels = {item.property("index"): item.property("text")
                            for item in list_content.childItems() if item.property("text") is not None}
            self.assertEqual(popup_labels, dict(enumerate(labels)), key)
            self.assertTrue(QMetaObject.invokeMethod(popup, "close"), key)

            # The stored monitor remains in the list only while it is selected.
            for index in reversed(range(len(model))):
                value, label = model[index], labels[index]
                with self.subTest(key=key, value=value):
                    self.assertNotEqual(label, value.lower())
                    self.assertTrue(QMetaObject.invokeMethod(control, "activated", Q_ARG(int, index)))
                    self.assertEqual(saved(key), value)
                    self.assertEqual(control.property("currentIndex"), index)
                    self.assertEqual(control.property("displayText"), label)

        def check_segments(control, key):
            for value in control.property("options").toVariant():
                with self.subTest(key=key, value=value):
                    button = next(item for item in descendants(control)
                                  if item.objectName() == f"{key}_{value}")
                    label = button.property("text")
                    self.assertEqual(label, pages.OPTION_LABELS[value])
                    self.assertNotEqual(label, value.lower())
                    self.assertTrue(QMetaObject.invokeMethod(button, "clicked"))
                    self.assertEqual(saved(key), value)
                    self.assertTrue(button.property("selected"))

        groups = {row["key"]: row["options"] for group in pages.GROUPS.values()
                  for row in group if row["kind"] == "choice"}
        schema = {**groups, "theme": controller.palettes}
        seen_combos = set()
        seen_segments = set()
        window.show()
        try:
            page_groups = (
                ("appearancePage", ()),
                ("dockPage", ("dock", "island")),
                ("widgetPage", ()),
                ("clockPage", ("clock",)),
                ("startupPage", ("shortcuts", "display")),
                ("searchPage", ("search", "taskbar")),
            )
            for index, (name, group_names) in enumerate(page_groups):
                keys = {row["key"] for group in group_names for row in pages.GROUPS[group]
                        if row["kind"] == "choice"}
                for control in open_page(index, name, keys):
                    key = control.property("settingKey")
                    if key is not None:
                        seen_combos.add(key)
                        if key == "taskbar_mode" and not controller.systemProfile:
                            self.assertEqual(list(control.property("model")), [v09_taskbar.DEFAULT])
                        elif key != "monitor":
                            self.assertEqual(list(control.property("model")), list(schema[key]))
                        check_combo(control, key)
                    elif control.objectName() in ("appearance", "material"):
                        key = control.objectName()
                        seen_segments.add(key)
                        check_segments(control, key)
            self.assertEqual(seen_combos, set(schema))
            self.assertEqual(seen_segments, {"appearance", "material"})
        finally:
            window.close()
            engine.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    if sys.argv[1:] == ["--exercise"]:
        with TemporaryDirectory() as folder, patch("settings_qt.store.broadcast_settings_changed"):
            SettingsLabelsTests().exercise(Path(folder) / "profile.json")
    else:
        unittest.main()
