"""Exercise the dock decorator and notification lifecycle without a desktop."""

from enum import Enum, auto
from pathlib import Path
from queue import SimpleQueue
import sys
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import app_catalog
import dock_badges
import dock_items
import window_tracker


class Access(Enum):
    ALLOWED = auto()
    DENIED = auto()


class Operation:
    def finish(self, value):
        self.value = value
        self.completed(self, None)

    def get_results(self):
        return self.value


class Listener:
    def __init__(self, access=Access.ALLOWED):
        self.access = access
        self.requests = []
        self.snapshots = []

    def request_access_async(self):
        operation = Operation()
        self.requests.append(operation)
        return operation

    def get_access_status(self):
        return self.access

    def get_notifications_async(self, _kind):
        operation = Operation()
        self.snapshots.append(operation)
        return operation

def notification(app_id):
    return SimpleNamespace(app_info=SimpleNamespace(app_user_model_id=app_id))


def pin(path):
    return dock_items.DockItem(path, "pin", path, ("custom", path), icon_path=path)


def app_path(app_id):
    return app_catalog.APP_PREFIX + app_id


class DockBadgeTests(unittest.TestCase):
    def setUp(self):
        self.queue = SimpleQueue()
        self.listener = Listener()
        self.decorate = dock_badges._BadgeDecorator(self.open_listener, app_executables=Mock(return_value={}))
        self.windows = {}
        self.timers = SimpleQueue()
        self.desktop = SimpleNamespace(running=True, defer=self.defer, app_windows=self.app_windows,
                                       root=SimpleNamespace(after=lambda delay, run: self.timers.put((delay, run))))
        self.rebuild = self.enterContext(patch.object(dock_items, "items_changed"))
        self.first = pin(app_path("Mail!App"))
        self.second = pin(app_path("Teams!App"))
        self.items = [self.first, self.second]

    def open_listener(self):
        return self.listener, Access.ALLOWED, "toast"

    def defer(self, callback, *args):
        self.queue.put((callback, args))

    def drain(self):
        while not self.queue.empty():
            callback, args = self.queue.get_nowait()
            callback(*args)

    def app_windows(self, target):
        return self.windows.get(target.casefold(), ())

    def request(self, access=Access.ALLOWED):
        self.decorate(self.items, self.desktop)
        self.drain()
        self.listener.requests[0].finish(access)
        self.drain()

    def snapshot(self, *app_ids):
        self.listener.snapshots[-1].finish([notification(app_id) for app_id in app_ids])
        self.drain()
        self.decorate(self.items, self.desktop)

    def poll(self):
        delay, callback = self.timers.get_nowait()
        self.assertEqual(delay, 15_000)
        callback()
        self.drain()

    def test_counts_are_per_app_and_dismissing_the_last_toast_hides_the_badge(self):
        self.request()
        self.snapshot("mail!app", "MAIL!APP", "Teams!App", "Other!App")
        self.assertEqual([item.badge for item in self.items], [2, 1])
        self.assertFalse(self.first.running)
        self.rebuild.assert_called_once_with()

        self.poll()
        self.snapshot("MAIL!APP", "Other!App")
        self.assertEqual([item.badge for item in self.items], [1, None])
        self.assertEqual(self.rebuild.call_count, 2)
        self.decorate(self.items, self.desktop)
        self.drain()
        self.assertEqual(len(self.listener.snapshots), 2)

    def test_unchanged_counts_do_not_invalidate_the_dock(self):
        self.request()
        self.snapshot("mail!app")
        self.poll()
        self.snapshot("MAIL!APP")
        self.rebuild.assert_called_once_with()

    def test_interactions_skip_an_inflight_snapshot_and_throttle_rapid_hover(self):
        timing = self.enterContext(patch.object(dock_badges, "monotonic", return_value=10))
        self.request()
        self.poll()
        self.decorate.notifications.refresh(interaction=True)
        self.assertEqual(len(self.listener.snapshots), 1)
        self.snapshot("mail!app")
        self.decorate.notifications.refresh(interaction=True)
        self.assertEqual(len(self.listener.snapshots), 1)
        timing.return_value = 11
        self.decorate.notifications.refresh(interaction=True)
        self.assertEqual(len(self.listener.snapshots), 2)
        self.snapshot()
        self.assertIsNone(self.first.badge)

    def test_denied_access_is_logged_once_and_leaves_running_detection_enabled(self):
        self.windows[self.first.icon_path.casefold()] = [SimpleNamespace(app_id="mail!app")]
        with self.assertLogs(dock_badges.LOG, level="INFO") as messages:
            self.request(Access.DENIED)
            self.decorate(self.items, self.desktop)
            self.drain()
        self.assertEqual(len(messages.output), 1)
        self.assertIn("DENIED", messages.output[0])
        self.assertEqual(len(self.listener.requests), 1)
        self.assertTrue(self.timers.empty())
        self.assertEqual(self.listener.snapshots, [])
        self.assertEqual((self.first.running, self.first.badge), (True, None))

    def test_revoked_access_clears_badges_on_the_next_poll(self):
        self.request()
        self.snapshot("mail!app")
        self.listener.access = Access.DENIED
        with self.assertLogs(dock_badges.LOG, level="INFO"):
            self.poll()
        self.decorate(self.items, self.desktop)
        self.assertIsNone(self.first.badge)
        self.assertTrue(self.timers.empty())
        self.assertEqual(len(self.listener.snapshots), 1)

    def test_completed_snapshot_from_worker_waits_for_ui_queue(self):
        self.request()
        worker = Thread(target=self.listener.snapshots[0].finish, args=([notification("mail!app")],))
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.rebuild.assert_not_called()
        self.drain()
        self.rebuild.assert_called_once_with()

    def test_running_and_badges_map_to_app_id_process_and_stack_members(self):
        executable = pin(r"C:\Apps\Work.exe")
        ambiguous = pin(r"C:\Apps\Shared.exe")
        linked = pin(r"C:\Apps\Mail.lnk")
        control = dock_items.DockItem("setup", "control", "Settings", ("setup", None))
        stack = dock_items.DockItem("stack", "stack", "Work", ("stack", "stack"), children=[linked])
        self.items.extend([executable, ambiguous, stack, control])
        self.decorate.shortcuts[linked.icon_path] = "mail!app"
        self.windows[self.first.icon_path.casefold()] = [SimpleNamespace(app_id="mail!app")]
        self.windows[executable.icon_path.casefold()] = [SimpleNamespace(app_id="Work!App")]
        self.windows[ambiguous.icon_path.casefold()] = [SimpleNamespace(app_id="First!App"),
                                                        SimpleNamespace(app_id="Work!App")]
        self.request()
        self.snapshot("Mail!App", "Work!App", "Work!App")
        self.assertEqual((self.first.running, self.first.badge), (True, 1))
        self.assertEqual((self.second.running, self.second.badge), (False, None))
        self.assertEqual((executable.running, executable.badge), (True, 2))
        self.assertEqual((ambiguous.running, ambiguous.badge), (True, None))
        self.assertEqual((linked.running, linked.badge), (True, 1))
        self.assertEqual((stack.running, stack.badge), (False, None))
        self.assertEqual((control.running, control.badge), (False, None))

    def test_package_family_pin_counts_its_apps_without_changing_exact_app_counts(self):
        family = pin(app_path("Mail"))
        self.items.append(family)
        self.desktop.windows_by_app = {"mail!other": [SimpleNamespace(app_id="mail!other")]}
        self.request()
        self.snapshot("Mail!App", "Mail!Other", "Mail!Other")
        self.assertEqual([item.badge for item in self.items], [1, None, 3])
        self.assertEqual([item.running for item in self.items], [False, False, True])

    def test_start_app_falls_back_to_cached_executable_path_and_keeps_packaged_aumid_match(self):
        chrome = pin(app_path("Chrome"))
        unavailable = pin(app_path("Unresolved"))
        image = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        self.items = [chrome, self.first, unavailable]
        self.decorate.app_executables.return_value = {chrome.icon_path: image}
        self.windows[self.first.icon_path.casefold()] = [SimpleNamespace(app_id="mail!app")]
        wrong_image = r"C:\Apps\chrome.exe"
        running_image = image.upper()
        self.windows[window_tracker.key(wrong_image)] = [window_tracker.Window(11, 21, wrong_image, "Other Chrome")]
        self.windows[window_tracker.key(running_image)] = [
            window_tracker.Window(12, 22, running_image, "Chrome")]

        worker = Mock()
        with patch.object(dock_badges, "Thread", return_value=worker) as thread:
            self.request()
            self.decorate(self.items, self.desktop)
        worker.start.assert_called_once_with()
        self.assertFalse(chrome.running)
        self.assertTrue(self.first.running)
        thread.call_args.kwargs["target"]()
        self.rebuild.assert_not_called()
        self.drain()
        self.rebuild.assert_called_once_with()

        self.snapshot("Chrome", "Mail!App")
        self.assertEqual([item.running for item in self.items], [True, True, False])
        self.assertEqual([item.badge for item in self.items], [1, 1, None])
        del self.windows[window_tracker.key(running_image)]
        self.decorate(self.items, self.desktop)
        self.assertEqual([item.running for item in self.items], [False, True, False])
        self.decorate.app_executables.assert_called_once_with(
            (chrome.icon_path, self.first.icon_path, unavailable.icon_path))

    def test_app_resolver_uses_shell_target_package_manifest_or_shortcut_identity(self):
        chrome, mail, linked, missing = map(app_path, ("Chrome", "Mail!App", "Linked", "Missing"))
        chrome_path = r"C:\Program Files\Chrome\chrome.exe"
        mail_path = r"C:\Program Files\WindowsApps\Mail\mail.exe"
        linked_path = r"C:\Apps\linked.exe"
        shortcut = r"C:\Start\Work.lnk"
        with (patch.object(dock_badges.sys, "platform", "win32"),
              patch.object(dock_badges, "_shell_strings",
                           return_value={chrome: chrome_path, linked: "linked.exe"}) as shell,
              patch.object(dock_badges, "_package_executables",
                           return_value={"mail!app": mail_path}) as packages,
              patch.object(app_catalog, "discover", return_value=[{"path": shortcut}]),
              patch.object(dock_badges, "_shortcut_app_ids", return_value={shortcut: "linked"}),
              patch.object(window_tracker, "resolve_shortcuts", return_value={shortcut: linked_path})):
            self.assertEqual(dock_badges._app_executables((chrome, mail, linked, missing)),
                             {chrome: chrome_path, mail: mail_path, linked: linked_path})
        shell.assert_called_once_with((chrome, mail, linked, missing),
                                      "b9b4b3fc-2b51-4a42-b5d8-324146afcf25", 2)
        packages.assert_called_once_with({"mail!app"})

    def test_hover_queues_a_refresh_once_per_changed_button(self):
        timing = self.enterContext(patch.object(dock_badges, "monotonic", return_value=10))
        self.desktop.dock_controller = SimpleNamespace(surface=SimpleNamespace(hover=None))
        self.request()
        self.snapshot("mail!app")
        timing.return_value = 11
        self.desktop.dock_controller.surface.hover = self.first.id
        self.decorate(self.items, self.desktop)
        self.decorate(self.items, self.desktop)
        self.assertEqual(self.queue.qsize(), 1)
        self.drain()
        self.assertEqual(len(self.listener.snapshots), 2)

    def test_dock_show_hook_requests_a_refresh_after_access_is_granted(self):
        show = self.enterContext(patch.object(dock_badges, "_watch_dock_open"))
        timing = self.enterContext(patch.object(dock_badges, "monotonic", return_value=10))
        self.request()
        self.snapshot("mail!app")
        desktop, refresh = show.call_args.args
        timing.return_value = 11
        desktop.defer(refresh, True)
        self.drain()
        self.assertEqual(len(self.listener.snapshots), 2)

    def test_extension_load_continues_after_a_failed_registration(self):
        badges = Mock()
        power = Mock()
        loader = dock_items.load_extensions
        loader.cache_clear()
        self.addCleanup(loader.cache_clear)
        with (patch.object(dock_items, "import_module", side_effect=[
                ImportError("missing test extension"), badges, power]) as importer,
              self.assertLogs(dock_items.__name__, level="ERROR")):
            loader()
            loader()
        self.assertEqual([call.args for call in importer.call_args_list],
                         [("dock_stacks",), ("dock_badges",), ("dock_power",)])
        badges.register.assert_called_once_with()
        power.register.assert_called_once_with()

    @unittest.skipUnless(sys.platform == "win32", "Desktop startup registers on Windows")
    def test_registration_uses_the_dock_model_and_is_idempotent(self):
        self.desktop.cfg = dict(builtins=False, dock_position="bottom", shortcuts=[
            dict(name="Mail", path=self.first.icon_path)])
        self.desktop.area = (0, 0, 1600, 900)
        self.desktop.scale = 1
        with patch.object(dock_items, "_decorators", []), patch.object(dock_badges, "_decorate", self.decorate):
            dock_badges.register()
            dock_badges.register()
            self.assertEqual(dock_items._decorators, [self.decorate])
            self.request()
            self.snapshot("mail!app")
            self.assertEqual(dock_items.build_items(self.desktop)[0].badge, 1)


