import ctypes as C
from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class ClockWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.widgets = widgets
        self.clock = widgets.Widgets.__new__(widgets.Widgets)
        self.cfg = dict(clock_face="digital", clock_mode="expanded", clock_seconds=False,
                        clock_format="24", date_format="full")
        self.clock.desktop = SimpleNamespace(cfg=self.cfg)
        self.canvas = SimpleNamespace(width=218, height=112, graphics=None)
        self.now = datetime(2026, 12, 3, 21, 7, 5)

    def test_digital_formats_and_caption(self):
        for fmt, seconds, date_format, expected_time, expected_date in (
            ("24", False, "full", "21:07", "THURSDAY, 03 DECEMBER 2026"),
            ("24", True, "short", "21:07:05", "03 DEC 2026"),
            ("12", False, "iso", "9:07 PM", "2026-12-03"),
            ("12", True, "iso", "9:07:05 PM", "2026-12-03"),
        ):
            with self.subTest(fmt=fmt, seconds=seconds, date_format=date_format):
                self.cfg.update(clock_format=fmt, clock_seconds=seconds, date_format=date_format)
                with patch.object(self.widgets, "_widget_text") as draw:
                    self.clock.clock(self.canvas, self.now)
                icon, caption, digits = draw.call_args_list
                self.assertEqual(icon.args[2], "\ue787")
                self.assertTrue(icon.kwargs["icon"])
                self.assertEqual(caption.args[2:], (expected_date, 11, 500, "text_secondary"))
                self.assertEqual(digits.args[2:], (expected_time, 40, 300, "text_primary"))
                self.assertTrue(digits.kwargs["tabular"])

    def test_compact_omits_the_caption(self):
        self.cfg["clock_mode"] = "compact"
        with patch.object(self.widgets, "_widget_text") as draw:
            self.clock.clock(self.canvas, self.now)
        self.assertEqual(draw.call_count, 1)
        self.assertEqual(draw.call_args.args[2], "21:07")

    def test_analog_hands_and_caption_follow_settings(self):
        self.cfg.update(clock_face="analog", clock_mode="compact")
        self.canvas.line, self.canvas.plate = Mock(), Mock()
        with patch.object(self.widgets, "widget_header") as header:
            self.clock.clock(self.canvas, self.now)
            header.assert_not_called()
            self.assertEqual(self.canvas.plate.call_count, 12)
            minute_hands = self.canvas.line.call_args_list
            self.assertEqual(len(minute_hands), 2)

            self.canvas.line.reset_mock()
            self.clock.clock(self.canvas, self.now.replace(second=59))
            self.assertEqual(self.canvas.line.call_args_list, minute_hands)

            self.cfg.update(clock_mode="expanded", clock_seconds=True)
            self.canvas.line.reset_mock()
            self.clock.clock(self.canvas, self.now)
            header.assert_called_once()
            self.assertEqual(self.canvas.line.call_count, 3)

    def test_tick_redraws_only_visible_widgets_at_their_cadence(self):
        self.clock.surfaces = {name: SimpleNamespace(visible=True, redraw=Mock())
                               for name in ("Clock", "Date", "Calendar")}
        for tick in range(1, 61):
            self.clock.tick(minute_changed=tick == 60)
        for surface in self.clock.surfaces.values():
            self.assertEqual(surface.redraw.call_count, 1)
            surface.redraw.reset_mock()

        self.cfg["clock_seconds"] = True
        self.clock.surfaces["Calendar"].visible = False
        for tick in range(1, 61):
            self.clock.tick(minute_changed=tick == 60)
        self.assertEqual(self.clock.surfaces["Clock"].redraw.call_count, 60)
        self.assertEqual(self.clock.surfaces["Date"].redraw.call_count, 1)
        self.clock.surfaces["Calendar"].redraw.assert_not_called()

    def test_padding_is_sixteen_dips_at_every_scale(self):
        for scale in (1.0, 1.5, 2.0):
            with self.subTest(scale=scale):
                canvas = SimpleNamespace(width=218, height=112, scale=scale)
                x, y, w, h = self.widgets.widget_content_rect(canvas)
                insets = (x, y, canvas.width - x - w, canvas.height - y - h)
                self.assertEqual(tuple(round(inset * scale) for inset in insets), (round(16 * scale),) * 4)

    def test_tabular_digits_keep_separator_and_total_width_stable(self):
        widths = {char: width for width, char in enumerate("0123456789", start=4)}
        widths[":"] = 3
        first, first_width = self.widgets._tabular_runs("11:11:11", widths.__getitem__)
        last, last_width = self.widgets._tabular_runs("88:58:58", widths.__getitem__)
        self.assertEqual(first_width, last_width)
        self.assertEqual(first[2], last[2])
        self.assertEqual(first[5], last[5])
        self.assertNotEqual(first[0][1], last[0][1])

    def test_native_text_rasterizes_into_the_offscreen_canvas(self):
        native = self.widgets.native
        self.assertTrue(native.gdiplus_ready())
        width, height = 218, 112
        pixels = (C.c_ubyte * (width * height * 4))()
        ptr = native.P
        image, graphics = ptr(), ptr()
        create_image = native.bind(native.gdiplus, "GdipCreateBitmapFromScan0", native.I,
                                   native.I, native.I, native.I, native.I, ptr, C.POINTER(ptr))
        create_graphics = native.bind(native.gdiplus, "GdipGetImageGraphicsContext", native.I,
                                      ptr, C.POINTER(ptr))
        try:
            self.assertEqual(create_image(width, height, width * 4, 0xE200B, pixels, C.byref(image)), 0)
            self.assertEqual(create_graphics(image, C.byref(graphics)), 0)
            native.gdip_page_unit(graphics, 2)
            canvas = SimpleNamespace(width=width, height=height, graphics=graphics, px=round,
                                     text=Mock(side_effect=AssertionError("DirectWrite fallback")))
            self.clock.clock(canvas, self.now)
            digit_alpha = pixels[3:width * 80 * 4:4]
            roles = self.widgets.theme.color
            self.assertEqual(max(digit_alpha), round(roles("text_primary")[3] * 255))
            for role, columns in (("icon", range(16, 32)), ("text_secondary", range(36, width))):
                alpha = max(pixels[(y * width + x) * 4 + 3]
                            for y in range(80, height) for x in columns)
                self.assertEqual(alpha, round(roles(role)[3] * 255))
        finally:
            if graphics:
                native.gdip_delete_graphics(graphics)
            if image:
                native.gdip_delete_image(image)
