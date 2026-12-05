"""Off-screen tests for island placement, silhouette and settings."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from test_island_host import Clock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from desktop_common import edge_position
    from desktop_core import Desktop
    from island_host import IslandHost, Panel
    from island_style import NOTCH, apply_style
    import v08_native as native
    from v08_settings import TOKENS
    import v09_settings


SCALES = (1, 1.5, 1.75, 2)


@skipUnless(sys.platform == "win32", "native island is Windows-only")
class IslandStyleTests(TestCase):
    def make_desktop(self, width=288, height=56):
        desktop = Desktop.__new__(Desktop)
        desktop.root, desktop.background = Clock(), Mock()
        desktop.running = desktop.summoned = True
        desktop.dock = Mock(visible=False)
        desktop.area, desktop.scale = (-1200, 45, 1100, 1200), 1
        desktop.cfg = v09_settings.normalize(dict(island_edge="bottom", island_align="center",
                                                  topmost=False, notch=True, dock=False, widget=False))
        host = desktop.island_controller = IslandHost(desktop)
        desktop.island = host.surface
        self.addCleanup(host.surface.close)
        self.addCleanup(host.close)
        panel = Mock(spec=Panel, id="media")
        panel.size.return_value = width, height
        host.register(panel)
        return desktop, host

    def test_geometry_and_hit_testing_at_each_scale(self):
        desktop, host = self.make_desktop()
        surface = host.surface
        for scale in SCALES:
            desktop.scale = surface.scale = scale
            for style, edge, inset in (("pill", "bottom", 12), ("notch", "top", 0)):
                with self.subTest(scale=scale, style=style), patch.object(surface, "place") as place:
                    host.set_style(style)
                    desktop.place_island()
                    width, height = host.dimensions()
                    x, y = edge_position(desktop.area, scale, width, height, edge, "center", inset)
                    place.assert_called_with(x, y, width, height, scale, False)
                    self.assertEqual(y, 45 if style == "notch" else 1200 - round((height + 12) * scale))
                    w, h = round(width * scale), round(height * scale)
                    surface.position = x, y, w, h
                    surface.radius = TOKENS["radius"]["island"]
                    if style == "notch":
                        self.assertEqual(surface.card_shape.radius(w, h, scale), surface.radius * scale)
                    else:
                        self.assertIsNone(surface.card_shape)

                    def hit(xx, yy):
                        screen = ((x + xx) & 0xFFFF) | ((y + yy) & 0xFFFF) << 16
                        return surface.message(0x84, 0, screen)

                    self.assertEqual(hit(0, 0), None if style == "notch" else -1)
                    self.assertEqual(hit(w - 1, 0), None if style == "notch" else -1)
                    self.assertEqual(hit(0, h - 1), -1)
                    self.assertEqual(hit(w - 1, h - 1), -1)
                    self.assertIsNone(hit(w // 2, h - 1))
                    self.assertEqual(hit(w // 2, -1), -1)

    def test_live_switch_repaints_active_panel_and_keeps_warm_position(self):
        self.assertTrue(native.gdiplus_ready())
        desktop, host = self.make_desktop()
        surface = host.surface
        if surface.target:
            surface.use_layered("off-screen shape test")
        surface.style("#141a24", 55, 18, "#141a24")
        surface.animation_speed = desktop.cfg["animation_speed"] = 0
        levels = Mock(spec=Panel, id="levels", priority=20, transient=False)
        levels.size.return_value = 260, 60
        host.register(levels)

        with patch.object(native, "set_pos", return_value=True), patch.object(native, "layered_bitmap") as upload:
            host.show("levels")
            original_pill = bytes(upload.call_args.args[2])
            for style in ("notch", "pill", "notch"):
                upload.reset_mock()
                host.set_style(style)
                upload.assert_called_once()
                if style == "pill":
                    self.assertEqual(bytes(upload.call_args.args[2]), original_pill)
                self.assertEqual(surface.position[1], 45 if style == "notch" else 1128)
                self.assertEqual(surface.position[2:], (260, 60))
                self.assertEqual(host.current(), "levels")
            desktop.summoned = False
            desktop.prepare_hidden()
            self.assertEqual(desktop.prepared_layout[2], [
                (surface, (surface.position[0], 45, 260, 60, 1, False))])

    def test_software_pixels_cover_top_and_antialias_bottom_over_a_below_only_shadow(self):
        self.assertTrue(native.gdiplus_ready())
        flush = native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)
        for scale in SCALES:
            with self.subTest(scale=scale):
                width, height = round(288 * scale), round(56 * scale)
                m = native.shadow_margin(scale)
                stride = width + 2 * m
                canvas = native.ContentCanvas(None, scale, stride, height + 2 * m)
                try:
                    native.software_skin(canvas, m, width, height, 18, "#141a24", None, "dark", shape=NOTCH)
                    flush(canvas.graphics, 1)

                    def alpha(x, y):
                        return canvas.pixels[((m + y) * stride + m + x) * 4 + 3]

                    self.assertEqual([alpha(x, 0) for x in range(width)], [255] * width)
                    self.assertEqual([alpha(x, -1) for x in range(-m, width + m)], [0] * stride)
                    self.assertEqual(alpha(-1, height // 2), 0)
                    self.assertEqual(alpha(width, height // 2), 0)
                    self.assertEqual(alpha(0, height - 1), 0)
                    self.assertEqual(alpha(width - 1, height - 1), 0)
                    self.assertGreater(alpha(width // 2, height), 0)
                    radius = round(NOTCH.radius(width, height, scale))
                    for left, right in ((0, radius), (width - radius, width)):
                        self.assertTrue(any(0 < alpha(x, y) < 255
                                            for y in range(height - radius, height)
                                            for x in range(left, right)))
                finally:
                    canvas.close()

    def test_composition_geometry_restores_pill_on_the_same_hidden_surface(self):
        self.assertTrue(native.gdiplus_ready())
        _, host = self.make_desktop()
        surface = host.surface
        if not surface.target:
            self.skipTest(surface.renderer_error)
        surface.style("#141a24", 55, 18, "#141a24", color_mode="dark")
        for scale in SCALES:
            with self.subTest(scale=scale):
                width, height = round(288 * scale), round(56 * scale)
                radius = NOTCH.radius(width, height, scale)
                apply_style(surface, "notch", "bottom", 12)
                surface.prepare(288, 56, scale)
                self.assertIsNotNone(surface.target, surface.renderer_error)
                scene = surface._notch_scene
                self.assertEqual(tuple(scene.clip.top_left_radius), (0, 0))
                self.assertEqual(tuple(scene.clip.top_right_radius), (0, 0))
                self.assertEqual(tuple(scene.clip.bottom_left_radius), (radius, radius))
                self.assertEqual(tuple(scene.clip.bottom_right_radius), (radius, radius))
                self.assertEqual(scene.shadow_clip.top_inset, surface.margin + height)
                self.assertEqual(surface.root_visual.center_point.y, surface.margin)
                apply_style(surface, "pill", "bottom", 12)
                surface.prepare(288, 56, scale)
                self.assertEqual(tuple(surface.geometry.size), (width, height))
                self.assertEqual(tuple(surface.geometry.offset), (0, 0))
                self.assertEqual(surface.interaction.children.count, len(surface.casters) + 1)
                self.assertFalse(surface.visible)

    def test_settings_round_trip_updates_host_through_normal_layout(self):
        desktop, host = self.make_desktop()
        with TemporaryDirectory() as directory, patch.object(host.surface, "place"):
            path = Path(directory) / "settings.json"
            for style in ("notch", "pill"):
                v09_settings.save({**desktop.cfg, "island_style": style}, path)
                desktop.cfg = v09_settings.load(path)
                desktop.place_island()
                self.assertEqual(host.style(), style)
                self.assertEqual(host.surface.card_shape, NOTCH if style == "notch" else None)
