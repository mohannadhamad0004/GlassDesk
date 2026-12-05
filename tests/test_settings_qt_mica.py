"""Check the Settings backdrop and navigation without showing a desktop window."""

from contextlib import contextmanager
import ctypes
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from settings_qt import __main__ as settings_main, windows
import v09_settings


PAGES = {
    "appearance": "appearancePage",
    "dock": "dockPage",
    "widgets": "widgetPage",
    "clock": "clockPage",
    "startup": "startupPage",
    "search": "searchPage",
}


class NativeMicaTests(unittest.TestCase):
    def test_extends_the_non_layered_frame_before_enabling_mica(self):
        hwnd = 1234
        dwm = Mock()
        user = Mock()
        calls = []

        def extend(handle, margins):
            self.assertEqual(handle, hwnd)
            frame = margins._obj
            self.assertEqual((frame.left, frame.right, frame.top, frame.bottom), (-1, -1, -1, -1))
            calls.append("extend")
            return 0

        def set_attribute(handle, attribute, value, size):
            if attribute == windows.DWMWA_SYSTEMBACKDROP_TYPE:
                self.assertEqual(handle, hwnd)
                self.assertEqual(value._obj.value, windows.DWMSBT_MAINWINDOW)
                calls.append("mica")
            return 0

        styles = {windows.GWL_EXSTYLE: windows.WS_EX_LAYERED | 0x80,
                  windows.GWL_STYLE: 0x860B0000}

        def set_style(_hwnd, index, value):
            previous = styles[index]
            styles[index] = value
            return previous

        user.GetWindowLongW.side_effect = lambda _hwnd, index: styles[index]
        user.SetWindowLongW.side_effect = set_style
        user.SetWindowPos.side_effect = lambda *_: calls.append("refresh") or True
        dwm.DwmExtendFrameIntoClientArea.side_effect = extend
        dwm.DwmSetWindowAttribute.side_effect = set_attribute
        install, remove, callback = Mock(return_value=True), Mock(), Mock()
        with (patch.object(windows.sys, "platform", "win32"),
              patch.object(ctypes, "WinDLL", side_effect={"user32": user, "dwmapi": dwm}.__getitem__,
                           create=True),
              patch.object(windows, "_mica_caption_subclass", return_value=(install, remove, callback))):
            self.assertTrue(windows.apply_mica(hwnd, "mica", dark=True))
            self.assertEqual(calls, ["refresh", "extend", "mica", "refresh"])
            self.assertEqual(styles, {windows.GWL_EXSTYLE: 0x80,
                                      windows.GWL_STYLE: 0x860B0000 | windows.WS_CAPTION})
            install.assert_called_once_with(hwnd, callback, 1, 0)
            remove.assert_not_called()

            calls.clear()
            self.assertTrue(windows.apply_mica(hwnd, "mica", dark=False))
            self.assertEqual(calls, ["extend", "mica"])

            dwm.DwmExtendFrameIntoClientArea.side_effect = None
            dwm.DwmExtendFrameIntoClientArea.return_value = -1
            self.assertFalse(windows.apply_mica(hwnd, "mica", dark=False))

    def test_forwards_activation_to_dwm_without_repainting_the_caption(self):
        hwnd = 1234
        user = Mock()
        user.DefWindowProcW.return_value = 1
        controls = Mock()
        controls.DefSubclassProc.return_value = 7
        self.addCleanup(windows._mica_caption_subclass.cache_clear)
        with (patch.object(ctypes, "WinDLL", side_effect={"user32": user, "comctl32": controls}.__getitem__,
                           create=True),
              patch.object(ctypes, "WINFUNCTYPE", side_effect=lambda *_: lambda callback: callback,
                           create=True)):
            _, _, callback = windows._mica_caption_subclass()

        for active in (True, False):
            self.assertEqual(callback(hwnd, windows.WM_NCACTIVATE, active, 2345, 1, 0), 1)
            user.DefWindowProcW.assert_called_with(hwnd, windows.WM_NCACTIVATE, active, -1)
        controls.DefSubclassProc.assert_not_called()

        self.assertEqual(callback(hwnd, windows.WM_NCDESTROY, 0, 0, 1, 0), 7)
        controls.RemoveWindowSubclass.assert_called_once_with(hwnd, callback, 1)
        controls.DefSubclassProc.assert_called_once_with(hwnd, windows.WM_NCDESTROY, 0, 0)


