from dataclasses import replace
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class MusicWidgetTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets
        from v08_media import Playback

        self.module = widgets
        self.native = widgets.native
        self.native.gdiplus_ready()
        self.surface = SimpleNamespace(visible=True, hits=[], pressed=None, redraw=Mock(), position=None)
        self.media = Mock(art=self.native.Artwork(None), playback=Playback(
            session=True, title="Blue Hour", artist="Juniper Vale", playing=True, position=36, duration=90,
            previous=True, toggle=True, next=True, seek=True,
        ))
        self.desktop = SimpleNamespace(
            cfg={"media_enabled": True, "animation_speed": 100, "widgets_locked": True},
            root=Mock(), defer=Mock(), surface_event=Mock(), island_controller=SimpleNamespace(media=self.media),
        )
        with patch.object(self.native, "Surface", return_value=self.surface):
            self.widgets = widgets.Widgets(self.desktop)

    def canvas(self, scale=1, width=278, height=146):
        canvas = self.native.ContentCanvas(None, scale, round(width * scale), round(height * scale))
        self.addCleanup(canvas.close)
        return canvas

    def draw(self, canvas, time=0):
        with patch.object(self.module, "monotonic", return_value=time):
            self.widgets.music(self.surface, canvas)
        self.surface.hits = canvas.hits

    def test_padded_layout_and_hit_rects_at_three_scales(self):
        for scale in (1, 1.5, 2):
            for width, height, art_size in ((278, 146, 52), (156, 100, 32)):
                with self.subTest(scale=scale, width=width, height=height):
                    canvas = self.canvas(scale, width, height)
                    art, title, artist, _, _ = self.module._music_layout(canvas)
                    self.assertEqual(tuple(map(canvas.px, art)), (16 * scale, 16 * scale, art_size * scale))
                    self.assertEqual(title[0] + title[2], width - 16)
                    self.assertEqual(title[1] + title[3], artist[1])
                    self.assertGreaterEqual(title[3], 16)
                    self.draw(canvas)
                    track, *controls = canvas.hits
                    self.assertEqual([hit[-1] for hit in canvas.hits], ["music-track", "previous", "toggle", "next"])
                    self.assertEqual((canvas.px(track[0]), canvas.px(track[2])), (16 * scale, (width - 16) * scale))
                    self.assertLessEqual(track[3], controls[0][1])
                    self.assertEqual(controls[-1][3], height - 16)
                    self.assertEqual(controls[0][0] + controls[-1][2], width)
                    for first, second in zip(controls, controls[1:]):
                        self.assertEqual(first[2], second[0])

    def test_art_renders_to_the_target_pixels_with_antialiased_corners(self):
        # A solid, non-square 32-bit BMP tests the scaled texture and crop.
        pixels = b"\x00\x00\xff\x00" * 16 * 32
        header = struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
        header += struct.pack("<IiiHHIIiiII", 40, 32, 16, 1, 32, 0, len(pixels), 0, 0, 0, 0)
        art = self.native.Artwork(header + pixels)
        self.addCleanup(art.close)
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                canvas = self.canvas(scale)
                self.assertTrue(self.module._music_artwork(canvas, 16, 16, 52, art, 8))
                self.native.bind(self.native.gdiplus, "GdipFlush", self.native.I, self.native.P, self.native.I)(
                    canvas.graphics, 1)
                left, size = canvas.px(16), canvas.px(52)
                pitch = canvas.px(canvas.width)

                def pixel(x, y):
                    offset = (y * pitch + x) * 4
                    return bytes(canvas.pixels[offset:offset + 4])

                middle = left + size // 2
                self.assertEqual(pixel(left, left), bytes(4))
                self.assertEqual(pixel(left + size - 1, middle), b"\x00\x00\xff\xff")
                self.assertEqual(pixel(left + size, middle), bytes(4))
                self.assertTrue(any(0 < pixel(x, left)[3] < 255 for x in range(left, middle)))

    def test_layout_rasterizes_an_ellipsis_for_long_metadata_at_each_scale(self):
        title = "A very long track title from a particularly wide album collection " * 2
        self.media.playback = replace(self.media.playback, title=title, artist="Juniper Vale")
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                with (patch.object(self.module, "_cached_widget_pixels", self.module._widget_pixels),
                      patch.object(self.module, "_rasterize_text", wraps=self.module._rasterize_text) as rasterize):
                    self.draw(self.canvas(scale))
                title_run, = [call.args[3][0][0] for call in rasterize.call_args_list
                              if call.args[3][0][0].startswith("A very")]
                self.assertTrue(title_run.endswith("…"))
                self.assertTrue(title.startswith(title_run[:-1]))
                artist_run, = [call for call in rasterize.call_args_list if call.args[3][0][0] == "Juniper Vale"]
                self.assertEqual(artist_run.args[-1], round(self.module.theme.color("label")[3] * 255))

    def test_fluent_icons_and_current_media_capabilities(self):
        for playing, toggle in ((True, "\ue769"), (False, "\ue768")):
            with self.subTest(playing=playing):
                self.media.playback = replace(self.media.playback, playing=playing, previous=False)
                with patch.object(self.module, "_widget_text") as text:
                    self.draw(self.canvas())
                glyphs = [call.args[2] for call in text.call_args_list if call.kwargs.get("icon")]
                self.assertEqual(glyphs, ["\ue8d6", toggle, "\ue893"])
                self.assertEqual([hit[-1] for hit in self.surface.hits], ["music-track", "toggle", "next"])
                self.surface.hits[-1][4]()
                self.desktop.defer.assert_called_with(self.media.action, "next")

        for enabled, session in ((True, False), (False, True)):
            self.desktop.cfg["media_enabled"] = enabled
            self.media.playback = replace(self.media.playback, session=session)
            with patch.object(self.module, "_widget_text") as text:
                self.draw(self.canvas())
            self.assertEqual([call.args[2] for call in text.call_args_list], ["\ue8d6", "No media playing"])
            self.assertEqual(self.surface.hits, [])

    def test_seek_uses_track_hit_and_clamps_release_outside_it(self):
        self.draw(self.canvas(1.5))
        left, top, right, bottom, *_ = self.surface.hits[0]
        middle = (left + right) / 2
        y = (top + bottom) / 2
        self.assertFalse(self.widgets.music_pointer("down", self.surface, middle, top - 1))
        for release_x, fraction in ((middle, 0.5), (left - 20, 0), (right + 20, 1)):
            self.assertTrue(self.widgets.event("Music", "down", self.surface, middle, y))
            self.assertTrue(self.widgets.event("Music", "up", self.surface, release_x, bottom + 1))
            self.media.seek.assert_called_once_with(fraction)
            self.media.seek.reset_mock()

        self.assertTrue(self.widgets.event("Music", "down", self.surface, middle, y))
        self.assertTrue(self.widgets.event("Music", "cancel", self.surface, 0, 0))
        self.assertFalse(self.widgets.scrub.active)
        self.media.seek.assert_not_called()
        self.media.playback = replace(self.media.playback, seek=False)
        self.assertFalse(self.widgets.music_pointer("down", self.surface, middle, y))

    def test_transport_motion_preserves_the_click_target(self):
        self.draw(self.canvas())
        original = self.surface.hits[2]
        left, top, right, bottom = original[:4]
        x, y = (left + right) / 2, (top + bottom) / 2
        self.surface.pressed = (*original[:4], original[-1])
        with patch.object(self.module, "monotonic", return_value=0):
            self.widgets.event("Music", "down", self.surface, x, y)
            self.desktop.root.after.assert_not_called()
            self.desktop.defer.assert_called_once_with(self.widgets.start_transport_animation)
            start_frame = self.desktop.defer.call_args.args[0]
            start_frame()
            start_frame()
        self.desktop.root.after.assert_called_once()
        with patch.object(self.module, "_widget_text") as text:
            self.draw(self.canvas(), time=0.120)
        pause, = [call for call in text.call_args_list if call.args[2] == "\ue769"]
        self.assertEqual(pause.args[1][1], top - 2)
        self.assertAlmostEqual(pause.args[3], 16 * 0.98)
        self.assertEqual(self.surface.hits[2][:4], original[:4])
        with patch.object(self.module, "monotonic", return_value=0.120):
            self.widgets.animate_transport()
            self.widgets.event("Music", "leave", self.surface, x, y)
        with patch.object(self.module, "monotonic", return_value=0.240):
            self.widgets.animate_transport()
        self.assertEqual(self.widgets.transport, {})
        self.assertIsNone(self.widgets.transport_timer)
