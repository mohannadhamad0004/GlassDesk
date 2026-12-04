from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class DateWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        self.widgets = widgets.Widgets.__new__(widgets.Widgets)
        self.cfg = dict(date_format="full", week_sunday=False, widgets_locked=True,
                        clock_seconds=True)
        self.widgets.desktop = SimpleNamespace(cfg=self.cfg, background=Mock())
        self.canvas = SimpleNamespace(width=212, height=104)
        self.now = datetime(2026, 9, 6, 23, 59)

    def paint_date(self, canvas):
        with patch.object(self.module, "datetime") as time, patch.object(self.module, "_widget_text") as draw:
            time.now.return_value = self.now
            self.widgets.paint("Date", None, canvas)
        return draw.call_args_list

    def test_formats_use_the_shared_calendar_glyph_and_token_typography(self):
        for fmt, detail in (("full", "September 2026"), ("short", "Sep 2026"), ("iso", "2026-09-06")):
            with self.subTest(fmt=fmt):
                self.cfg["date_format"] = fmt
                icon, weekday, day, body = self.paint_date(self.canvas)
                self.assertEqual(icon.args[2], "\ue787")
                self.assertTrue(icon.kwargs["icon"])
                self.assertEqual(weekday.args[2:], ("SUNDAY", 11, 500, "text_secondary"))
                self.assertEqual(day.args[2:], ("06", 40, 300, "text_primary"))
                self.assertTrue(day.kwargs["tabular"])
                self.assertEqual(body.args[2:], (detail, 13, 400, "text_primary"))

    def test_content_bounds_keep_sixteen_dips_of_padding(self):
        for width, height in ((156, 100), (212, 104), (280, 140)):
            with self.subTest(width=width, height=height):
                canvas = SimpleNamespace(width=width, height=height)
                bounds = [call.args[1] for call in self.paint_date(canvas)]
                self.assertEqual(min(x for x, y, w, h in bounds), 16)
                self.assertEqual(min(y for x, y, w, h in bounds), 16)
                self.assertEqual(max(x + w for x, y, w, h in bounds), width - 16)
                self.assertLessEqual(max(y + h for x, y, w, h in bounds), height - 16)
                self.assertEqual(bounds[2][1] + bounds[2][3], bounds[3][1])

    def test_week_start_reorders_calendar_and_preserves_date_weekday(self):
        self.widgets.calendar_month = None
        self.widgets.month_offset = self.widgets.selected_day = 0
        self.widgets.desktop.button = Mock()
        self.widgets.desktop.colors = dict(text="white", muted="gray", accent="blue", solid="black")
        for sunday, expected_headers, first_day_column in (
            (False, "MTWTFSS", 1), (True, "SMTWTFS", 2),
        ):
            with self.subTest(sunday=sunday):
                self.cfg["week_sunday"] = sunday
                self.assertEqual(self.paint_date(self.canvas)[1].args[2], "SUNDAY")
                calendar = Mock(width=268, height=218)
                self.widgets.calendar(None, calendar, self.now)
                labels = calendar.text.call_args_list
                self.assertEqual("".join(call.args[4] for call in labels[1:8]), expected_headers)
                self.assertEqual(labels[8].args[0], labels[1 + first_day_column].args[0])

    def test_visible_date_redraws_on_minute_changes_even_with_clock_seconds_enabled(self):
        date = SimpleNamespace(visible=True, redraw=Mock())
        self.widgets.surfaces = {"Date": date, "Clock": Mock(visible=True), "Calendar": Mock(visible=False)}
        for second in range(59):
            self.widgets.tick(minute_changed=False)
        date.redraw.assert_not_called()
        self.widgets.tick(minute_changed=True)
        date.redraw.assert_called_once_with()
        self.assertEqual(self.widgets.surfaces["Clock"].redraw.call_count, 60)

        date.visible = False
        self.widgets.tick(minute_changed=True)
        date.redraw.assert_called_once_with()
