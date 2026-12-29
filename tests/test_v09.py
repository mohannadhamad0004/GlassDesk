import json
from datetime import datetime
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import v08_settings
import v09_settings
import v09_taskbar as taskbar
from desktop_taskbar import TaskbarMixin
from v09_search_model import Result, results_for
from v09_taskbar import AUTOHIDE, ONLY, Bar, Lease


class ShellFixture:
    def __init__(self):
        self.flags = 0
        self.displays = {"primary": True, "secondary": False}

    def bars(self):
        return [Bar(display, i, 1, visible) for i, (display, visible) in enumerate(self.displays.items(), 1)]

    def state(self):
        return self.flags

    def set_state(self, flags):
        self.flags = flags

    def show(self, bar, visible):
        self.displays[bar.key] = visible


class TaskbarTests(unittest.TestCase):
    def test_idle_watchdog_sends_one_request_when_explorer_retains_a_different_rect(self):
        screen = (0, 0, 1920, 1080)
        dock = (0, 0, 1920, 999)
        shell = ShellFixture()
        shell.monitor_areas = Mock(return_value={"A": (screen, screen)})
        shell.requested_area = Mock(return_value=dock)
        shell.set_work_area = Mock()  # Successful call, same effective rcWork on the next poll.
        with TemporaryDirectory() as folder:
            lease = Lease(shell, Path(folder) / "journal.json")
            snapshot = lease.enter(ONLY, (310, 42))
            for _ in range(480):  # Two minutes at the production 250 ms poll interval.
                lease.update(snapshot)
            shell.set_work_area.assert_called_once_with(dock)
            shell.requested_area.return_value = screen
            lease.update(snapshot)
            self.assertEqual(shell.set_work_area.call_count, 1)
            shell.requested_area.return_value = dock
            lease.update(snapshot)
            self.assertEqual(shell.set_work_area.call_count, 2)
            lease.explorer_pid = 1234  # A replacement Explorer needs its own request.
            lease.update(snapshot)
            self.assertEqual(shell.set_work_area.call_count, 3)

    def test_a_strip_reclaimed_by_explorer_is_taken_back_without_flooding_apps(self):
        screen, reclaimed = (0, 0, 1920, 1080), (0, 0, 1920, 1032)
        now, work = [100.0], [reclaimed]
        shell = ShellFixture()
        shell.monitor_areas = lambda: {"A": (screen, work[0])}
        shell.requested_area = Mock(return_value=screen)
        shell.set_work_area = Mock(side_effect=lambda area: work.__setitem__(0, area))
        with TemporaryDirectory() as folder, patch.object(taskbar, "log_event"):
            lease = Lease(shell, Path(folder) / "journal.json", clock=lambda: now[0])
            snapshot = lease.enter(ONLY, (310, 42))
            self.assertEqual(work[0], screen)

            def run(seconds, fight=False):
                for _ in range(int(seconds * 4)):
                    now[0] += .25
                    if fight:
                        work[0] = reclaimed
                    lease.update(snapshot)

            run(5)
            self.assertEqual(shell.set_work_area.call_count, 1)
            work[0] = reclaimed  # Explorer finished restarting a little later.
            run(5)
            self.assertEqual((work[0], shell.set_work_area.call_count), (screen, 2))
            run(120)
            work[0] = reclaimed
            run(3)
            self.assertEqual((work[0], shell.set_work_area.call_count), (screen, 3))
            for _ in range(3):  # The Windows key pressed a few times in a row
                work[0] = reclaimed
                run(.25)
                self.assertEqual(work[0], screen)
                run(.5)
            before = shell.set_work_area.call_count
            run(120, fight=True)
            self.assertLessEqual(shell.set_work_area.call_count - before, 8)
            work[0] = screen
            run(90)
            before = shell.set_work_area.call_count
            for _ in range(60):  # Another program insisting on the strip, even though each request works
                work[0] = reclaimed
                run(.5)
            self.assertLessEqual(shell.set_work_area.call_count - before, 12)

    def test_native_work_area_writer_rechecks_the_correct_monitor_before_broadcast(self):
        import ctypes as C
        from ctypes import wintypes as W
        import v08_native as native

        for primary, screen in ((True, (0, 0, 1920, 1080)), (False, (-1600, 0, 0, 900))):
            with self.subTest(primary=primary):
                writer = object.__new__(taskbar.WindowsTaskbar)
                writer.n = Mock(Monitor=native.Monitor)
                desired = (*screen[:3], screen[3] - 80)
                current = screen
                explorer_override = False
                def monitor_info(_handle, pointer):
                    info = C.cast(pointer, C.POINTER(native.Monitor)).contents
                    info.monitor = W.RECT(*screen)
                    info.work = W.RECT(*(screen if primary else current))
                    info.flags = int(primary)
                    return True
                def spi(action, _, pointer, flags):
                    nonlocal current
                    rect = C.cast(pointer, C.POINTER(W.RECT)).contents
                    if action == 0x30:
                        self.assertTrue(primary)
                        rect.left, rect.top, rect.right, rect.bottom = current
                        self.assertEqual(flags, 0)
                    else:
                        self.assertEqual(action, 0x2F)
                        current = screen if explorer_override and flags == 2 else taskbar.rect_tuple(rect)
                    return True
                writer.n.get_monitor.side_effect = monitor_info
                writer.n.user.SystemParametersInfoW.side_effect = spi
                for area in (screen, desired, desired, desired):
                    writer.set_work_area(area)
                writes = [call for call in writer.n.user.SystemParametersInfoW.call_args_list
                          if call.args[0] == 0x2F]
                self.assertEqual([c.args[3] for c in writes], [2])
                self.assertEqual(current, desired)
                explorer_override, current = True, screen
                writer.n.user.SystemParametersInfoW.reset_mock()
                writer.set_work_area(desired)
                writes = [c for c in writer.n.user.SystemParametersInfoW.call_args_list
                          if c.args[0] == 0x2F]
                self.assertEqual([c.args[3] for c in writes], [2, 0])
                self.assertEqual(current, desired)

    def test_monitor_work_areas_follow_dock_then_restore_after_parent_exit(self):
        primary = (0, 0, 1920, 1080)
        second = (-1600, -300, 0, 600)
        areas = {"A": (primary, (8, 0, 1912, 1000)), "B": (second, (-1590, -300, 0, 550))}
        original = areas.copy()
        shell = ShellFixture()
        shell.flags = 3
        shell.monitor_areas = lambda: areas.copy()
        shell.requested_area = Mock(return_value=None)
        def set_area(area):
            device = "B" if area[0] < 0 else "A"
            areas[device] = (areas[device][0], area)
        shell.set_work_area = set_area
        with TemporaryDirectory() as folder:
            path = Path(folder) / "journal.json"
            lease = Lease(shell, path)
            snapshot = lease.enter(ONLY, (310, 42))
            self.assertEqual(shell.flags, 2)
            # Explorer restarted and restored edge activation while a dock owns the work area.
            shell.displays["primary"] = True
            shell.flags = 3
            lease.explorer_pid = 1234
            lease.update(snapshot)
            self.assertEqual(shell.flags, 2)
            self.assertFalse(any(shell.displays.values()))
            for desired in ((0, 0, 1920, 999), (-1600, -300, 0, 515), second):
                shell.requested_area.return_value = desired
                lease.update(snapshot)
                for screen, work in areas.values():
                    self.assertEqual(work, desired if screen[0] == desired[0] else screen)
            Lease(shell, path).restore()
            self.assertEqual(areas, original)
            self.assertEqual(shell.flags, 3)

    def test_watchdog_recovers_dock_reservation_and_explorer_state(self):
        with TemporaryDirectory() as folder:
            shell = ShellFixture()
            shell.owner = Mock(return_value=0)  # The dock exited before cleanup.
            file = Path(folder) / "journal.json"
            original = shell.displays.copy()
            lease = Lease(shell, file)
            # Simulate the on-disk journal left by a v3.2 AppBar owner.
            lease.enter(ONLY)
            record = json.loads(file.read_text())
            record["dock"] = [310, 42]
            file.write_text(json.dumps(record))
            shell.flags = 1
            self.assertEqual(shell.state(), 1)
            self.assertFalse(any(shell.displays.values()))
            with patch.object(taskbar, "appbar_message") as send:
                Lease(shell, file).restore()
                self.assertEqual(send.call_args.args[0], 1)
                self.assertEqual(send.call_args.args[1].hwnd, 310)
            self.assertEqual(shell.displays, original)
            self.assertEqual(shell.state(), 0)
            self.assertFalse(file.exists())

    def test_watchdog_waits_for_replacement_tray_and_restores_original_journal(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "journal.json"
            shell = ShellFixture()
            shell.flags = 3
            original = shell.displays.copy()
            handles = Mock()
            handles.lock.return_value = True

            def poll(_event, _timeout):
                if handles.wait.call_count == 1:
                    shell.displays.clear()
                elif handles.wait.call_count == 2:
                    shell.flags = 1
                    shell.displays.update(primary=True, secondary=True)
                else:
                    self.assertEqual(shell.flags, 0)
                    self.assertFalse(any(shell.displays.values()))
                    return 0  # Recovery shortcut or explicit restore signal.
                return 0x102

            handles.wait.side_effect = poll
            with (patch.object(taskbar, "journal_path", return_value=path),
                  patch.object(taskbar, "WindowsTaskbar", return_value=shell),
                  patch.object(taskbar, "SessionHandles", return_value=handles),
                  patch.object(taskbar, "Thread"), patch("sys.stdout", new_callable=StringIO) as output):
                self.assertEqual(taskbar.watchdog(ONLY), 0, output.getvalue())
            self.assertEqual(shell.displays, original)
            self.assertEqual(shell.flags, 3)
            self.assertFalse(path.exists())
            entries = [json.loads(line) for line in path.with_name("taskbar-v09-watchdog.log").read_text().splitlines()]
            self.assertTrue(all(datetime.fromisoformat(e["time"]).tzinfo for e in entries))
            self.assertEqual([e["event"].split(":")[0] for e in entries],
                             ["active", "waiting", "resumed", "stopping", "restored", "emergency"])

    def test_signin_retries_when_explorer_starts_later(self):
        shell = ShellFixture()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "lease.json"
            lease = Lease(shell, path)
            bars = shell.bars
            with patch.object(shell, "bars", return_value=[]):
                with self.assertRaises(taskbar.ExplorerUnavailable):
                    lease.enter(ONLY)
            self.assertFalse(path.exists())
            lease.enter(ONLY)
            self.assertFalse(any(bar.visible for bar in bars()))
            lease.restore()
            self.assertTrue(shell.displays["primary"])

    def test_destroyed_window_during_hide_is_retryable(self):
        windows = object.__new__(taskbar.WindowsTaskbar)
        old = Bar("Shell_TrayWnd", 123, 12, True)
        windows.owner = Mock(return_value=12)
        windows.kind = Mock(return_value=old.key)
        windows.shell_window = Mock(return_value=456)
        windows.visibility = Mock(return_value=False)
        windows.bars = Mock(return_value=[])
        with self.assertRaises(taskbar.ExplorerUnavailable):
            windows.show(old, False)
        windows.bars.return_value = [old]
        with self.assertRaisesRegex(OSError, "refused"):
            windows.show(old, False)

    def test_saved_mode_can_use_tray_recovery_when_hotkey_unavailable(self):
        app = Mock(cfg={"taskbar_mode": ONLY}, taskbar_allowed=True, emergency_registered=False,
                   tray_available=True)
        with patch.object(taskbar, "watchdog_running", return_value=False), patch.object(taskbar, "log_event"):
            self.assertTrue(TaskbarMixin.apply_taskbar(app))
        app.taskbar.start.assert_called_once_with(ONLY)

    def test_second_instance_keeps_shared_preference_and_explains_owner(self):
        app = Mock(cfg={"taskbar_mode": ONLY}, taskbar_allowed=True, emergency_registered=False)
        with (patch.object(taskbar, "watchdog_running", return_value=True), patch.object(taskbar, "log_event")):
            self.assertTrue(TaskbarMixin.apply_taskbar(app))
        TaskbarMixin.handle_taskbar_event(app, "busy:Another GlassDesk instance owns the taskbar.")
        self.assertTrue(all("Another GlassDesk instance" in c.args[0] for c in app.taskbar_notice.call_args_list))
        app.taskbar.start.assert_not_called()
        app.change.assert_not_called()

    def test_terminal_event_shows_cause_after_recovery(self):
        for event in ("error:Explorer refused visibility", "exit:Taskbar watchdog exited with code 7."):
            app = Mock(cfg={"taskbar_mode": ONLY})
            TaskbarMixin.handle_taskbar_event(app, event)
            app.taskbar.stop.assert_called_once_with()
            app.change.assert_called_once_with("taskbar_mode", taskbar.DEFAULT, apply=False)
            app.taskbar_notice.assert_called_once_with(event.partition(":")[2])

    def test_manager_logs_abrupt_exit_code_and_last_diagnostic(self):
        process = Mock(pid=42, stdout=StringIO("active\nnative failure\n"))
        process.wait.return_value = 7
        manager = taskbar.Manager()
        with (patch.object(taskbar.subprocess, "Popen", return_value=process),
              patch.object(taskbar, "Thread") as thread, patch.object(taskbar, "log_event") as log):
            manager.start(ONLY)
            thread.call_args.kwargs["target"]()
        self.assertEqual(manager.event(), "active")
        self.assertEqual(manager.event(), "exit:Taskbar watchdog exited with code 7. native failure")
        self.assertIsNone(manager.event())
        log.assert_any_call("exit", watchdog_pid=42, code=7, mode=ONLY)

    def test_parent_pipe_failure_still_restores_the_taskbar(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "journal.json"
            shell = ShellFixture()
            shell.flags = 3
            original = shell.displays.copy()
            with (patch.object(taskbar, "journal_path", return_value=path),
                  patch.object(taskbar, "WindowsTaskbar", return_value=shell),
                  patch.object(taskbar, "SessionHandles"),
                  patch.object(taskbar.os, "read", side_effect=BrokenPipeError("parent exited")),
                  patch("sys.stdin", Mock()), patch("sys.stdout", new_callable=StringIO) as output):
                self.assertEqual(taskbar.watchdog(ONLY), 0, output.getvalue())
            self.assertFalse(path.exists())
            self.assertEqual(shell.flags, 3)
            self.assertEqual(shell.displays, original)
            log = path.with_name("taskbar-v09-watchdog.log").read_text()
            self.assertIn("Parent pipe disconnected", log)
            self.assertIn('"restored"', log)

    def test_recovery_after_app_exit_and_monitor_changes(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "journal.json"
            shell = ShellFixture()
            lease = Lease(shell, file)
            snapshot = lease.enter(ONLY)
            self.assertEqual(shell.state(), 0)
            self.assertEqual(shell.displays, {"primary": False, "secondary": False})
            shell.displays.update(tertiary=True, primary=True)
            lease.update(snapshot)
            self.assertFalse(any(shell.displays.values()))
            Lease(shell, file).restore()
            self.assertEqual(shell.state(), 0)
            self.assertEqual(shell.displays, {"primary": True, "secondary": False, "tertiary": True})
            self.assertFalse(file.exists())

    def test_only_disables_edge_reveal_and_recovers_original_flags(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "journal.json"
            shell = ShellFixture()
            shell.flags = 3  # Auto-hide plus always-on-top.
            original = shell.displays.copy()
            Lease(shell, file).enter(ONLY)
            self.assertEqual(shell.state(), 2)
            self.assertFalse(any(shell.displays.values()))
            Lease(shell, file).restore()
            self.assertEqual(shell.state(), 3)
            self.assertEqual(shell.displays, original)
            self.assertFalse(file.exists())

    def test_auto_hide_and_failure_leave_recoverable_original_state(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "journal.json"
            shell = ShellFixture()
            lease = Lease(shell, file)
            lease.enter(AUTOHIDE)
            self.assertEqual(shell.state(), 1)
            self.assertTrue(shell.displays["primary"])
            with patch.object(shell, "set_state", side_effect=OSError("Explorer unavailable")):
                with self.assertRaises(OSError):
                    lease.restore()
            self.assertTrue(file.exists())
            lease.restore()
            self.assertEqual(shell.state(), 0)


class SearchTests(unittest.TestCase):
    def test_pins_win_duplicates_and_local_search_never_adds_web_without_opt_in(self):
        pins = [{"name": "Acme Editor", "path": r"C:\Acme.exe"}]
        apps = [Result("Acme Editor", r"C:\Acme.exe", "Desktop apps"),
                Result("Acme Camera", r"shell:AppsFolder\Company.App!Main", "Store apps")]
        files = [Result("Acme Plan", r"C:\Acme Plan.txt", "Files and folders")]
        rows = results_for("acme", pins, apps, files, (), False)
        self.assertEqual([row.category for row in rows], ["Pinned", "Store apps", "Files and folders"])
        rows = results_for("acme & reports", (), (), (), (), True)
        self.assertIn("acme+%26+reports", rows[0].target)
        self.assertFalse(rows[0].pinnable)
        self.assertEqual(results_for("example.org", (), (), (), (), False)[0].target, "https://example.org")
        self.assertEqual(results_for("https://user:pass@example.org", (), (), (), (), False), [])

    def test_v08_profile_migrates_read_only_without_enabling_taskbar_management(self):
        with TemporaryDirectory() as folder:
            old, new = (Path(folder) / name for name in ("settings-v08.json", "settings-v09.json"))
            legacy = {"version": 8, "dock_position": "right", "opacity": 84,
                      "shortcuts": [{"name": "Site", "path": "https://example.org"}]}
            original = json.dumps(legacy)
            old.write_text(original, encoding="utf-8")
            with patch.object(v08_settings, "path", return_value=old):
                values = v09_settings.load(new)
                self.assertEqual(values["version"], 9)
                for key in ("dock_position", "opacity", "shortcuts"):
                    self.assertEqual(legacy[key], values[key])
                self.assertEqual(values["taskbar_mode"], "Windows Default")
                self.assertFalse(values["search_web"])
                v09_settings.save(values, new)
                self.assertEqual(old.read_text(encoding="utf-8"), original)
                with self.assertRaises(ValueError):
                    v09_settings.save(values, old)
