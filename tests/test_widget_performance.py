from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class PerformanceWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        self.native = widgets.native
        self.island = SimpleNamespace(samples=(None, None, None, None, None, False))
        self.desktop = SimpleNamespace(background=Mock(), cfg={"widgets_locked": True},
                                       island_controller=self.island)
        with patch.object(self.native, "Surface", side_effect=lambda *_: SimpleNamespace(
            visible=False, redraw=Mock(),
        )):
            self.widgets = widgets.Widgets(self.desktop)
        self.surface = self.widgets.surfaces["Performance"]
        self.surface.visible = True

    def sample(self, cpu, ram, gpu):
        self.widgets.history.append((cpu, ram, gpu))
        self.island.samples = (cpu, ram, gpu, None, None, False)

    def test_sparkline_scales_in_device_pixels_and_preserves_gaps(self):
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                runs = list(self.module._sparkline_segments(
                    [0, 25, None, 100, 61], (5, 8, 47, 20), scale,
                ))
                self.assertEqual([len(run) for run in runs], [2, 2])
                for actual, expected in zip(sum(runs, []), [(5, 28), (16.75, 23), (40.25, 8), (52, 15.8)]):
                    for coord, dip in zip(actual, expected):
                        self.assertAlmostEqual(coord, dip * scale)
        self.assertEqual(list(self.module._sparkline_segments([42], (5, 8, 47, 20), 1)),
                         [[(52, 19.6)]])
        self.assertEqual(list(self.module._sparkline_segments([None, None], (5, 8, 47, 20), 1)), [])

    def test_each_row_uses_shared_ink_tabular_values_and_token_chart(self):
        canvas = SimpleNamespace(width=156, height=100)
        self.sample(0, 95.4, None)
        self.sample(100, 95.6, None)
        with (patch.object(self.module, "_widget_text") as text,
              patch.object(self.module, "_sparkline") as sparkline):
            self.widgets.paint("Performance", self.surface, canvas)
        calls = text.call_args_list
        self.assertEqual(calls[1].args[2], "PERFORMANCE")
        self.assertEqual(calls[0].args[1][:2], (16, 16))
        self.assertEqual([call.args[2] for call in calls if call.kwargs.get("tabular")], ["100%", "—", "96%"])
        self.assertEqual(self.module._percent_text(0), "0%")
        self.assertEqual(self.module._ink("label")[1], round(self.module.theme.color("label")[3] * 255))
        self.assertEqual([call.args[2] for call in calls if call.args[-1] == "label"
                          and not call.kwargs.get("icon")], ["CPU", "GPU", "RAM"])
        self.assertEqual(sum(bool(call.kwargs.get("icon")) for call in calls), 4)
        self.assertEqual([bytes.fromhex(call.args[-1][1:]) for call in sparkline.call_args_list],
                         [bytes(self.module.theme.color(f"chart.{metric}")[:3])
                          for metric in ("cpu", "gpu", "ram")])
        self.assertEqual([call.args[-2] for call in sparkline.call_args_list],
                         [[0, 100], [None, None], [95.4, 95.6]])
        for call in sparkline.call_args_list:
            x, y, width, height = call.args[1]
            self.assertGreater(min(width, height), 0)
            self.assertLess(x + width, canvas.width - 16)
            self.assertLess(y + height, canvas.height - 16)

    def test_redraw_once_per_new_sample_and_never_while_hidden(self):
        self.widgets.refresh_data()
        self.surface.redraw.assert_not_called()
        for redraws in (1, 2):
            self.sample(10, 20, 30)  # Equal values are still a new point in history.
            self.widgets.refresh_data()
            self.widgets.refresh_data()  # Island can redraw independently of telemetry.
            self.assertEqual(self.surface.redraw.call_count, redraws)

        self.surface.visible = False
        self.sample(11, 21, 31)
        self.widgets.refresh_data()
        self.assertEqual(self.surface.redraw.call_count, 2)

        # Showing the surface paints the latest data before a subsequent media refresh.
        self.surface.visible = True
        canvas = SimpleNamespace(width=228, height=152, graphics=None)
        with patch.object(self.module, "_widget_text"):
            self.widgets.paint("Performance", self.surface, canvas)
        self.widgets.refresh_data()
        self.assertEqual(self.surface.redraw.call_count, 2)

    def test_native_paths_have_antialiased_strokes_translucent_gradient_and_gaps(self):
        native = self.native
        self.assertTrue(native.gdiplus_ready())
        color = "#" + bytes(self.module.theme.color("chart.cpu")[:3]).hex()
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                width, height = round(120 * scale), round(40 * scale)
                canvas = native.ContentCanvas(None, scale, width, height)
                try:
                    self.module._sparkline(canvas, (8, 4, 104, 28), [90, 90, None, 95, 40, 80], color)
                    native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
                    alpha = canvas.pixels[3::4]

                    def at(x, y):
                        return alpha[canvas.px(y) * width + canvas.px(x)]

                    self.assertEqual(at(50, 14), 0)
                    self.assertGreater(at(18, 12), at(18, 25) + 8)
                    self.assertGreater(at(18, 25), 0)
                    self.assertLessEqual(at(18, 32), 1)
                    self.assertGreater(max(alpha), 200)
                    self.assertLess(max(alpha), 255)
                    self.assertTrue(any(45 < opacity < 200 for opacity in alpha))
                finally:
                    canvas.close()
