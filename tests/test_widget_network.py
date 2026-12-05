from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class NetworkWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        self.native = widgets.native
        self.worker = Mock()
        self.desktop = SimpleNamespace(
            background=Mock(), defer=Mock(), surface_event=Mock(), root=Mock(),
            cfg={"widgets_locked": True, "animation_speed": 100},
            island_controller=SimpleNamespace(worker=self.worker),
        )
        with patch.object(self.native, "Surface", side_effect=lambda *_: SimpleNamespace(
            visible=False, redraw=Mock(), hits=[], pressed=None, position=None,
        )):
            self.widgets = widgets.Widgets(self.desktop)
        self.surface = self.widgets.surfaces["Network"]
        self.surface.visible = True

    def sample(self, *, kind="wifi", bars=4, luid=1, time=1, counters=(0, 0)):
        return self.module._NetworkSample("Desk link", kind, 3, bars, luid, time, counters)

    def test_throughput_uses_elapsed_time_and_handles_missing_or_reset_counters(self):
        display = self.module._network_display
        previous = self.sample(counters=(2**32, 500))
        current = self.sample(time=3, counters=(2**32 + 2500, 900))
        self.assertEqual(display(current, previous).rates, ("1.2 kB/s", "200 B/s"))
        self.assertEqual(display(self.sample(time=3, counters=(5, 900)), previous).rates, ("—", "200 B/s"))
        for sample, baseline in ((current, None), (current, current), (self.sample(luid=2, time=3), previous),
                                 (self.sample(time=3, counters=None), previous)):
            self.assertEqual(display(sample, baseline).rates, ("—", "—"))
        for value, expected in ((0, "0 B/s"), (999.6, "1.0 kB/s"), (1000, "1.0 kB/s"),
                                (28_500, "28 kB/s"), (1_500_000, "1.5 MB/s"), (2e9, "2.0 GB/s")):
            self.assertEqual(self.module._rate_text(value), expected)

    def test_state_glyphs_and_rates_use_shared_fluent_text_path(self):
        states = [(self.sample(bars=i), glyph) for i, glyph in enumerate(
            ("\ueb5a", "\ue872", "\ue873", "\ue874", "\ue701", "\ue701")
        )]
        states.extend(((self.sample(kind="wifi", bars=None), "\ue701"),
                       (self.sample(kind="ethernet"), "\ue839"), (None, "\uf384"),
                       (self.sample(kind="other"), "\ue774")))
        canvas = SimpleNamespace(width=204, height=106, plate=Mock(), hit=Mock())
        for sample, glyph in states:
            with self.subTest(glyph=glyph), patch.object(self.module, "_widget_text") as text:
                self.widgets._network_display = self.module._network_display(sample, None)
                self.widgets.paint("Network", self.surface, canvas)
                calls = text.call_args_list
                icons = [call.args[2] for call in calls if call.kwargs.get("icon")]
                self.assertEqual(icons, [glyph, "\ue74b", "\ue74a"])
                self.assertTrue(all(len(char) == 1 and 0xE000 <= ord(char) <= 0xF8FF for char in icons))
                self.assertEqual(calls[0].args[1][:2], (16, 16))
                self.assertEqual(calls[1].args[2:5], (sample.name if sample else "No connection", 15, 600))
                self.assertEqual(calls[-2].args[2:5], ("CONNECTED" if sample else "DISCONNECTED", 11, 500))
                rates = [call for call in calls if call.kwargs.get("tabular")]
                self.assertEqual([call.args[2:5] for call in rates], [("—", 13, 400)] * 2)

    def test_refresh_queues_one_read_and_only_redraws_for_display_changes(self):
        with patch.object(self.module, "monotonic", return_value=10) as clock:
            self.widgets.refresh_data()
            self.widgets.refresh_data()
            self.worker.submit.assert_called_once_with(self.module._network_sample, self.widgets._network_loaded)
            self.surface.redraw.assert_not_called()
            on_result = self.worker.submit.call_args.args[1]
            on_result(self.sample())
            self.widgets.refresh_data()
            self.assertEqual(self.worker.submit.call_count, 1)
            clock.return_value = 11
            self.widgets.refresh_data()
            self.assertEqual(self.worker.submit.call_count, 2)
            on_result(self.sample(time=2, counters=(1210, 1000)))
            on_result(self.sample(time=3, counters=(2421, 2001)))  # Same displayed rates.
            self.assertEqual(self.surface.redraw.call_count, 2)
            on_result(None)
            self.assertEqual(self.surface.redraw.call_count, 3)
            self.surface.visible = False
            clock.return_value = 20
            self.widgets.refresh_data()
            on_result(self.sample())
            self.assertEqual(self.worker.submit.call_count, 2)
            self.assertEqual(self.surface.redraw.call_count, 3)

    def test_network_action_animates_with_motion_tokens(self):
        key = self.module._NETWORK_SETTINGS
        self.surface.hits = [(16, 70, 188, 90, Mock(), None, key)]
        with patch.object(self.module, "monotonic", return_value=10) as clock:
            self.widgets._network_pointer("move", self.surface, 24, 75)
            motion = self.widgets._network_motion
            self.assertEqual(motion.start, (1, 0))
            self.assertEqual(motion.end, (1, -2))
            self.assertTrue(-2 < motion.sample(10.06, 100)[1] < 0)
            self.desktop.root.after.assert_called_once()
            clock.return_value = 10.13
            self.widgets._animate_network_action()
            self.assertIsNone(self.widgets._network_timer)
            self.surface.pressed = (16, 70, 188, 90, key)
            self.widgets._network_pointer("down", self.surface, 24, 75)
            motion = self.widgets._network_motion
            self.assertEqual(motion.start, (1, -2))
            self.assertEqual(motion.end, (.98, -2))
            self.widgets._network_pointer("cancel", self.surface, 0, 0)
            self.assertEqual(self.widgets._network_motion.end, (1, 0))

    def test_native_action_hit_rect_is_stable_through_hover_and_press(self):
        self.assertTrue(self.native.gdiplus_ready())
        self.widgets._network_display = self.module._network_display(self.sample(), self.sample(time=0))
        for scale, size in ((1, (156, 100)), (1.5, (204, 106)), (2, (204, 106))):
            with self.subTest(scale=scale):
                width, height = size
                canvas = self.native.ContentCanvas(None, scale, round(width * scale), round(height * scale))
                canvas.text = Mock(side_effect=AssertionError("DirectWrite fallback"))
                self.desktop.cfg["animation_speed"] = 0
                self.widgets._network_motion = None
                self.surface.pressed = None
                try:
                    with patch.object(canvas, "plate", wraps=canvas.plate) as plate:
                        self.widgets.paint("Network", self.surface, canvas)
                        self.surface.hits = list(canvas.hits)
                        hit, = canvas.hits
                        x, y, right, bottom = hit[:4]
                        self.assertEqual((x, y, right, bottom), (16, height - 36, width - 16, height - 16))
                        self.widgets.event("Network", "move", self.surface, x, y)
                        canvas.hits.clear()
                        self.widgets.paint("Network", self.surface, canvas)
                        self.assertEqual(canvas.hits[0][:4], hit[:4])
                        self.assertEqual(plate.call_args.args[:4], (x, y - 2, right - x, bottom - y))
                        self.surface.pressed = (*hit[:4], hit[-1])
                        self.assertTrue(self.widgets.event("Network", "down", self.surface, x, y))
                        canvas.hits.clear()
                        self.widgets.paint("Network", self.surface, canvas)
                        self.assertEqual(canvas.hits[0][:4], hit[:4])
                        self.assertAlmostEqual(plate.call_args.args[2], (right - x) * .98)
                        self.assertFalse(self.widgets.event("Network", "up", self.surface, x, y))
                        hit[4]()
                        self.desktop.defer.assert_called_with(self.module.shell.open_setting, "network-status")
                finally:
                    canvas.close()

    def test_native_content_has_only_translucent_ink_and_antialiased_button(self):
        self.assertTrue(self.native.gdiplus_ready())
        self.widgets._network_display = self.module._network_display(self.sample(), None)
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                width, height = round(204 * scale), round(106 * scale)
                canvas = self.native.ContentCanvas(None, scale, width, height)
                canvas.text = Mock(side_effect=AssertionError("DirectWrite fallback"))
                try:
                    self.widgets.paint("Network", self.surface, canvas)
                    self.native.bind(self.native.gdiplus, "GdipFlush", self.native.I,
                                     self.native.P, self.native.I)(canvas.graphics, 1)
                    alpha = canvas.pixels[3::4]
                    self.assertLess(max(alpha), 255)
                    plate_alpha = round(self.module.theme.color("control_fill")[3] * 255)
                    first_button_row = alpha[canvas.px(70) * width:(canvas.px(70) + 1) * width]
                    self.assertTrue(any(0 < opacity < plate_alpha for opacity in first_button_row))
                    self.assertEqual(alpha[canvas.px(80) * width + canvas.px(25)], plate_alpha)
                    self.assertEqual(alpha[canvas.px(15) * width + canvas.px(16)], 0)
                finally:
                    canvas.close()
