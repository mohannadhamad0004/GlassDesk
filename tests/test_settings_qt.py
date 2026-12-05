"""Store, Win32 notification, and off-screen interaction checks for SET-1."""

import ctypes
import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from settings_qt.store import SettingsStore
from settings_qt import windows
import v09_settings


class SettingsStoreTests(unittest.TestCase):
    def test_load_normalize_round_trip_and_merge(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text('{"version": 9, "radius": 100, "material": "invalid", "tint": "#ABC123"}',
                            encoding="utf-8")
            store = SettingsStore(path)
            self.assertEqual(store.values["radius"], 40)
            self.assertEqual(store.values["material"], "Acrylic")
            self.assertEqual(store.values["tint"], "#ABC123")

            v09_settings.save({**store.values, "search_web": True}, path)
            with patch("settings_qt.store.broadcast_settings_changed") as notify:
                store.change("opacity", 61)
                store.change("opacity", 61)
                notify.assert_called_once_with()
            saved = v09_settings.load(path)
            self.assertEqual(saved, store.values)
            self.assertEqual(saved["opacity"], 61)
            self.assertTrue(saved["search_web"])

    def test_atomic_save_failure_and_retry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            v09_settings.save(v09_settings.normalize({"radius": 20}), path)
            original = path.read_bytes()
            store = SettingsStore(path)
            with patch("settings_qt.store.broadcast_settings_changed") as notify:
                with patch("v08_settings.os.replace", side_effect=OSError("file busy")):
                    with self.assertRaises(OSError):
                        store.change("radius", 26)
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(store.values["radius"], 20)
                self.assertEqual(list(path.parent.iterdir()), [path])
                notify.assert_not_called()

                replace = os.replace
                def check_replace(source, target):
                    self.assertEqual(source.parent, target.parent)
                    self.assertEqual(target.read_bytes(), original)
                    replace(source, target)

                with patch("v08_settings.os.replace", side_effect=check_replace) as atomic:
                    store.change("radius", 26)
                atomic.assert_called_once()
                notify.assert_called_once_with()
                self.assertEqual(v09_settings.load(path)["radius"], 26)
                self.assertEqual(list(path.parent.iterdir()), [path])

    def test_broadcast_uses_registered_message_and_broadcast_handle(self):
        user = Mock()
        user.RegisterWindowMessageW.return_value = 0xC123
        with patch.object(windows.sys, "platform", "win32"):
            with patch.object(ctypes, "WinDLL", return_value=user, create=True):
                windows.broadcast_settings_changed()
                user.RegisterWindowMessageW.return_value = 0
                windows.broadcast_settings_changed()
        user.RegisterWindowMessageW.assert_called_with("GlassDesk.SettingsChanged")
        user.PostMessageW.assert_called_once_with(0xFFFF, 0xC123, 0, 0)


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class AppearanceTests(unittest.TestCase):
    def test_controls_persist_appearance_values_and_render(self):
        with TemporaryDirectory() as folder:
            location = Path(folder) / "profile.json"
            v09_settings.save(v09_settings.normalize({"opacity": 60, "appearance": "Dark"}), location)
            with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}):
                if sys.platform == "win32":
                    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
                self.exercise_window(location)

    def exercise_window(self, location):
        from PySide6.QtCore import QCoreApplication, QEvent, QMetaObject, QObject, QPointF, Qt
        from PySide6.QtGui import QColor, QGuiApplication
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        from settings_qt.__main__ import create_window

        app = QGuiApplication([])
        engine, window = create_window(app, location)

        def visual_item(parent, name):
            if parent.objectName() == name:
                return parent
            for child in parent.childItems():
                result = visual_item(child, name)
                if result is not None:
                    return result
            return None

        def item(name):
            result = visual_item(window.contentItem(), name)
            self.assertIsNotNone(result, name)
            return result

        def click(control):
            center = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)

        def saved(key, value):
            self.assertEqual(v09_settings.load(location)[key], value, key)

        def capture(state):
            QTest.qWait(220)
            frame = window.grabWindow()
            ratio = float(os.environ.get("QT_SCALE_FACTOR", "1"))
            self.assertFalse(frame.isNull())
            self.assertAlmostEqual(window.devicePixelRatio(), ratio)
            self.assertEqual(frame.width(), round(window.width() * ratio))
            self.assertEqual(frame.height(), round(window.height() * ratio))
            output = os.environ.get("GLASSDESK_SET1_EVIDENCE")
            if output:
                output = Path(output)
                output.mkdir(parents=True, exist_ok=True)
                self.assertTrue(frame.save(str(output / f"appearance-{int(ratio * 100)}-{state}.png")))

        try:
            with patch("settings_qt.store.broadcast_settings_changed"):
                window.show()
                QTest.qWait(100)
                click(item("advancedSettings"))
                tint = item("tint")
                self.assertFalse(tint.property("checked"))
                palette = item("theme")
                palette.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                self.assertTrue(palette.property("visualFocus"))
                capture("off-focus")

                click(tint)
                self.assertTrue(tint.property("checked"))
                saved("tint", "#222c42")
                click(palette)
                popup = window.findChild(QObject, "themePopup")
                self.assertIsNotNone(popup)
                self.assertTrue(popup.property("visible"))
                capture("on-popup")
                QTest.keyClick(window, Qt.Key.Key_Down)
                QTest.keyClick(window, Qt.Key.Key_Return)
                saved("theme", "Ocean")
                QTest.qWait(220)
                self.assertFalse(popup.property("visible"))

                click(tint)
                self.assertFalse(tint.property("checked"))
                saved("tint", "")
                self.assertIsNone(window.findChild(QObject, "tintPicker"))
                click(item("chooseTint"))
                picker = window.findChild(QObject, "tintPicker")
                self.assertIsNotNone(picker)
                self.assertTrue(picker.property("visible"))
                picker.setProperty("selectedColor", QColor("#264980"))
                self.assertTrue(QMetaObject.invokeMethod(picker, "accept"))
                window.requestActivate()
                self.assertTrue(QTest.qWaitForWindowActive(window))
                saved("tint", "#264980")
                self.assertTrue(tint.property("checked"))

                for control, key, value in (("material_Blur", "material", "Blur"),
                                            ("material_Solid", "material", "Solid"),
                                            ("material_Acrylic", "material", "Acrylic"),
                                            ("appearance_Light", "appearance", "Light"),
                                            ("appearance_System", "appearance", "System"),
                                            ("appearance_Dark", "appearance", "Dark")):
                    click(item(control))
                    saved(key, value)

                for key, old, new in (("opacity", 60, 61), ("intensity", 76, 77),
                                      ("radius", 20, 21), ("animation_speed", 100, 101)):
                    slider = item(key)
                    self.assertEqual(slider.property("value"), old)
                    slider.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                    QTest.keyClick(window, Qt.Key.Key_Right)
                    saved(key, new)

                for page in range(1, 6):
                    click(item(f"page_{page}"))
                    QTest.qWait(40)
                    self.assertEqual(window.property("pageIndex"), page)
                    self.assertIsNone(window.findChild(QQuickItem, "appearancePage"))
                click(item("page_0"))
                self.assertIsNotNone(window.findChild(QQuickItem, "appearancePage"))
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            del app


if __name__ == "__main__":
    unittest.main()
