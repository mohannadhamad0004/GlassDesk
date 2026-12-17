from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows dock")
class PowerTests(unittest.TestCase):
    def test_optional_control_occupies_a_reserved_slot_on_every_page(self):
        import dock_items
        import v09_settings
        from test_dock_items import fixture
        desktop, _ = fixture(shortcuts=[{"name": str(i), "path": f"{i}.exe"} for i in range(24)])
        self.assertFalse(v09_settings.normalize({})["dock_power"])
        self.assertFalse(any(i.kind == "power" for i in dock_items.build_items(desktop)))
        desktop.cfg["dock_power"] = True
        for page in (0, 1):
            desktop.dock_page = page
            items = dock_items.build_items(desktop)
            self.assertEqual([i.id for i in items[-3:]], ["control:power", "control:search", "control:settings"])
            self.assertLessEqual(len(items), 13)

    def test_cancel_never_dispatches_a_power_action(self):
        from dock_power import PowerMenu
        for action in ("Restart", "Shut down"):
            menu = PowerMenu.__new__(PowerMenu)
            menu.close, menu.dock = Mock(), Mock()
            menu.dock.power_menu = menu
            with patch("dock_power.messagebox.askyesno", return_value=False) as ask:
                menu.choose(action)
            self.assertEqual(ask.call_args.kwargs["default"], "no")
            menu.dock.worker.submit.assert_not_called()

    def test_shutdown_and_restart_allow_unsaved_work_prompts(self):
        import dock_power
        with patch.object(dock_power.subprocess, "run") as run:
            for action, flags in (("Restart", ["/r", "/t", "0"]), ("Shut down", ["/s", "/t", "0"]),
                                  ("Sign out", ["/l"])):
                dock_power.execute(action)
                args = run.call_args.args[0]
                self.assertEqual(Path(args[0]).name, "shutdown.exe")
                self.assertEqual(args[1:], flags)
