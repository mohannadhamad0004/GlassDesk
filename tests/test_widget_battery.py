import ctypes as C
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class BatteryWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        self.native = widgets.native
        self.desktop = SimpleNamespace(background=Mock(), defer=Mock(), cfg={"widgets_locked": True})
        with patch.object(self.native, "Surface", side_effect=lambda *_: SimpleNamespace(
            visible=False, hover=None, redraw=Mock(),
        )):
            self.widgets = widgets.Widgets(self.desktop)
        self.surface = self.widgets.surfaces["Battery"]
        self.surface.visible = True

    def power(self, ac, flags, percent, remaining=0xFFFFFFFF, success=True):
        state = self.module.shell.PowerStatus(ac, flags, percent, 0, remaining, 0xFFFFFFFF)

        def read(result):
            C.memmove(result, C.byref(state), C.sizeof(state))
            return success

        return patch.object(self.native, "bind", return_value=read)

    def canvas(self, width=204, height=106, **kwargs):
        return SimpleNamespace(width=width, height=height, px=round, graphics=True,
                               plate=Mock(), hit=Mock(), **kwargs)

    def paint(self, canvas, reading):
        self.widgets._battery_state = None
        with patch.object(self.module, "_battery_reading", return_value=reading):
            self.widgets.paint("Battery", self.surface, canvas)

    def test_fluent_glyph_for_each_level_and_state(self):
        for charging, glyphs in (
            (False, [*range(0xE850, 0xE85A), 0xE83F]),
            (True, [*range(0xE85A, 0xE863), 0xE83E, 0xEA93]),
        ):
            for percent in range(101):
                with self.subTest(percent=percent, charging=charging):
                    glyph = self.module._battery_glyph(percent, charging)
                    self.assertEqual(ord(glyph), glyphs[percent // 10])
                    self.assertTrue(0xE000 <= ord(glyph) <= 0xF8FF)

    def test_power_states_and_remaining_time(self):
        for status, expected in (
            ((1, 8, 80), (80, True, "Charging")),
            ((1, 1, 100), (100, False, "Fully charged")),
            ((1, 1, 80), (80, False, "Plugged in")),
            ((0, 2, 12, 3841), (12, False, "Discharging · 1h 05m")),
            ((0, 2, 12), (12, False, "Discharging")),
            ((255, 2, 12), (12, False, "Status unavailable")),
            ((1, 128, 255), (None, False, "No battery")),
            ((255, 255, 255), (None, False, "Battery unavailable")),
            ((1, 0, 255), (None, False, "Battery unavailable")),
            ((1, 0, 75, 0, False), (None, False, "Battery unavailable")),
        ):
            with self.subTest(status=status), self.power(*status):
                self.assertEqual(self.module._battery_reading(), expected)

    def test_no_battery_shows_shared_header_message_and_settings(self):
        canvas = self.canvas()
        with patch.object(self.module, "_widget_text") as text:
            self.paint(canvas, (None, False, "No battery"))
        self.assertEqual([call.args[2] for call in text.call_args_list],
                         ["\ue996", "BATTERY", "\ue713", "No battery"])
        self.assertEqual([call.args[2] for call in text.call_args_list if call.kwargs.get("icon")],
                         ["\ue996", "\ue713"])
        canvas.plate.assert_not_called()
        canvas.hit.call_args.args[4]()
        self.desktop.defer.assert_called_once_with(self.module.shell.open_setting, "batterysaver")

    def test_ring_and_text_stay_inside_the_padding_and_warn_when_low(self):
        for percent, detail, role in ((0, "Discharging · 42m", "warning"), (15, "Discharging · 42m", "warning"),
                                      (16, "Discharging", None), (100, "Fully charged", None)):
            for width, height in ((156, 100), (204, 106)):
                with self.subTest(percent=percent, width=width):
                    canvas = self.canvas(width, height)
                    with (patch.object(self.module, "_widget_text") as text,
                          patch.object(self.module.widget_cards, "ring") as ring):
                        self.paint(canvas, (percent, False, detail))
                    _, x, y, size, fraction, color, *_ = ring.call_args.args
                    self.assertEqual(x, 16)
                    self.assertGreaterEqual(y, 16)
                    self.assertLessEqual(y + size, height - 16)
                    self.assertEqual(fraction, percent / 100)
                    if role:
                        rgb = self.module.theme.color(role)[:3]
                        self.assertEqual(bytes.fromhex(color[1:]), bytes(rgb))
                    values = [call.args[2] for call in text.call_args_list]
                    self.assertEqual(values[1:], [f"{percent}%", *detail.split(" · ")])
                    for call in text.call_args_list:
                        left, _, room, _ = call.args[1]
                        self.assertLessEqual(left + room, width - 16)

    def test_redraw_only_when_displayed_power_changes(self):
        for ac, flags, percent, seconds, redraws in (
            (0, 2, 12, 2520, 1),
            (0, 2, 12, 2510, 1),
            (0, 2, 12, 2460, 2),
            (0, 2, 11, 2460, 3),
            (1, 8, 11, 0xFFFFFFFF, 4),
            (1, 128, 255, 0xFFFFFFFF, 5),
        ):
            with self.subTest(redraws=redraws), self.power(ac, flags, percent, seconds):
                self.widgets.refresh_data()
                self.assertEqual(self.surface.redraw.call_count, redraws)
        self.surface.visible = False
        with patch.object(self.module, "_battery_reading") as read:
            self.widgets.refresh_data()
        read.assert_not_called()