@unittest.skipUnless(sys.platform == "win32", "Settings navigation uses HWND properties")
class SettingsNavigationTests(unittest.TestCase):
    def test_delivery_and_pending_requests_for_all_pages(self):
        from v08_native import Surface

        owner = Surface("Settings navigation owner", None)
        self.addCleanup(owner.close)
        child = Surface("Settings navigation recipient", None)
        self.addCleanup(child.close)

        for page in PAGES:
            with self.subTest(page=page, state="cold"):
                self.assertFalse(windows.request_settings_navigation(owner.hwnd, page))
                self.assertEqual(windows.take_settings_navigation(owner.hwnd),
                                 {"page": page, "section": None, "review": False})
                self.assertIsNone(windows.take_settings_navigation(owner.hwnd))

        windows.register_settings_window(owner.hwnd, child.hwnd)
        for page in PAGES:
            with self.subTest(page=page, state="warm"):
                self.assertTrue(windows.request_settings_navigation(owner.hwnd, page))
                self.assertEqual(windows.take_settings_navigation(owner.hwnd)["page"], page)
                self.assertIsNone(windows.take_settings_navigation(owner.hwnd))

        self.assertTrue(windows.request_settings_navigation(owner.hwnd, "dock", "pins", True))
        self.assertEqual(windows.take_settings_navigation(owner.hwnd),
                         {"page": "dock", "section": "pins", "review": True})
        child.close()
        self.assertFalse(windows.request_settings_navigation(owner.hwnd, "widgets"))


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class OffscreenSettingsTests(unittest.TestCase):
    def test_rendering_and_page_routes(self):
        env = {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
        if sys.platform == "win32":
            env["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
        result = subprocess.run([sys.executable, __file__, "--offscreen"], env={**os.environ, **env},
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class OffscreenSettingsChecks:
    def setUp(self):
        from PySide6.QtGui import QGuiApplication

        self.app = QGuiApplication([])
        self.addCleanup(self.release_app)
        self.profile = Path(self.enterContext(TemporaryDirectory())) / "profile.json"

    def release_app(self):
        self.app.shutdown()
        del self.app

    @contextmanager
    def create_window(self, appearance="Dark"):
        from PySide6.QtCore import QCoreApplication, QEvent

        v09_settings.save(v09_settings.normalize({"appearance": appearance}), self.profile)
        engine, window = settings_main.create_window(self.app, self.profile, safe=True)
        try:
            yield window
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_clear_caption_and_sidebar_transmit_more_than_the_content_pane(self):
        from PySide6.QtTest import QTest

        for appearance in ("Light", "Dark"):
            with self.subTest(appearance=appearance), self.create_window(appearance) as window:
                self.assertEqual(window.color().alpha(), 0)
                self.assertEqual(window.format().alphaBufferSize(), 8)
                window.openPage("appearance")
                window.show()
                QTest.qWait(50)

                def alpha(frame, x, y):
                    ratio = window.devicePixelRatio()
                    return frame.pixelColor(round(x * ratio), round(y * ratio)).alpha()

                samples = [(320, 16), (60, 400), (500, 46)]
                fallback = window.grabWindow()
                self.assertEqual([alpha(fallback, *point) for point in samples], [255] * len(samples))
                window.setProperty("mica", True)
                frame = window.grabWindow()
                self.assertEqual(windows.DWMSBT_MAINWINDOW, 2)
                caption, sidebar, content = (alpha(frame, *point) for point in samples)
                # Reserve at least 80% of a DWM channel shift in the clear chrome.
                self.assertLessEqual(max(caption, sidebar), round(0.20 * 255))
                self.assertGreaterEqual(content, round(0.80 * 255))
                self.assertLess(content, 255)

    def test_text_scrims_keep_worst_case_backdrops_legible(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor
        from PySide6.QtTest import QTest
        from theme import _luminance

        def items(parent):
            yield parent
            for child in parent.childItems():
                yield from items(child)

        def composite(color, backdrop):
            return tuple(round(channel * color.alphaF() + behind * (1 - color.alphaF()))
                         for channel, behind in zip(color.getRgb()[:3], backdrop))

        for appearance, backdrop in (("Light", (0, 0, 0)), ("Dark", (255, 255, 255))):
            with self.create_window(appearance) as window:
                window.setProperty("mica", True)
                window.show()
                QTest.qWait(100)
                for page, labels in (
                    ("quick", ("GlassDesk Settings", "Let the desktop show through.")),
                    ("appearance", ("Quick setup",)),
                ):
                    window.openPage(page)
                    QTest.qWait(100)
                    for label in labels:
                        with self.subTest(appearance=appearance, page=page, label=label):
                            item = next(child for child in items(window.contentItem())
                                        if child.isVisible() and child.property("text") == label
                                        and isinstance(child.property("color"), QColor))
                            point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
                            ink = item.property("color")
                            item.setOpacity(0)
                            frame = window.grabWindow()
                            item.setOpacity(1)
                            dpr = window.devicePixelRatio()
                            pixel = frame.pixelColor(round(point.x() * dpr), round(point.y() * dpr))
                            background = composite(pixel, backdrop)
                            low, high = sorted((_luminance(composite(ink, background)), _luminance(background)))
                            self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)

    def test_each_cli_page_id_loads_its_qml_page(self):
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest

        for page, object_name in PAGES.items():
            with self.subTest(page=page), self.create_window() as window:
                with patch.object(sys, "argv", ["settings_qt", "--page", page]):
                    options = settings_main.parse_args()
                settings_main.navigate(window, options.page, options.section, options.review)
                window.show()
                for _ in range(100):
                    if window.findChild(QQuickItem, object_name) is not None:
                        break
                    QTest.qWait(10)
                self.assertIsNotNone(window.findChild(QQuickItem, object_name))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--offscreen"]:
        del sys.argv[1]

        class OffscreenChecks(OffscreenSettingsChecks, unittest.TestCase):
            pass

        unittest.main(defaultTest="OffscreenChecks")
    else:
        unittest.main()
