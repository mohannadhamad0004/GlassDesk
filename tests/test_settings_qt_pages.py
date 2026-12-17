"""Off-screen acceptance tests for SET-2 and optional page evidence export."""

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
import v08_settings
import v09_settings
import v09_taskbar


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class SettingsPagesTests(unittest.TestCase):
    def test_offscreen_controls_dialogs_and_round_trip(self):
        result = subprocess.run([sys.executable, __file__, "--exercise"], capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)

    def run_offscreen(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
        }):
            if sys.platform == "win32":
                os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
            self.exercise_pages(Path(folder))

    def exercise_pages(self, folder):
        from PySide6.QtCore import Q_ARG, QCoreApplication, QEvent, QMetaObject, QObject, Qt
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtTest import QTest
        from settings_qt.__main__ import create_window

        location = folder / "profile.json"
        v09_settings.save(v09_settings.normalize({"appearance": "Dark"}), location)
        runtime_status = location.with_suffix(".runtime.json")
        v08_settings.save_normalized(
            {"search_hotkey": "Ctrl+Alt+F", "search_hotkey_collision": True}, runtime_status)
        app = QGuiApplication([])

        with patch("settings_qt.store.broadcast_settings_changed") as notified, \
                patch("settings_qt.windows.broadcast_settings_changed") as startup_notified, \
                patch("settings_qt.pages.window_tracker.resolve_shortcuts") as resolve, \
                patch("settings_qt.controller.app_catalog.discover") as discover, \
                patch("settings_qt.controller.v08_startup.shortcut", return_value=False) as startup, \
                patch("settings_qt.controller.v09_taskbar.restore_now") as restore:
            # Isolate Windows-specific controls from the real profile and OS effects.
            with patch("settings_qt.controller.v09_settings.path", return_value=location):
                engine, window = create_window(app, location, overlay_window=1)
            controller = engine.rootContext().contextProperty("preferences")

            def visual(parent, name):
                if parent.objectName() == name:
                    return parent
                for child in parent.childItems():
                    result = visual(child, name)
                    if result is not None:
                        return result
                return None

            def item(name):
                wait_until(lambda: visual(window.contentItem(), name) is not None, name)
                return visual(window.contentItem(), name)

            def popup(name):
                result = window.findChild(QObject, name)
                self.assertIsNotNone(result, name)
                return result

            def wait_until(condition, message=None):
                for _ in range(150):
                    if condition():
                        return
                    QTest.qWait(10)
                self.assertTrue(condition(), message)

            def show_page(index, name):
                self.assertTrue(QMetaObject.invokeMethod(item(f"page_{index}"), "clicked"))
                wait_until(lambda: visual(window.contentItem(), name) is not None)

            def press(name):
                button = item(name)
                self.assertTrue(button.property("enabled"), name)
                self.assertTrue(QMetaObject.invokeMethod(button, "clicked"), name)

            def saved(key):
                return v09_settings.load(location)[key]

            def capture(name):
                QTest.qWait(120)
                frame = window.grabWindow()
                ratio = float(os.environ.get("QT_SCALE_FACTOR", "1"))
                self.assertFalse(frame.isNull())
                self.assertAlmostEqual(window.devicePixelRatio(), ratio)
                self.assertEqual(frame.width(), round(window.width() * ratio))
                self.assertEqual(frame.height(), round(window.height() * ratio))
                output = os.environ.get("GLASSDESK_SET2_EVIDENCE")
                if output:
                    output = Path(output)
                    output.mkdir(parents=True, exist_ok=True)
                    self.assertTrue(frame.save(str(output / f"{name}-{round(ratio * 100)}.png")))

            expected = (
                ("dock-island", "dockPage", (
                    "dock_thickness dock_icon dock_spacing dock dock_position dock_autohide "
                    "magnification builtins notch volume_key_popup brightness_slider_popup "
                    "island_trigger island_hide_ms island_edge island_align topmost media_enabled").split()),
                ("widget-gallery", "widgetPage", ["widget", "widgets_locked"]),
                ("clock", "clockPage", (
                    "clock_face clock_format clock_seconds date_format clock_mode clock_side "
                    "clock_topmost week_sunday").split()),
                ("startup-recovery", "startupPage", (
                    "on_demand startup_animation overlay_hotkey win_tap dismiss_on_launch monitor "
                    "suppress_fullscreen").split()),
                ("search-taskbar", "searchPage", ["taskbar_mode", "search_hotkey", "search_recent", "search_web"]),
            )
            schema = {row["key"]: row for group in pages.GROUPS.values() for row in group}
            try:
                if os.environ.get("GLASSDESK_SET2_EVIDENCE"):
                    # A tall off-screen viewport includes the entire dock page.
                    window.setHeight(1120)
                window.show()
                for index, (name, page, keys) in enumerate(expected, start=1):
                    show_page(index, page)
                    if index == 4 and controller.systemProfile:
                        wait_until(lambda: controller.startupAvailable)
                    if index == 5:
                        wait_until(lambda: item("searchHotkeyInfoBar").property("visible"))
                    capture(name)
                    if index == 5:
                        bar = item("searchHotkeyInfoBar")
                        v08_settings.save_normalized(
                            {"search_hotkey": "Ctrl+Alt+K", "search_hotkey_collision": True}, runtime_status)
                        wait_until(lambda: not bar.property("visible"))
                        v08_settings.save_normalized(
                            {"search_hotkey": "Ctrl+Alt+F", "search_hotkey_collision": True}, runtime_status)
                        wait_until(lambda: bar.property("visible"))
                        runtime_status.unlink()
                        wait_until(lambda: not bar.property("visible"))
                    for key in keys:
                        row = schema[key]
                        control = item(key)
                        before = saved(key)
                        if row["kind"] == "toggle":
                            control.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                            QTest.keyClick(window, Qt.Key.Key_Space)
                            self.assertIs(saved(key), not before, key)
                        elif row["kind"] == "size":
                            limits = {"dock_thickness": (44, 86), "dock_icon": (20, 48),
                                      "dock_spacing": (4, 26), "island_hide_ms": (150, 3000)}
                            self.assertEqual((control.property("from"), control.property("to")), limits[key])
                            control.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                            QTest.keyClick(window, Qt.Key.Key_Right)
                            self.assertEqual(saved(key), before + 1, key)
                        else:
                            model = control.property("model")
                            if key == "monitor":
                                self.assertEqual(list(model[:2]), ["Cursor", "Primary"])
                            elif key == "taskbar_mode":
                                allowed = v09_taskbar.MODES if controller.systemProfile else (v09_taskbar.DEFAULT,)
                                self.assertEqual(list(model), list(allowed))
                            else:
                                self.assertEqual(list(model), row["options"])
                            if len(model) > 1:
                                new_index = (model.index(before) + 1) % len(model)
                                self.assertTrue(QMetaObject.invokeMethod(control, "activated", Q_ARG(int, new_index)))
                                self.assertEqual(saved(key), model[new_index], key)
                        if saved(key) != before:
                            notified.assert_called_with()
                            notified.reset_mock()

                if controller.systemProfile:
                    press("restoreTaskbar")
                    wait_until(lambda: restore.called)
                    self.assertEqual(saved("taskbar_mode"), v09_taskbar.DEFAULT)

                show_page(2, "widgetPage")
                for name in controller.widgetNames:
                    control = item(f"show_{name}")
                    before = control.property("checked")
                    control.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                    QTest.keyClick(window, Qt.Key.Key_Space)
                    self.assertIs(saved("widget_layout")[name]["show"], not before)
                    self.assertTrue(item(f"size_{name}").property("enabled"))
                press("size_Calendar")
                wait_until(lambda: popup("widgetSizeDialog").property("visible"))
                width, height = item("widgetWidth"), item("widgetHeight")
                self.assertEqual((width.property("text"), height.property("text")), ("268", "218"))
                width.setProperty("text", "155")
                self.assertFalse(item("saveWidgetSize").property("enabled"))
                width.setProperty("text", "480")
                height.setProperty("text", "421")
                self.assertFalse(item("saveWidgetSize").property("enabled"))
                height.setProperty("text", "100")
                press("saveWidgetSize")
                wait_until(lambda: not popup("widgetSizeDialog").property("visible"))
                self.assertEqual(saved("widget_layout")["Calendar"], {"w": 480, "h": 100, "show": True})
                current = v09_settings.load(location)
                current["widget_layout"]["Calendar"].update(x=12, y=45)
                v09_settings.save(current, location)
                press("resetWidgetPositions")
                self.assertEqual(saved("widget_layout")["Calendar"], {"show": True})
                self.assertEqual(controller.widgets["Calendar"], {"w": 268, "h": 218, "show": True})

                show_page(1, "dockPage")
                press("managePins")
                wait_until(lambda: popup("pinManager").property("visible"))
                press("pinWebsite")
                item("websiteAddress").setProperty("text", "https://example.org/calendar")
                press("addWebsite")
                self.assertEqual(saved("shortcuts")[0]["path"], "https://example.org/calendar")
                file = folder / "Calendar.lnk"
                file.touch()
                press("pinFile")
                item("pinFilePath").setProperty("text", str(file))
                press("addPinFile")
                self.assertEqual(saved("shortcuts")[1]["path"], str(file))
                press("movePinUp_1")
                self.assertEqual(saved("shortcuts")[0]["path"], str(file))
                press("movePinDown_0")
                self.assertEqual(saved("shortcuts")[1]["path"], str(file))
                press("removePin_0")
                self.assertEqual([pin["path"] for pin in saved("shortcuts")], [str(file)])

                alias = str(folder / "Calendar work.lnk")
                discover.return_value = [{"name": "Calendar work", "path": alias}]
                press("pinLibrary")
                wait_until(lambda: controller.catalogCount == 1)
                item("appQuery").setProperty("text", "work")
                press("catalogApp_0")
                press("addSelectedApps")
                self.assertTrue(controller.addCatalogPins([alias]))
                self.assertEqual(len(saved("shortcuts")), 2)
                self.assertTrue(QMetaObject.invokeMethod(popup("pinManager"), "accept"))
                wait_until(lambda: not popup("pinManager").property("visible"))
                target = str(folder / "calendar.exe")
                resolve.return_value = {str(file): target, alias: target}
                press("reviewPins")
                wait_until(lambda: len(controller.similarPins) == 1)
                self.assertFalse(controller.removeSimilarPins([str(file), alias]))
                control = item(f"reviewPin_{alias}")
                control.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                QTest.keyClick(window, Qt.Key.Key_Space)
                press("confirmPinReview")
                press("removeSimilarPinsDialogConfirm")
                self.assertEqual([pin["path"] for pin in saved("shortcuts")], [str(file)])
                wait_until(lambda: not popup("reviewPinsDialog").property("visible"))

                show_page(4, "startupPage")
                if controller.systemProfile:
                    startup.assert_called_once_with("read", edition="09")
                    startup.return_value = True
                    shortcut = item("startupShortcut")
                    shortcut.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                    QTest.keyClick(window, Qt.Key.Key_Space)
                    wait_until(lambda: controller.startupEnabled)
                    startup.assert_called_with("enable", edition="09")
                    startup_notified.assert_called_once_with()
                press("resetAppearance")
                wait_until(lambda: popup("resetAppearanceDialog").property("visible"))
                notified.reset_mock()
                press("resetAppearanceDialogConfirm")
                notified.assert_called_once_with()
                self.assertEqual(saved("dock_thickness"), v09_settings.normalize({})["dock_thickness"])
                self.assertEqual([pin["path"] for pin in saved("shortcuts")], [str(file)])
                press("resetAll")
                wait_until(lambda: popup("resetAllDialog").property("visible"))
                if controller.systemProfile:
                    startup.return_value = False
                notified.reset_mock()
                press("resetAllDialogConfirm")
                notified.assert_called_once_with()
                self.assertEqual(v09_settings.load(location), v09_settings.normalize({}))
                if controller.systemProfile:
                    wait_until(lambda: not controller.recoveryBusy)
                    startup.assert_called_with("disable", edition="09")
            finally:
                window.close()
                engine.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                del app


if __name__ == "__main__":
    if sys.argv[1:] == ["--exercise"]:
        SettingsPagesTests().run_offscreen()
    else:
        unittest.main()