def write_evidence():
    from test_dock_items import drain, fixture, render, theme

    output = ROOT / "docs" / "evidence" / "D2"
    output.mkdir(parents=True, exist_ok=True)
    aumids = ("Demo.Mail!App", "Demo.Teams!App", "Demo.Chat!App")
    pins = [dict(name=name, path=app_path(app_id)) for name, app_id in zip(("Mail", "Teams", "Chat"), aumids)]
    desktop, controller = fixture(shortcuts=pins, search=False)
    desktop.root = SimpleNamespace(after=Mock())
    desktop.cfg["builtins"] = False
    desktop.app_windows = lambda path: [SimpleNamespace(app_id=aumids[0])] if path == pins[0]["path"] else []
    listener = Listener()
    decorator = dock_badges._BadgeDecorator(lambda: (listener, Access.ALLOWED, "toast"),
                                           app_executables=lambda _: {})
    with patch.object(dock_items, "_decorators", []):
        dock_items.register_decorator(decorator)
        desktop.build_dock_items()
        drain(desktop)
        listener.requests[0].finish(Access.ALLOWED)
        drain(desktop)
        listener.snapshots[0].finish([notification(aumids[0])] * 3 + [notification(aumids[1])] * 105)
        drain(desktop)
        for mode, backdrop in (("Light", 224), ("Dark", 32)):
            with patch.object(theme, "_appearance", mode):
                for scale in (1, 1.5, 2):
                    desktop.scale = controller.surface.scale = scale
                    render(controller, scale, backdrop).save(output / f"dock-badges-{mode.lower()}-{scale:g}x.png")


if __name__ == "__main__":
    if sys.argv[1:] == ["--write-evidence"]:
        write_evidence()
    else:
        unittest.main()
