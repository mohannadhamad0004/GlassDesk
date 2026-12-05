"""Exercise the Quick setup preview and persistence through the UI queue."""

import importlib.util
import os
from pathlib import Path
from queue import SimpleQueue
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


class QuickSetupLatencyTests(unittest.TestCase):
    def test_preset_tone_refresh_restores_mica_without_reinstalling_the_caption(self):
        from settings_qt import windows

        dwm = Mock()
        native_calls = []

        def set_attribute(hwnd, attribute, value, size):
            self.assertEqual(hwnd, 1234)
            native_calls.append((attribute, value._obj.value))
            return 0

        dwm.DwmSetWindowAttribute.side_effect = set_attribute
        with (patch.object(windows.sys, "platform", "win32"),
              patch.object(windows.ctypes, "WinDLL", return_value=dwm, create=True) as load):
            self.assertTrue(windows.apply_mica(1234, "mica", dark=True, refresh_tone=True))
        load.assert_called_once_with("dwmapi")
        dwm.DwmExtendFrameIntoClientArea.assert_not_called()
        self.assertEqual(native_calls, [
            (windows.DWMWA_SYSTEMBACKDROP_TYPE, windows.DWMSBT_NONE),
            (windows.DWMWA_USE_IMMERSIVE_DARK_MODE, 1),
            (windows.DWMWA_SYSTEMBACKDROP_TYPE, windows.DWMSBT_MAINWINDOW),
        ])

    @unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("PySide6"),
                         "Requires Windows and PySide6")
    def test_overlay_repaints_once_while_persistence_is_blocked(self):
        result = subprocess.run([sys.executable, __file__, "--offscreen"],
                                env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def exercise():
    from PySide6.QtGui import QGuiApplication

    from desktop_settings import SettingsMixin
    from settings_qt.controller import SettingsController
    from settings_qt import quick_setup, windows
    from settings_qt.store import SettingsStore
    import v08_native as native
    import v09_settings

    check = unittest.TestCase()
    app = QGuiApplication([])
    check.assertEqual(app.platformName(), "offscreen")
    with TemporaryDirectory() as directory:
        profile = Path(directory) / "profile.json"
        original = v09_settings.normalize({"appearance": "Dark", "dock_position": "left"})
        v09_settings.save(original, profile)
        pending = SimpleQueue()

        def drain():
            while not pending.empty():
                action, args = pending.get_nowait()
                action(*args)

        def surface(role):
            result = SimpleNamespace(role=role, appearance=None, visible=True, redraw=Mock())

            def style(*appearance):
                if result.appearance != appearance:
                    result.appearance = appearance
                    result.redraw()

            result.style = Mock(side_effect=style)
            return result

        desktop = SettingsMixin()
        desktop.path, desktop.edition, desktop.cfg = profile, v09_settings, original
        desktop.palette = Mock(return_value=(True, "#153746"))
        desktop.colors = {"text": "#112233", "solid": "#ddeeff"}
        desktop.fallback_reason, desktop.contrast = None, False
        desktop.root, desktop.search_panel = Mock(), None
        desktop.summoned = True
        desktop.surfaces = [surface(role) for role in ("dock", "island", "widget", "search")]
        desktop.defer = lambda action, *args: pending.put((action, args))
        desktop.layout = Mock()
        desktop.write_settings_runtime = Mock()
        receiver = desktop.settings_receiver()
        register = native.bind(native.user, "RegisterWindowMessageW", native.U, native.W.LPCWSTR)
        preset_message = register(quick_setup.PRESET_MESSAGE)
        changed_message = register(windows.SETTINGS_CHANGED)
        controller = SettingsController(SettingsStore(profile), safe=True, overlay_window=1)
        entered, release = Event(), Event()
        persist = controller.store.persist

        def blocked_save(edit):
            entered.set()
            if not release.wait(5):
                raise OSError("Test did not release the writer")
            return persist(edit)

        def post(_hwnd, code, request):
            receiver(preset_message, code, request)
            return True

        with (patch.object(controller.store, "persist", blocked_save),
              patch.object(quick_setup, "preset_receivers", return_value=[1]),
              patch.object(quick_setup, "post_preset", side_effect=post),
              patch("settings_qt.store.broadcast_settings_changed",
                    side_effect=lambda: receiver(changed_message, 0, 0))):
            try:
                controller.applyQuickPreset("frosted")
                check.assertTrue(entered.wait(2))
                check.assertIs(desktop.cfg, original)  # Callback only queued the work.
                drain()
                check.assertEqual(desktop.cfg["appearance"], "Light")
                check.assertEqual(desktop.cfg["dock_position"], "left")
                check.assertEqual(v09_settings.load(profile), original)
                check.assertEqual(controller.values, desktop.cfg)
                for item in desktop.surfaces:
                    item.style.assert_called_once()
                    item.redraw.assert_called_once_with()
                desktop.layout.assert_not_called()
            finally:
                release.set()

            controller._finish_presets(wait=True)
            drain()
            check.assertEqual(v09_settings.load(profile), desktop.cfg)
            for item in desktop.surfaces:
                item.style.assert_called_once()
                item.redraw.assert_called_once_with()

        # A slow save acknowledgement must not replace a more recent preview.
        receiver(preset_message, 3, 101)
        receiver(preset_message, 4, 102)
        receiver(changed_message, 0, 0)
        receiver(preset_message, 0, 101)
        drain()
        check.assertEqual(desktop.cfg["theme"], "Violet")
        receiver(preset_message, 0, 102)
        drain()
        check.assertEqual(desktop.cfg, v09_settings.load(profile))


if __name__ == "__main__":
    if sys.argv[1:] == ["--offscreen"]:
        exercise()
    else:
        unittest.main()
