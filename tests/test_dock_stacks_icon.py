"""Regression checks for the dock-bar stack icon layout."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from dock_stacks import paint_stack
    import theme
    from v08_dock import HOVER, ICON, PRESS
    from v08_native import Canvas


class RecordingCanvas:
    def __init__(self, scale):
        self.scale = scale
        self.icon = Mock()
        self.plate = Mock()

    def px(self, value):
        return Canvas.px(self, value)


@unittest.skipUnless(sys.platform == "win32", "GlassDesk dock uses Win32")
class StackIconTests(unittest.TestCase):
    def setUp(self):
        self.members = [SimpleNamespace(icon_path=f"App{index}.exe") for index in range(4)]
        # Use fractional origins so the paint positions must be snapped.
        self.bounds = (3.2, 5.8, ICON, ICON)

    def test_grid_fills_box_with_exact_size_icons_in_member_order(self):
        handles = [object() for _ in self.members]
        for dpi_scale in (1, 1.5, 2):
            for scale, lift in ((1, 0), HOVER, (HOVER[0] * PRESS, HOVER[1])):
                with self.subTest(dpi=dpi_scale, scale=scale, lift=lift):
                    canvas = RecordingCanvas(dpi_scale)
                    request = Mock(side_effect=handles)
                    paint_stack(canvas, SimpleNamespace(children=self.members, stack_icon=request),
                                self.bounds, {"scale": scale, "lift": lift})
                    canvas.plate.assert_not_called()
                    draws = [entry.args for entry in canvas.icon.call_args_list]
                    self.assertEqual([handle for _, _, _, handle in draws], handles)
                    size = ICON * scale
                    x, y, w, h = self.bounds
                    left = canvas.px(x + (w - size) / 2)
                    top = canvas.px(y + (h - size) / 2 + lift)
                    cell = canvas.px(draws[0][2])
                    box = canvas.px(size)
                    gap = box - 2 * cell
                    self.assertGreaterEqual(cell, .44 * box)
                    self.assertAlmostEqual(gap, .08 * box, delta=1)
                    self.assertEqual(request.call_args_list,
                                     [call(member.icon_path, cell) for member in self.members])
                    for index, (draw_x, draw_y, draw_size, _) in enumerate(draws):
                        self.assertAlmostEqual(draw_x * dpi_scale, left + (index % 2) * (box - cell))
                        self.assertAlmostEqual(draw_y * dpi_scale, top + (index // 2) * (box - cell))
                        self.assertAlmostEqual(draw_size * dpi_scale, cell)

    def test_single_member_draws_only_the_first_cell(self):
        self.assert_single_draw(self.members[:1], object())

    def test_pending_member_draws_a_cell_glyph_without_a_plate(self):
        self.assert_single_draw(self.members[:1], None, "\ue7c3")

    def test_empty_stack_draws_one_full_size_folder_glyph_without_a_plate(self):
        self.assert_single_draw([], None, "\ue8b7")

    def assert_single_draw(self, children, handle, glyph=None):
        canvas = RecordingCanvas(1.5)
        request = Mock(return_value=handle)
        item = SimpleNamespace(children=children, stack_icon=request)
        paint_stack(canvas, item, self.bounds, {"scale": 1, "lift": 0})
        x, y = (canvas.px(value) / canvas.scale for value in self.bounds[:2])
        pixels = canvas.px(ICON * .46) if children else canvas.px(ICON)
        size = pixels / canvas.scale
        if children:
            request.assert_called_once_with(children[0].icon_path, pixels)
        else:
            request.assert_not_called()
        if glyph:
            canvas.icon.assert_called_once_with(glyph, x, y, size, theme.color("icon"))
        else:
            canvas.icon.assert_called_once_with(x, y, size, handle)
        canvas.plate.assert_not_called()
