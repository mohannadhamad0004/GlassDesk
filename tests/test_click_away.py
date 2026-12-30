"""Clicking another window puts summoned overlays away."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

OWN, APP, DESKTOP = 10, 20, 30


@unittest.skipUnless(sys.platform == "win32", "Windows desktop")
class ClickAwayTests(unittest.TestCase):
    def setUp(self):
        import click_away
        self.held, self.clicked, self.under, self.front = False, False, OWN, OWN
        for name, value in (("buttons", lambda: (self.held, self.clicked)),
                            ("window_under_pointer", lambda: self.under),
                            ("foreground_window", lambda: self.front),
                            ("_root", lambda hwnd: hwnd), ("foreign", lambda hwnd: hwnd == APP)):
            patcher = patch.object(click_away, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.now = 0
        self.watch = click_away.ClickAway(lambda: self.now)

    def step(self, **state):
        self.clicked = False
        self.now += .025
        for key, value in state.items():
            setattr(self, key, value)
        return self.watch.poll()

    def click(self, start, end=None):
        self.assertFalse(self.step(under=start, held=True))
        return self.step(under=start if end is None else end, held=False)

    def test_only_a_click_on_another_program_hides(self):
        self.step()
        self.assertFalse(self.click(OWN))
        self.assertFalse(self.click(DESKTOP))
        self.assertFalse(self.step(under=APP))
        self.assertTrue(self.click(APP))

    def test_a_click_faster_than_the_poll_counts(self):
        self.step()
        self.assertTrue(self.step(under=APP, clicked=True))
        self.assertFalse(self.step(under=OWN, clicked=True))

    def test_files_can_be_dragged_from_another_window_to_glassdesk(self):
        self.step()
        self.assertFalse(self.click(APP, OWN))
        self.assertFalse(self.click(OWN, APP))
        self.assertFalse(self.step(under=OWN))

    def test_a_drag_does_not_hide_while_the_window_comes_forward(self):
        self.step()
        self.assertFalse(self.step(under=APP, held=True, front=APP))
        self.assertFalse(self.step(under=APP, held=True))
        self.assertFalse(self.step(under=OWN, held=False))

    def test_clicks_before_opening_do_not_count(self):
        self.under = APP
        self.assertFalse(self.step(clicked=True))
        self.watch.reset()
        self.assertFalse(self.step(held=True))
        self.assertFalse(self.step(held=False))

    def test_choosing_from_a_glassdesk_menu_over_another_window_does_not_count(self):
        self.step()
        self.now += 2  # The open menu held up the poll
        self.assertFalse(self.step(under=APP, clicked=True))
        self.assertTrue(self.step(under=APP, clicked=True))

    def test_a_window_brought_forward_under_the_pointer_counts_but_a_closed_one_does_not(self):
        self.step(under=OWN, front=30)
        # Closing a window from the dock brings the next one forward.
        self.assertFalse(self.step(front=APP))
        self.step(front=30)
        self.assertTrue(self.step(under=APP, front=APP))

    def test_the_desktop_hides_once_and_the_choice_is_respected(self):
        from desktop_hotkeys import HotkeyMixin
        desktop = SimpleNamespace(summoned=True, cfg=dict(on_demand=True, dismiss_on_click=True))
        desktop.toggle = Mock(side_effect=lambda: setattr(desktop, "summoned", False))
        poll = lambda: HotkeyMixin.poll_click_away(desktop)
        poll()
        self.under, self.clicked = APP, True
        poll()
        poll()
        desktop.toggle.assert_called_once_with()
        for change in (dict(dismiss_on_click=False), dict(dismiss_on_click=True, on_demand=False)):
            desktop.summoned, desktop.cfg = True, {**desktop.cfg, **change}
            poll()
            poll()
        desktop.toggle.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
