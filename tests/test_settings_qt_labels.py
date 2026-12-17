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
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
               "QT_ENABLE_HIGHDPI_SCALING": "0", "QT_SCALE_FACTOR": "1"}
        env.pop("QT_SCREEN_SCALE_FACTORS", None)
        if sys.platform == "win32":
            env.setdefault("QT_QPA_FONTDIR", str(Path(env["WINDIR"]) / "Fonts"))
        result = subprocess.run([sys.executable, __file__, "--exercise"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)

    def exercise(self, location):
        from PySide6.QtCore import Q_ARG, QDeadlineTimer, QMetaObject, QObject
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlEngine, QQmlExpression
        from PySide6.QtTest import QSignalSpy
        from settings_qt.__main__ import create_window

        app = QGuiApplication([])
        v09_settings.save({"monitor": DISPLAY, "animation_speed": 0}, location)
        with patch("settings_qt.controller.v09_settings.path", return_value=location):
            engine, window = create_window(app, location)
        controller = engine.rootContext().contextProperty("preferences")
        window_context = QQmlEngine.contextForObject(window)
        loader = window_context.objectForName("pageLoader")

        def descendants(parent):
            for child in parent.childItems():
                yield child
                yield from descendants(child)

        def open_page(index, name, keys):
            page = loader.property("item")
            if page is None or page.objectName() != name:
                loaded = QSignalSpy(loader.loaded)
                window.setProperty("pageIndex", index)
                self.assertTrue(loaded.count() or loaded.wait(5000), f"Page did not load: {name}")
                page = loader.property("item")
            self.assertEqual(page.objectName(), name)
            controls = list(descendants(page))
            self.assertLessEqual(keys, {control.property("settingKey") for control in controls}, name)
            return controls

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

            # ComboBox creates its deferred popup when its property is first used.
            popup_name = key + "Popup"
            expression = QQmlExpression(window_context, control, "popup.objectName")
            self.assertEqual(expression.evaluate(), (popup_name, False), key)
            popup = control.findChild(QObject, popup_name)
            self.assertIsNotNone(popup, key)
            opened = QSignalSpy(popup.opened)
            self.assertTrue(QMetaObject.invokeMethod(popup, "open"), key)
            self.assertTrue(opened.count() or opened.wait(5000), key)
            options = popup.property("contentItem")
            self.assertTrue(QMetaObject.invokeMethod(options, "forceLayout"), key)
            list_content = options.property("contentItem")

            def popup_labels():
                return {item.property("index"): item.property("text")
                        for item in list_content.childItems() if item.property("text") is not None}

            # Opening the popup can finish before the ListView incubates its delegates.
            delegates_changed = QSignalSpy(list_content.childrenChanged)
            deadline = QDeadlineTimer(5000)
            actual_labels = popup_labels()
            while len(actual_labels) < len(labels) and not deadline.hasExpired():
                delegates_changed.wait(deadline.remainingTime())
                actual_labels = popup_labels()
            self.assertEqual(actual_labels, dict(enumerate(labels)), key)
            closed = QSignalSpy(popup.closed)
            self.assertTrue(QMetaObject.invokeMethod(popup, "close"), key)
            self.assertTrue(closed.count() or closed.wait(5000), key)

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
                ("dockPage", ("surfaceLooks", "dock", "island")),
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
        from PySide6.QtGui import QGuiApplication

        # Exercise the persisted monitor fallback with a known, empty display inventory.
        with (TemporaryDirectory() as folder,
              patch("settings_qt.store.broadcast_settings_changed"),
              patch.object(QGuiApplication, "screens", return_value=[])):
            SettingsLabelsTests().exercise(Path(folder) / "profile.json")
    else:
        unittest.main()
