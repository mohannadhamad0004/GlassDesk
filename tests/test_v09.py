import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import v08_settings
import v09_settings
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
    def test_recovery_after_app_exit_and_monitor_changes(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "journal.json"
            shell = ShellFixture()
            lease = Lease(shell, file)
            snapshot = lease.enter(ONLY)
            self.assertEqual(shell.state(), 1)
            self.assertEqual(shell.displays, {"primary": False, "secondary": False})
            shell.displays.update(tertiary=True, primary=True)
            lease.update(snapshot)
            self.assertFalse(any(shell.displays.values()))
            Lease(shell, file).restore()
            self.assertEqual(shell.state(), 0)
            self.assertEqual(shell.displays, {"primary": True, "secondary": False, "tertiary": True})
            self.assertFalse(file.exists())

    def test_auto_hide_and_failure_leave_recoverable_original_state(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "journal.json"
            shell = ShellFixture()
            lease = Lease(shell, file)
            lease.enter(AUTOHIDE)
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
