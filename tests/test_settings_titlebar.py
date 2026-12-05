"""Exercise the Settings caption off-screen and on a private Windows desktop."""

import ctypes
from ctypes import wintypes
import importlib.util
from math import ceil
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from settings_qt import titlebar


SCALES = (1, 1.5, 1.75, 2)
DWMWA_CAPTION_BUTTON_BOUNDS = 5
WS_MAXIMIZEBOX = 0x00010000
WS_SYSMENU = 0x00080000
WS_BORDER = 0x00800000


class CaptionGeometryTests(unittest.TestCase):
    def test_signed_screen_coordinates(self):
        point = titlebar.mouse_point(pack(-1048, -862))
        self.assertEqual((point.x, point.y), (-1048, -862))

    def test_fractional_button_edge_tracks_the_pixel_center(self):
        regions = [(titlebar.HTMAXBUTTON, (662, 0, 708, 32))]
        # At 175%, the left edge is 1158.5 px and includes pixel 1158.
        self.assertEqual(titlebar.caption_hit_test(1158, 20, 1.75, regions), titlebar.HTMAXBUTTON)
        self.assertIsNone(titlebar.caption_hit_test(1157, 20, 1.75, regions))


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class SettingsTitlebarTests(unittest.TestCase):
    def run_check(self, platform, mode, scale=1):
        env = {**os.environ, "QT_QPA_PLATFORM": platform, "QT_QUICK_BACKEND": "software",
               "QT_ENABLE_HIGHDPI_SCALING": "0", "QT_SCALE_FACTOR": str(scale)}
        # Use physical Win32 coordinates with only the requested Qt scale.
        env.pop("QT_SCREEN_SCALE_FACTORS", None)
        if sys.platform == "win32":
            env["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
        result = subprocess.run([sys.executable, __file__, mode, str(scale)],
                                env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_glyphs_and_hit_rects_at_each_scale(self):
        for scale in SCALES:
            with self.subTest(scale=scale):
                self.run_check("offscreen", "--offscreen", scale)

    @unittest.skipUnless(sys.platform == "win32", "Requires a Windows HWND")
    def test_native_caption_hit_rects_and_actions_at_each_scale(self):
        for scale in SCALES:
            with self.subTest(scale=scale):
                self.run_check("windows", "--private-desktop", scale)

    @unittest.skipUnless(sys.platform == "win32", "Requires a Windows HWND")
    def test_native_caption_ignores_inherited_screen_scale(self):
        with patch.dict(os.environ, {"QT_SCREEN_SCALE_FACTORS": "1.5;2"}):
            self.run_check("windows", "--private-desktop", 1.75)


def pack(x, y):
    return (x & 0xffff) | ((y & 0xffff) << 16)


def caption_buttons(window):
    from PySide6.QtQuick import QQuickItem

    return [window.findChild(QQuickItem, name) for name in titlebar.CAPTION_BUTTONS.values()]


def check_offscreen(scale, evidence=None):
    from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    import v09_settings
    from settings_qt.__main__ import create_window

    app = QGuiApplication([])
    check = unittest.TestCase()
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "profile.json"
        for mode in ("Light", "Dark"):
            v09_settings.save(v09_settings.normalize({"appearance": mode}), profile)
            engine, window = create_window(app, profile, safe=True)
            window.resize(800, 480)
            window.show()
            QTest.qWait(50)
            check.assertEqual(window.devicePixelRatio(), scale)
            buttons = caption_buttons(window)
            regions = [(titlebar.HTCAPTION, (4, 4, 662, 32))]
            for index, (code, button) in enumerate(zip(titlebar.CAPTION_BUTTONS, buttons, strict=True)):
                left = 662 + 46 * index
                check.assertEqual(button.mapToScene(QPointF()), QPointF(left, 0))
                check.assertEqual((button.width(), button.height()), (46, 32))
                glyph = ("\ue921", "\ue922", "\ue8bb")[index]
                check.assertEqual(button.property("contentItem").property("text"), glyph)
                regions.append((code, (left, 0, left + 46, 32)))

            def hit(x, y):
                return titlebar.caption_hit_test(x, y, scale, regions)

            for code, (left, top, right, bottom) in regions:
                for x in (ceil(left * scale - 0.5), ceil(right * scale - 0.5) - 1):
                    for y in (ceil(top * scale - 0.5), ceil(bottom * scale - 0.5) - 1):
                        check.assertEqual(hit(x, y), code)
            check.assertIsNone(hit(0, 0))
            check.assertIsNone(hit(round(800 * scale), 0))
            check.assertIsNone(hit(round(750 * scale), round(32 * scale)))

            frame = window.grabWindow()
            check.assertEqual(frame.width(), round(800 * scale))
            for index in range(3):
                center = round((685 + 46 * index) * scale)
                ink = [frame.pixelColor(x, y)
                       for x in range(center - round(8 * scale), center + round(8 * scale))
                       for y in range(round(8 * scale), round(24 * scale))]
                check.assertTrue(any(pixel != frame.pixelColor(center, 0) for pixel in ink))
            if evidence:
                check.assertTrue(frame.copy(0, 0, frame.width(), round(32 * scale)).save(
                    str(evidence / f"titlebar-{round(scale * 100)}-{mode.lower()}.png")))

            window.setProperty("nativeCaptionHover", titlebar.HTCLOSE)
            QTest.qWait(30)
            hover = window.grabWindow()
            check.assertEqual(hover.pixelColor(round(760 * scale), round(4 * scale)).name(), "#c42b1c")
            window.toggleMaximized()
            check.assertTrue(window.windowState() & Qt.WindowState.WindowMaximized)
            check.assertEqual(buttons[1].property("glyph"), "\ue923")
            window.toggleMaximized()
            check.assertEqual(window.windowState(), Qt.WindowState.WindowNoState)
            check.assertEqual(buttons[1].property("glyph"), "\ue922")
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def check_windows(scale):
    from test_threading import private_desktop

    private_desktop()
    from settings_qt.windows import (DWMSBT_MAINWINDOW, DWMWA_SYSTEMBACKDROP_TYPE,
                                     GWL_STYLE, _bind, enable_per_monitor_v2)

    enable_per_monitor_v2()
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QSignalSpy
    from settings_qt.__main__ import create_window

    app = QGuiApplication([])
    user = ctypes.WinDLL("user32")
    dwm = ctypes.WinDLL("dwmapi")
    send = _bind(user, "SendMessageW", wintypes.LPARAM, wintypes.HWND, wintypes.UINT,
                 wintypes.WPARAM, wintypes.LPARAM)
    to_screen = _bind(user, "ClientToScreen", wintypes.BOOL, wintypes.HWND,
                      ctypes.POINTER(wintypes.POINT))
    is_zoomed = _bind(user, "IsZoomed", wintypes.BOOL, wintypes.HWND)
    get_client = _bind(user, "GetClientRect", wintypes.BOOL, wintypes.HWND,
                       ctypes.POINTER(wintypes.RECT))
    get_style = _bind(user, "GetWindowLongW", ctypes.c_long, wintypes.HWND, ctypes.c_int)
    set_position = _bind(user, "SetWindowPos", wintypes.BOOL, wintypes.HWND, wintypes.HWND,
                         ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
    get_attribute = _bind(dwm, "DwmGetWindowAttribute", ctypes.c_long, wintypes.HWND,
                          wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    check = unittest.TestCase()
    with TemporaryDirectory() as folder:
        engine, window = create_window(app, Path(folder) / "profile.json", safe=True)
        window.resize(window.minimumWidth(), window.minimumHeight())
        window.show()
        app.processEvents()
        hwnd = int(window.winId())
        check.assertEqual(window.devicePixelRatio(), scale)

        def client_points(px, py):
            screen = wintypes.POINT(px, py)
            check.assertTrue(to_screen(hwnd, ctypes.byref(screen)))
            return pack(px, py), pack(screen.x, screen.y)

        def points(x, y):
            return client_points(round(x * scale), round(y * scale))

        def check_backdrop():
            check.assertTrue(window.property("mica"))
            backdrop = ctypes.c_int()
            check.assertEqual(get_attribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(backdrop),
                                            ctypes.sizeof(backdrop)), 0)
            check.assertEqual(backdrop.value, DWMSBT_MAINWINDOW)
            style = get_style(hwnd, GWL_STYLE)
            shell_styles = WS_MAXIMIZEBOX | WS_SYSMENU | WS_BORDER | titlebar.WS_THICKFRAME
            check.assertEqual(style & shell_styles, shell_styles)
            check.assertFalse(style & titlebar.WS_DLGFRAME)
            native_buttons = wintypes.RECT()
            # DWMWA_CAPTION_BUTTON_BOUNDS reports an empty span with QML in charge.
            check.assertEqual(get_attribute(hwnd, DWMWA_CAPTION_BUTTON_BOUNDS,
                                            ctypes.byref(native_buttons),
                                            ctypes.sizeof(native_buttons)), 0)
            check.assertEqual(native_buttons.left, native_buttons.right)

        def check_button_hits():
            bounds = wintypes.RECT()
            check.assertTrue(get_client(hwnd, ctypes.byref(bounds)))
            for code, button in zip(titlebar.CAPTION_BUTTONS, caption_buttons(window), strict=True):
                x = button.mapToScene(QPointF()).x()
                left = ceil(x * scale - 0.5)
                right = min(bounds.right, ceil((x + button.width()) * scale - 0.5))
                bottom = ceil(button.height() * scale - 0.5)
                for px in (left, (left + right) // 2, right - 1):
                    for py in (0, (bottom - 1) // 2, bottom - 1):
                        _, point = client_points(px, py)
                        check.assertEqual(send(hwnd, titlebar.WM_NCHITTEST, 0, point), code,
                                          (scale, code, px, py))
                _, point = client_points((left + right) // 2, bottom)
                check.assertNotIn(send(hwnd, titlebar.WM_NCHITTEST, 0, point),
                                  titlebar.CAPTION_BUTTONS)

        def click(code, item, *, release_on_button=True):
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            client, screen = points(center.x(), center.y())
            check.assertEqual(send(hwnd, titlebar.WM_NCHITTEST, 0, screen), code)
            send(hwnd, titlebar.WM_NCMOUSEMOVE, code, screen)
            check.assertEqual(window.property("nativeCaptionHover"), code)
            send(hwnd, titlebar.WM_NCLBUTTONDOWN, code, screen)
            check.assertEqual(window.property("nativeCaptionPress"), code)
            send(hwnd, titlebar.WM_LBUTTONUP, 0, client if release_on_button else points(50, 50)[0])
            check.assertEqual(window.property("nativeCaptionPress"), 0)

        def wait_for_signal(signal, action):
            changed = QSignalSpy(signal)
            action()
            check.assertTrue(changed.count() or changed.wait(5000), f"Timed out waiting for {signal}")
            app.processEvents()

        def check_maximized(expected):
            check.assertEqual(bool(is_zoomed(hwnd)), expected)
            check.assertEqual(window.property("maximized"), expected)
            check.assertEqual(maximize.property("glyph"), "\ue923" if expected else "\ue922")
            if expected:
                screen = window.screen().availableGeometry()
                check.assertEqual(window.geometry(), screen)
                check_button_hits()

        minimize, maximize, close = caption_buttons(window)
        check_backdrop()
        check_button_hits()
        # Set a width that cannot always be represented as whole Qt DIPs.
        check.assertTrue(set_position(hwnd, None, 0, 0, 1433, 899, 0x16))
        app.processEvents()
        check_button_hits()
        geometry = window.geometry()
        click(titlebar.HTMAXBUTTON, maximize, release_on_button=False)
        app.processEvents()
        check_maximized(False)
        wait_for_signal(window.maximizedChanged, lambda: click(titlebar.HTMAXBUTTON, maximize))
        check_maximized(True)
        wait_for_signal(window.maximizedChanged, lambda: click(titlebar.HTMAXBUTTON, maximize))
        check_maximized(False)
        check.assertEqual(window.geometry(), geometry)
        for expected in (True, False):
            _, caption = points(50, 16)
            check.assertEqual(send(hwnd, titlebar.WM_NCHITTEST, 0, caption), titlebar.HTCAPTION)
            wait_for_signal(window.maximizedChanged,
                            lambda: send(hwnd, titlebar.WM_NCLBUTTONDBLCLK, titlebar.HTCAPTION, caption))
            check_maximized(expected)
        for expected in (True, False):
            wait_for_signal(window.maximizedChanged, window.toggleMaximized)
            check_maximized(expected)
        wait_for_signal(window.windowStateChanged, lambda: click(titlebar.HTMINBUTTON, minimize))
        check.assertEqual(window.windowState(), Qt.WindowState.WindowMinimized)
        wait_for_signal(window.windowStateChanged, window.showNormal)
        check_backdrop()
        wait_for_signal(window.visibleChanged, lambda: click(titlebar.HTCLOSE, close))
        check.assertFalse(window.isVisible())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--offscreen"]:
        output = Path(sys.argv[3]) if len(sys.argv) > 3 else None
        check_offscreen(float(sys.argv[2]), output)
    elif sys.argv[1:2] == ["--private-desktop"]:
        check_windows(float(sys.argv[2]) if len(sys.argv) > 2 else 1)
    else:
        unittest.main()
