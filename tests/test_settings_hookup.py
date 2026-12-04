"""Exercise the Settings process boundary without showing desktop windows."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from settings_qt import windows
from settings_qt.store import SettingsStore
import v08_settings
import v09_settings
import v09_taskbar


class LegacySettingsHookupTests(unittest.TestCase):
    def test_qt_updates_standard_v08_profile_without_upgrading_it(self):
        with TemporaryDirectory() as folder:
            profile = Path(folder) / "settings-v08.json"
            v08_settings.save(v08_settings.normalize({}), profile)
            with patch.object(v08_settings, "path", return_value=profile), \
                    patch("settings_qt.store.broadcast_settings_changed") as notify:
                store = SettingsStore(profile)
                store.change("tint", "#123456")
            notify.assert_called_once_with()
            self.assertEqual(v08_settings.read(profile)["version"], 8)
            self.assertEqual(v08_settings.load(profile)["tint"], "#123456")


@unittest.skipUnless(sys.platform == "win32", "Settings hookup uses Win32 messages")
class SettingsHookupTests(unittest.TestCase):
    def setUp(self):
        from v08 import Desktop, native

        folder = self.enterContext(TemporaryDirectory())
        self.profile = Path(folder) / "settings-v09.json"
        self.runtime = self.profile.with_suffix(".runtime.json")
        v09_settings.save(v09_settings.normalize({"win_tap": False}), self.profile)
        root = tk.Tk()
        root.withdraw()
        self.root = root
        self.enterContext(patch.object(root, "after"))
        self.layout = self.enterContext(patch.object(Desktop, "layout", autospec=True))
        self.enterContext(patch.object(native.Surface, "add_tray"))
        self.enterContext(patch("v08.hotkeys.Hotkeys.start"))
        self.enterContext(patch("v08.native.fullscreen_on", return_value=True))

        # Keep the real HWND and registered messages. Route this one shared-profile
        # broadcast to the fixture so that other running desktops are unaffected.
        self.register = native.bind(native.user, "RegisterWindowMessageW", native.U, native.W.LPCWSTR)
        self.post = native.bind(native.user, "PostMessageW", native.BOOL, native.P, native.U,
                                native.W.WPARAM, native.W.LPARAM)
        self.real_bind = native.bind
        self.collision = False
        self.enterContext(patch.object(native, "bind", side_effect=self.bind_without_global_hotkeys))
        self.desktop = Desktop(root, self.profile, edition=v09_settings)
        self.addCleanup(self.desktop.close)
        self.layout.reset_mock()

    def bind_without_global_hotkeys(self, dll, name, result, *args):
        if name == "RegisterHotKey":
            return lambda hwnd, identifier, mods, code: identifier != 2 or not self.collision
        if name == "UnregisterHotKey":
            return lambda hwnd, identifier: True
        return self.real_bind(dll, name, result, *args)

    def notify_desktop(self):
        return self.post(self.desktop.recovery.hwnd, self.register(windows.SETTINGS_CHANGED), 0, 0)

    def read_runtime(self):
        return json.loads(self.runtime.read_text(encoding="utf-8"))

    def test_store_edit_is_deferred_and_applies_live(self):
        desktop = self.desktop
        store = SettingsStore(self.profile)
        key = "Ctrl+Alt+K"
        self.assertEqual(self.read_runtime(), {
            "search_hotkey": "Ctrl+Alt+F", "search_hotkey_collision": False,
        })
        self.collision = True
        with patch("settings_qt.store.broadcast_settings_changed", side_effect=self.notify_desktop), \
                patch.object(desktop, "select_display", wraps=desktop.select_display) as select, \
                patch.object(desktop, "apply_taskbar", return_value=True) as taskbar:
            store.update(lambda current: {**current, "tint": "#123456", "search_hotkey": key,
                                          "monitor": "Primary", "taskbar_mode": v09_taskbar.AUTOHIDE,
                                          "suppress_fullscreen": True})
            self.root.update()
            self.assertEqual(desktop.cfg["tint"], "")
            self.layout.assert_not_called()
            desktop.poll_hotkeys()
            self.assertEqual(desktop.cfg["tint"], "#123456")
            self.assertEqual(desktop.cfg["monitor"], "Primary")
            select.assert_called_once_with()
            taskbar.assert_called_once_with()
            self.assertTrue(desktop.island_controller.fullscreen)
        self.assertEqual(desktop.palette()[1], "#123456")
        self.assertTrue(store.search_hotkey_collision())
        self.assertEqual(self.read_runtime(), {
            "search_hotkey": key, "search_hotkey_collision": True,
        })
        desktop.reset_appearance()
        self.assertEqual(desktop.cfg["tint"], "")
        self.assertEqual(v09_settings.load(self.profile)["tint"], "")
        self.assertEqual(self.read_runtime()["search_hotkey"], key)
        self.collision = False
        with patch("settings_qt.store.broadcast_settings_changed", side_effect=self.notify_desktop):
            store.change("search_hotkey", "Ctrl+Alt+F")
        self.root.update()
        desktop.poll_hotkeys()
        self.assertFalse(store.search_hotkey_collision())

    def test_recovery_actions_defer_toggle_and_exit(self):
        desktop = self.desktop
        original = desktop.summoned
        action = self.register(windows.SETTINGS_ACTION)
        self.assertTrue(self.post(desktop.recovery.hwnd, action, windows.TOGGLE_OVERLAYS, 1))
        self.assertTrue(self.post(desktop.recovery.hwnd, action, 99, 0))
        self.root.update()
        self.assertTrue(desktop.native_actions.empty())
        self.assertTrue(windows.overlay_action(desktop.recovery.hwnd, windows.TOGGLE_OVERLAYS))
        self.root.update()
        self.assertEqual(desktop.summoned, original)
        desktop.poll_hotkeys()
        self.assertEqual(desktop.summoned, not original)

        self.assertTrue(windows.overlay_action(desktop.recovery.hwnd, windows.EXIT_GLASSDESK))
        self.root.update()
        self.assertTrue(desktop.running)
        desktop.poll_hotkeys()
        self.assertFalse(desktop.running)
        self.assertFalse(self.runtime.exists())

    def test_restore_shortcut_defers_taskbar_recovery(self):
        desktop = self.desktop
        v09_settings.save({**desktop.cfg, "taskbar_mode": v09_taskbar.AUTOHIDE}, self.profile)
        desktop.cfg = v09_settings.load(self.profile)
        with patch.object(v09_taskbar, "restore_now") as restore:
            self.assertTrue(self.post(desktop.recovery.hwnd, 0x0312, 3, 0))  # WM_HOTKEY
            self.root.update()
            restore.assert_not_called()
            desktop.poll_hotkeys()
            restore.assert_called_once_with()
        self.assertEqual(v09_settings.load(self.profile)["taskbar_mode"], v09_taskbar.DEFAULT)

    def test_single_instance_focuses_running_child_and_relaunches_after_exit(self):
        desktop = self.desktop
        desktop.safe = True
        child = Mock(pid=1234, **{"poll.return_value": None})
        with patch("v08.subprocess.Popen", return_value=child) as spawn, \
                patch.object(windows, "focus_settings_window") as focus:
            desktop.open_settings()
            desktop.open_settings()
            spawn.assert_called_once_with(
                [sys.executable, "-m", "settings_qt", "--settings", str(self.profile.resolve()),
                 "--overlay-window", str(desktop.recovery.hwnd), "--safe"],
                cwd=ROOT / "src", creationflags=subprocess.CREATE_NO_WINDOW)
            focus.assert_called_once_with(child.pid)

            child.poll.return_value = 0
            desktop.open_settings()
            self.assertEqual(spawn.call_count, 2)
            focus.assert_called_once()

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
    def test_settings_process_exits_when_recovery_window_closes(self):
        desktop = self.desktop
        offscreen = {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
                     "QT_QPA_FONTDIR": str(Path(os.environ["WINDIR"]) / "Fonts")}
        with patch.dict(os.environ, offscreen):
            desktop.open_settings()
        child = desktop.settings_process
        try:
            self.assertIsNone(child.poll())
            desktop.open_settings()
            self.assertIs(desktop.settings_process, child)
            desktop.close()
            self.assertEqual(child.wait(timeout=8), 0)
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=3)
