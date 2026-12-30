"""Exercise the dock's Settings routes without displaying desktop windows."""

import importlib.util
import os
from pathlib import Path
from queue import SimpleQueue
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from settings_qt import windows
from settings_qt.store import SettingsStore
import v09_settings

if sys.platform == "win32":
    from v08 import Desktop, native
    from v08_dock import Dock


@unittest.skipUnless(sys.platform == "win32", "The dock and its Settings messages use Win32")
class DockPinsTests(unittest.TestCase):
    def setUp(self):
        self.profile = Path(self.enterContext(TemporaryDirectory())) / "profile.json"
        self.desktop = Desktop.__new__(Desktop)
        self.desktop.path = self.profile
        self.desktop.safe = True
        self.desktop.settings_process = None
        self.desktop.native_actions = SimpleQueue()
        self.desktop.recovery = native.Surface("Dock pins test", None,
                                               message_hook=self.desktop.settings_receiver())
        self.addCleanup(self.desktop.recovery.close)
        self.dock = Dock.__new__(Dock)
        self.dock.desktop = self.desktop

    def test_pin_menu_actions_pass_launch_flags_and_reuse_settings_process(self):
        dock, desktop = self.dock, self.desktop
        desktop.cfg = v09_settings.normalize({})
        desktop.app_windows = Mock(return_value=[])
        dock.root = Mock()
        dock.dismiss_previews = Mock()
        dock.popup = Mock()
        child = Mock(pid=1234, **{"poll.return_value": None})
        base = [sys.executable, "-m", "settings_qt", "--settings", str(self.profile),
                "--overlay-window", str(desktop.recovery.hwnd)]
        with (patch("v08_dock.tk.Menu") as menu,
              patch("v08_dock.shell.system_status", return_value=("Power", "Network")),
              patch("v08_dock.tk_body_font"),
              patch("v08.subprocess.Popen", return_value=child) as spawn,
              patch.object(windows, "focus_settings_window") as focus):
            for open_menu in (lambda: dock.context("Calendar", ("custom", "calendar.exe"), None),
                              dock.controls):
                menu.return_value.add_command.reset_mock()
                open_menu()
                actions = {call.kwargs["label"]: call.kwargs["command"]
                           for call in menu.return_value.add_command.call_args_list if "command" in call.kwargs}
                for label, review in (("Pin library…", False), ("Review similar pins…", True)):
                    with self.subTest(menu=open_menu.__name__, label=label):
                        desktop.settings_process = None
                        spawn.reset_mock()
                        focus.reset_mock()
                        actions[label]()
                        flags = ["--page", "dock", "--section", "pins"]
                        if review:
                            flags.append("--review")
                        spawn.assert_called_once_with(base + flags + ["--safe"], cwd=ROOT / "src",
                                                      creationflags=subprocess.CREATE_NO_WINDOW)
                        self.assertIsNone(windows.take_pin_navigation(desktop.recovery.hwnd))
                        actions[label]()
                        self.assertEqual(spawn.call_count, 1)
                        focus.assert_called_once_with(child.pid)
                        self.assertIs(windows.take_pin_navigation(desktop.recovery.hwnd), review)

    def test_store_change_reaches_dock_model_and_surface_layout(self):
        desktop, dock = self.desktop, self.dock
        desktop.edition = v09_settings
        desktop.cfg = v09_settings.normalize({"builtins": False, "dock": True, "dock_autohide": False})
        desktop.edition.save(desktop.cfg, self.profile)
        desktop.summoned = True
        desktop.resolved = {}
        desktop.windows_by_path = {}
        desktop.window_list = []
        desktop.island_controller = SimpleNamespace(fullscreen=False)
        desktop.search_panel = None
        desktop.area = desktop.dock_area = (0, 0, 1200, 800)
        desktop.scale = 1
        desktop.dock_controller = dock
        desktop.surfaces = []
        desktop.palette = Mock(return_value=(False, "", 1, 22, False))
        desktop.place_island = Mock()
        desktop.widgets = Mock(surfaces={})
        desktop.island = Mock(role="island", visible=False, card_pixels=None, position=(0, 0, 1, 1))
        desktop.place_recovery = Mock()
        desktop.write_settings_runtime = Mock()
        desktop.dock = dock.surface = Mock(role="dock", visible=False, card_pixels=None, position=(0, 0, 1, 1))
        dock.reveal = Mock()
        dock.update_icons = Mock()

        pin = {"name": "Calendar", "path": "https://example.org/calendar"}
        register = native.bind(native.user, "RegisterWindowMessageW", native.U, native.W.LPCWSTR)
        send = native.bind(native.user, "SendMessageW", native.W.LPARAM, native.P, native.U,
                           native.W.WPARAM, native.W.LPARAM)
        message = register(windows.SETTINGS_CHANGED)
        with patch("settings_qt.store.broadcast_settings_changed",
                   side_effect=lambda: send(desktop.recovery.hwnd, message, 0, 0)) as notify:
            SettingsStore(self.profile).change("shortcuts", [pin])
        notify.assert_called_once_with()
        self.assertEqual(desktop.entries(), [])
        reload_settings, args = desktop.native_actions.get_nowait()
        reload_settings(*args)
        self.assertIn(("Calendar", ("custom", pin["path"]), "C"), desktop.dock_items())
        dock.update_icons.assert_called_once_with(desktop.dock_items(), desktop.scale)
        dock.surface.place.assert_called_once()

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
    def test_cold_settings_review_and_warm_pin_manager_offscreen(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
               "QT_QPA_FONTDIR": str(Path(os.environ["WINDIR"]) / "Fonts")}
        result = subprocess.run(
            [sys.executable, __file__, "--exercise", "--settings", str(self.profile), "--overlay-window",
             str(self.desktop.recovery.hwnd), "--page", "dock", "--section", "pins", "--review"],
            capture_output=True, text=True, timeout=15, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")


def exercise_offscreen():
    from PySide6.QtCore import QObject, QTimer, qInstallMessageHandler
    from PySide6.QtTest import QTest
    from settings_qt import __main__ as settings_main
    qInstallMessageHandler(lambda kind, context, message: print(message, file=sys.stderr))

    test = unittest.TestCase()
    create_window = settings_main.create_window
    errors = []

    def wait_until(predicate):
        for _ in range(150):
            if predicate():
                return
            QTest.qWait(10)
        test.assertTrue(predicate())

    def create_and_check(app, *args, **kwargs):
        engine, window = create_window(app, *args, **kwargs)

        def check():
            try:
                def visible(name):
                    dialog = window.findChild(QObject, name)
                    return dialog is not None and dialog.property("visible")

                test.assertEqual(window.property("pageIndex"), 1)
                wait_until(lambda: visible("reviewPinsDialog"))
                windows.request_pin_navigation(kwargs["overlay_window"], review=False)
                wait_until(lambda: visible("pinManager") and not visible("reviewPinsDialog"))
                test.assertIsNone(windows.take_pin_navigation(kwargs["overlay_window"]))
            except Exception as error:
                errors.append(error)
            finally:
                app.quit()

        QTimer.singleShot(0, check)
        return engine, window

    with patch.object(settings_main, "create_window", side_effect=create_and_check):
        test.assertEqual(settings_main.main(), 0)
    qInstallMessageHandler(None)
    if errors:
        raise errors[0]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--exercise"]:
        del sys.argv[1]
        exercise_offscreen()
    else:
        unittest.main()
