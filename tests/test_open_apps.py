"""Open apps in the dock, closing their windows, and call controls."""

from pathlib import Path
from queue import SimpleQueue
import sys
from time import monotonic, sleep
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import call_controls
import v09_settings
import window_tracker
from window_tracker import Window

if sys.platform == "win32":
    import dock_items
    import v08_dock
    from test_dock_items import fixture

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DISCORD = r"C:\Users\Me\AppData\Local\Discord\app-1.0.9180\Discord.exe"
STEAM = r"C:\Program Files (x86)\Steam\bin\cef\cef.win7x64\steamwebhelper.exe"
HOST = r"C:\Windows\System32\ApplicationFrameHost.exe"


class ProgramTests(unittest.TestCase):
    def test_versioned_apps_and_steam_match_the_program_their_shortcut_starts(self):
        self.assertEqual(window_tracker.aliases(DISCORD)[-1], r"c:\users\me\appdata\local\discord\discord.exe")
        self.assertEqual(window_tracker.program(STEAM), r"c:\program files (x86)\steam\steam.exe")
        self.assertEqual(window_tracker.aliases(CHROME), [CHROME.casefold()])
        self.assertEqual(window_tracker.program(r"C:\app-store\Tool.exe"), r"c:\app-store\tool.exe")

    def test_settings_keep_a_choice_and_start_with_every_open_app(self):
        values = v09_settings.normalize({})
        self.assertEqual((values["dock_apps"], values["dock_count"], values["dock_previews"]),
                         ("Pinned and open", 12, True))
        saved = dict(dock_apps="Fixed number", dock_count=99, dock_previews=False)
        values = v09_settings.normalize(saved)
        self.assertEqual((values["dock_apps"], values["dock_count"], values["dock_previews"]),
                         ("Fixed number", 30, False))


@unittest.skipUnless(sys.platform == "win32", "Windows desktop")
class OpenAppTests(unittest.TestCase):
    def desktop(self, windows, mode="Pinned and open", pins=("Chrome",), **cfg):
        desktop, controller = fixture(shortcuts=[dict(name=name, path=CHROME if name == "Chrome" else rf"C:\Apps\{name}.exe")
                                                 for name in pins])
        controller.builtins = {}
        desktop.cfg.update(dock_apps=mode, builtins=False, **cfg)
        desktop.window_list = windows
        desktop.program_names = {DISCORD: "Discord"}

        def app_windows(target):
            if target.startswith("shell:AppsFolder\\"):
                return [w for w in desktop.window_list if "shell:AppsFolder\\" + w.app_id == target]
            return [w for w in desktop.window_list if window_tracker.key(target) in window_tracker.aliases(w.path)]

        desktop.app_windows = app_windows
        return desktop, controller

    def labels(self, desktop):
        return [item.label for item in dock_items.build_items(desktop) if item.kind in ("pin", "stack", "open", "page")]

    def test_open_apps_follow_the_pins_once_each_and_keep_their_place(self):
        windows = [Window(1, 1, CHROME, "Page"), Window(2, 2, DISCORD, "#general"), Window(3, 3, STEAM, "Steam"),
                   Window(4, 2, DISCORD, "Popout"), Window(5, 5, HOST, "Calculator", "Microsoft.Calc_8!App"),
                   Window(6, 6, HOST, "Unknown")]
        desktop, _ = self.desktop(windows)
        self.assertEqual(self.labels(desktop), ["Chrome", "Discord", "steamwebhelper", "Calculator"])
        self.assertTrue(dock_items.open_apps_changed(desktop))
        self.assertFalse(dock_items.open_apps_changed(desktop))
        desktop.window_list = windows[::-1]
        self.assertFalse(dock_items.open_apps_changed(desktop))
        desktop.window_list = windows[:1] + windows[2:3]
        self.assertTrue(dock_items.open_apps_changed(desktop))
        self.assertEqual(self.labels(desktop), ["Chrome", "steamwebhelper"])
        desktop.cfg["dock_apps"] = "Pinned only"
        self.assertEqual(self.labels(desktop), ["Chrome"])

    def test_an_open_app_inside_a_stack_gets_its_own_icon(self):
        desktop, _ = self.desktop([Window(2, 2, DISCORD, "#general")], dock_stacks=[
            dict(id="a", name="Chat", position=0, members=[r"C:\Users\Me\AppData\Local\Discord\Discord.exe"])])
        self.assertEqual(self.labels(desktop), ["Chat", "Chrome", "Discord"])

    def test_a_full_dock_shrinks_before_it_uses_an_arrow(self):
        windows = [Window(i, i, rf"C:\Open\App{i}.exe", "x") for i in range(1, 25)]
        desktop, controller = self.desktop(windows)
        desktop.area = (0, 0, 1200, 900)
        self.assertEqual(len(self.labels(desktop)), 25)
        size = controller.icon_size
        self.assertGreaterEqual(size, dock_items.SMALLEST_ICON)
        (width, _), _, _ = controller.geometry(dock_items.build_items(desktop))
        self.assertLessEqual(width, 1200)
        desktop.window_list = windows[:2]
        dock_items.build_items(desktop)
        self.assertGreater(controller.icon_size, size)
        desktop.window_list = [Window(i, i, rf"C:\Open\App{i}.exe", "x") for i in range(1, 90)]
        self.assertIn("Next page", self.labels(desktop))

    def test_fixed_number_keeps_the_rest_behind_the_arrow(self):
        windows = [Window(i, i, rf"C:\Open\App{i}.exe", "x") for i in range(1, 6)]
        desktop, _ = self.desktop(windows, "Fixed number", dock_count=4)
        self.assertEqual(self.labels(desktop), ["Chrome", "App1", "App2", "App3", "Next page"])
        desktop.dock_page = 1
        self.assertEqual(self.labels(desktop), ["App4", "App5", "Next page"])
        desktop.cfg["dock_count"] = 6
        desktop.dock_page = 0
        self.assertNotIn("Next page", self.labels(desktop))

    def test_preview_close_button_closes_only_its_own_window(self):
        windows = [Window(1, 1, CHROME, "One"), Window(2, 1, CHROME, "Two")]
        desktop, controller = self.desktop(windows)
        desktop.rescan_windows, desktop.calls = Mock(), None
        controller.windows, controller.preview_card = list(windows), 184
        controller.preview_title_y, controller.preview_title_height = 104, 21
        hits = []
        canvas = SimpleNamespace(width=384, height=133, icon=Mock(), plate=Mock(),
                                 hit=lambda *args, key=None: hits.append((args, key)))
        with patch.object(v08_dock, "paint_text"), patch.object(v08_dock, "paint_control_plate"):
            controller.paint_previews(SimpleNamespace(hover=None), canvas)
        action = next(args[4] for args, key in hits if key == ("close", 2))
        with patch.object(window_tracker, "close_window", return_value=True) as close:
            action()
            call, args = desktop.native_actions.get_nowait()
            call(*args)
        close.assert_called_once_with(windows[1])


