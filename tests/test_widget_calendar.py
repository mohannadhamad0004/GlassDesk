from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class CalendarWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        self.surface = SimpleNamespace(visible=True, hits=[], pressed=None, redraw=Mock())
        with patch.object(widgets.native, "Surface", return_value=self.surface):
            self.widget = widgets.Widgets(SimpleNamespace(
                cfg={"week_sunday": False, "animation_speed": 100}, root=Mock(), defer=Mock(),
            ))
        self.canvas = Mock(width=268, height=218)
        self.now = datetime(2026, 12, 3)

    def draw(self, frame_time=0):
        with patch.object(self.module, "monotonic", return_value=frame_time), \
                patch.object(self.module, "_widget_text") as draw:
            self.widget.calendar(self.surface, self.canvas, self.now)
        return draw.call_args_list

    def test_both_week_starts_fill_six_weeks_across_year_boundaries(self):
        for sunday, first, december_1, last in (
            (False, (2026, 11, 30), 1, (2027, 1, 10)),
            (True, (2026, 11, 29), 2, (2027, 1, 9)),
        ):
            with self.subTest(sunday=sunday):
                cells = self.module.calendar_grid(2026, 12, sunday)
                self.assertEqual(len(cells), 42)
                self.assertEqual(cells[0], first)
                self.assertEqual(cells[december_1], (2026, 12, 1))
                self.assertEqual(cells[-1], last)
                days = [datetime(*date).toordinal() for date in cells]
                self.assertEqual(days, list(range(days[0], days[0] + 42)))

        february = self.module.calendar_grid(2021, 2, False)
        self.assertEqual(february[27:29], [(2021, 2, 28), (2021, 3, 1)])
        self.assertEqual(february[-1], (2021, 3, 14))

    def test_title_caption_body_and_adjacent_dates_use_tokens(self):
        for sunday, weekdays in ((False, "MTWTFSS"), (True, "SMTWTFS")):
            with self.subTest(sunday=sunday):
                self.widget.desktop.cfg["week_sunday"] = sunday
                title, _, _, *content = self.draw()
                self.assertEqual(title.args[1][:2], (16, 16))
                self.assertEqual(title.args[2:], ("December 2026", 15, 600, "text_primary"))
                captions, dates = content[:7], content[7:]
                self.assertEqual("".join(call.args[2] for call in captions), weekdays)
                self.assertTrue(all(call.args[3:] == (11, 500, "text_secondary") for call in captions))
                self.assertEqual(len(dates), 42)
                self.assertTrue(all(call.kwargs["tabular"] and call.kwargs["center"] for call in dates))
                self.assertEqual(dates[0].args[3:], (13, 400, "text_primary"))
                self.assertEqual(dates[-1].args[3:], (13, 400, "label"))

    def test_only_today_gets_the_accent_circle_in_the_displayed_month(self):
        dates = self.draw()[10:]
        today, = [call for call in dates if call.kwargs["ink"]]
        self.assertEqual(today.args[2], "3")
        x, y, w, h = today.args[1]
        self.canvas.plate.assert_called_once()
        left, top, width, height, color, radius, alpha = self.canvas.plate.call_args.args
        self.assertEqual((width, height), (2 * radius, 2 * radius))
        self.assertEqual((color, alpha), self.module._ink("accent"))
        self.assertAlmostEqual(left + radius, x + w / 2)
        self.assertAlmostEqual(top + radius, y + h / 2)

        self.canvas.plate.reset_mock()
        self.widget.calendar_month = (2027, 1)
        self.draw()
        self.canvas.plate.assert_not_called()

    def test_chevrons_use_fluent_icons_and_keep_the_hit_box_during_motion(self):
        initial = self.draw()[1:3]
        self.assertEqual([call.args[2] for call in initial], ["\ue76b", "\ue76c"])
        self.assertTrue(all(call.kwargs["icon"] for call in initial))
        x, y, w, h = self.canvas.hit.call_args_list[1].args[:4]
        self.surface.hits = [(x, y, x + w, y + h, None, None, 1)]
        self.surface.pressed = (x, y, x + w, y + h, 1)
        with patch.object(self.module, "monotonic", return_value=0):
            self.widget.calendar_pointer("down", self.surface, x + 1, y + 1)
            self.widget.desktop.root.after.assert_not_called()
            self.widget.desktop.defer.assert_called_once_with(self.widget.start_month_animation)
            start_frame = self.widget.desktop.defer.call_args.args[0]
            start_frame()
            start_frame()
            self.widget.desktop.root.after.assert_called_once()
        self.widget.desktop.defer.reset_mock()
        self.canvas.hit.reset_mock()
        pressed = self.draw(0.120)[2]
        self.assertEqual(pressed.args[1][1], y - 2)
        self.assertAlmostEqual(pressed.args[3], 16 * 0.98)
        self.assertEqual(self.canvas.hit.call_args_list[1].args[:4], (x, y, w, h))
        self.canvas.hit.call_args_list[1].args[4]()
        self.widget.desktop.defer.assert_called_once_with(self.widget.shift, 1)

    def test_month_easing_endpoints_and_speed_scaling(self):
        sample = self.module.month_progress
        self.assertEqual(sample(0, -0.01, 100), 0)
        self.assertEqual(sample(0, 0, 100), 0)
        self.assertEqual(sample(0, 0.180, 100), 1)
        self.assertEqual(sample(0, 0.090, 200), 1)
        self.assertEqual(sample(0, 0, 0), 1)
        halfway = sample(0, 0.090, 100)
        self.assertAlmostEqual(halfway, 0.8778, places=3)
        self.assertAlmostEqual(halfway, sample(0, 0.180, 50))

    def test_month_shift_slides_both_grids_and_stops_at_the_target(self):
        self.widget.calendar_month = (2026, 12)
        self.widget.selected_day = 12
        with patch.object(self.module, "monotonic", return_value=0):
            self.widget.shift(1)
        self.assertEqual(self.widget.calendar_month, (2027, 1))
        self.assertEqual(self.widget.selected_day, 0)
        self.widget.desktop.root.after.assert_called_once()
        with patch.object(self.module, "_calendar_clip"), patch.object(self.widget, "calendar_days") as draw:
            self.draw(0.090)
        outgoing, incoming = draw.call_args_list
        self.assertEqual(outgoing.args[2], (2026, 12))
        self.assertEqual(incoming.args[2], (2027, 1))
        self.assertLess(outgoing.args[-1], 0)
        self.assertGreater(incoming.args[-1], 0)
        self.assertAlmostEqual(incoming.args[-1] - outgoing.args[-1], 268 - 2 * 16)
        with patch.object(self.module, "monotonic", return_value=0.180):
            self.widget.animate_month()
        self.assertIsNone(self.widget.month_slide)
        self.assertIsNone(self.widget.month_timer)

    def test_no_timer_with_animations_disabled(self):
        self.widget.desktop.cfg["animation_speed"] = 0
        self.widget.calendar_month = (2027, 1)
        self.widget.shift(-1)
        self.assertEqual(self.widget.calendar_month, (2026, 12))
        self.assertIsNone(self.widget.month_slide)
        self.widget.desktop.root.after.assert_not_called()
