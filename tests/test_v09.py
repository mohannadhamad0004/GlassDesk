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