class CallTests(unittest.TestCase):
    def test_button_names_from_the_calling_apps(self):
        for name, toggled, expected in (("Mute", False, False), ("Mute", True, True), ("Unmute", None, True),
                                        ("Mute, currently unmuted, Alt+A", None, False),
                                        ("Unmute my audio, Alt+A", None, True), ("Mute mic (Ctrl+Shift+M)", None, False),
                                        ("Mute all", None, None), ("Muted people", None, None), ("Mute @Sam", None, None)):
            self.assertIs(call_controls.is_muted(name, toggled), expected, name)
        for name in ("Disconnect", "Leave", "Leave, Alt+Q", "End", "End call", "Leave (Ctrl+Shift+H)"):
            self.assertTrue(call_controls.LEAVE.match(name), name)
        for name in ("Leave Server", "Leave group", "Send", "Friends", "End meeting for all"):
            self.assertFalse(call_controls.LEAVE.match(name), name)
        self.assertFalse(call_controls.CONFIRM.match("End meeting for all"))

    def calls(self):
        actions = SimpleQueue()
        calls = call_controls.Calls(lambda action, *args: actions.put((action, args)), Mock())

        def settle():
            end = monotonic() + 5
            while actions.empty() and monotonic() < end:
                sleep(.005)
            action, args = actions.get_nowait()
            action(*args)
        return calls, settle

    def test_discord_uses_its_own_button_and_stays_marked_while_muted(self):
        calls, settle = self.calls()
        window = Window(1, 1, DISCORD, "Voice")
        program = window_tracker.program(DISCORD)
        calls.update((frozenset({program}), False), [window])
        with patch.object(call_controls, "press_mute", return_value=True) as press, \
                patch.object(call_controls, "set_microphone_muted") as system:
            calls.set_muted(DISCORD, True)
            settle()
            press.assert_called_once_with(DISCORD, True)
            system.assert_not_called()
        calls.update((frozenset(), False), [window])
        self.assertTrue(calls.active(DISCORD) and calls.is_muted(DISCORD))
        with patch.object(call_controls, "press_leave", return_value=True):
            calls.leave(DISCORD)
            settle()
        self.assertFalse(calls.active(DISCORD))

    def test_other_apps_and_missing_buttons_use_the_windows_microphone(self):
        for path in (CHROME, DISCORD):
            calls, settle = self.calls()
            done = Mock()
            with patch.object(call_controls, "press_mute", return_value=None), \
                    patch.object(call_controls, "set_microphone_muted") as system:
                calls.set_muted(path, True, done)
                settle()
                self.assertTrue(calls.system_muted and calls.is_muted(path))
                calls.set_muted(path, False)
                settle()
                self.assertFalse(calls.is_muted(path))
                self.assertEqual([call.args for call in system.call_args_list], [(True,), (False,)])
            done.assert_called_once()

    def test_a_failed_change_never_claims_to_be_muted(self):
        calls, settle = self.calls()
        done = Mock()
        with patch.object(call_controls, "press_mute", return_value=None), \
                patch.object(call_controls, "set_microphone_muted", side_effect=OSError("none")):
            calls.set_muted(DISCORD, True, done)
            settle()
        self.assertFalse(calls.is_muted(DISCORD))
        done.assert_called_once_with(None)


if __name__ == "__main__":
    unittest.main()
