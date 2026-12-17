"""Off-screen layout, rasterization and interaction tests for the island."""

from dataclasses import replace
from math import hypot
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def solid_bmp(width, height):
    pixels = b"\x00\x00\xff\x00" * width * height
    header = struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    return header + info + pixels


@unittest.skipUnless(sys.platform == "win32", "native island is Windows-only")
class IslandTests(unittest.TestCase):
    def setUp(self):
        import v08_island as island
        from v08 import PALETTES

        self.module = island
        self.native = island.native
        self.assertTrue(self.native.gdiplus_ready())
        self.surface = SimpleNamespace(visible=True, hits=[], pressed=None, redraw=Mock())
        self.desktop = Mock(cfg={"media_enabled": True, "clock_format": "24", "animation_speed": 100},
                            colors=PALETTES[False], contrast=False)
        self.media = Mock(art=self.native.Artwork(None), playback=island.v08_media.Playback(
            available=True, session=True, title="Blue Hour", artist="Juniper Vale", playing=True,
            position=36, duration=90, previous=True, toggle=True, next=True,
        ))
        with (patch.object(self.native, "Surface", return_value=self.surface),
              patch.object(island.v08_media, "Media", return_value=self.media),
              patch.object(island.telemetry, "Telemetry"),
              patch.object(island.shell, "Worker")):
            self.island = island.Island(self.desktop)
        self.desktop.root.reset_mock()

    def canvas(self, scale, expanded=False):
        width, height = self.module.EXPANDED if expanded else self.module.COMPACT
        canvas = self.native.ContentCanvas(None, scale, round(width * scale), round(height * scale))
        self.addCleanup(canvas.close)
        return canvas

    def paint(self, canvas):
        self.island.paint(self.surface, canvas)
        self.surface.hits = canvas.hits

    def test_compact_looks_preserve_controls_and_expanded_layout(self):
        for look, (width, height) in self.module.COMPACT_SIZES.items():
            self.desktop.cfg["island_look"] = look
            self.assertEqual(self.island.media_panel.size(1), (width, height))
            for scale in (1, 1.5, 2):
                frame = self.native.ContentCanvas(None, scale, round(width * scale), round(height * scale))
                self.addCleanup(frame.close)
                self.paint(frame)
                self.assertEqual([hit[-1] for hit in frame.hits], ["expand", "hide", None])
                self.assertTrue(all(0 <= x < r <= width and 0 <= y < b <= height
                                    for x, y, r, b, *_ in frame.hits))
            self.island.expanded = True
            self.assertEqual(self.island.media_panel.size(1), self.module.EXPANDED)
            self.island.expanded = False

    def test_compact_foreground_is_inset_from_the_card_at_three_scales(self):
        m = self.module
        playback = self.media.playback
        no_art = self.media.art
        artwork = self.native.Artwork(solid_bmp(128, 64))
        self.addCleanup(artwork.close)
        for scale in (1, 1.5, 2):
            for state, data, art, control_state in (
                ("idle", m.v08_media.Playback(), no_art, m.IDLE),
                ("missing artwork", playback, no_art, (1, m.MOTION["hover_lift"])),
                ("artwork", replace(playback, title="Long title " * 10, artist="Long artist " * 10),
                 artwork, (m.MOTION["press_scale"], m.MOTION["hover_lift"])),
            ):
                with self.subTest(scale=scale, state=state):
                    self.media.playback, self.media.art = data, art
                    self.island.controls["hide"] = m.Transition(m.IDLE, control_state, 0)
                    canvas = self.canvas(scale)
                    with patch.object(m, "monotonic", return_value=1):
                        self.paint(canvas)
                    self.native.bind(self.native.gdiplus, "GdipFlush", self.native.I,
                                     self.native.P, self.native.I)(canvas.graphics, 1)
                    width, height = canvas.px(canvas.width), canvas.px(canvas.height)
                    radius = m.TOKENS["radius"]["island"] * scale
                    distances = []
                    for index, alpha in enumerate(bytes(canvas.pixels)[3::4]):
                        if alpha >= 16:
                            y, x = divmod(index, width)
                            dx = radius - min(x, width - 1 - x)
                            dy = radius - min(y, height - 1 - y)
                            # Distance from the pixel's nearest corner to the rounded card edge.
                            distance = radius - hypot(max(dx, 0), max(dy, 0)) - min(max(dx, dy), 0)
                            distances.append((distance, x, y))
                    self.assertTrue(distances)
                    distance, x, y = min(distances)
                    self.assertGreaterEqual(distance / scale, 16, f"First ink at pixel ({x}, {y})")

    def test_padded_layout_at_three_scales(self):
        m = self.module
        for scale in (1, 1.5, 2):
            for expanded in (False, True):
                with self.subTest(scale=scale, expanded=expanded):
                    canvas = self.canvas(scale, expanded)
                    with patch.object(self.island, "metadata", wraps=self.island.metadata) as metadata:
                        self.paint(canvas)
                    _, left, right, center, size, *_ = metadata.call_args.args
                    self.assertEqual(canvas.px(left), round(16 * scale))
                    self.assertEqual(size, 57 if expanded else 22)
                    title, artist = m.metadata_layout(left, right, center, size)
                    self.assertEqual(title[1] + title[3], artist[1])
                    self.assertGreater(title[2], 0)
                    hits = {hit[-1]: hit[:4] for hit in canvas.hits if hit[-1]}
                    control_inset = m.PAD if expanded else m.PAD + m.BORDER["width"]
                    self.assertEqual(canvas.px(canvas.width - hits["hide"][2]), canvas.px(control_inset))
                    if expanded:
                        self.assertEqual(list(hits), ["expand", "hide", "previous", "toggle", "next", "notices"])
                        self.assertEqual(canvas.px(canvas.height - hits["notices"][3]), round(16 * scale))
                    else:
                        self.assertEqual(list(hits), ["expand", "hide"])

    def test_long_metadata_rasterizes_with_ellipsis_and_token_opacity(self):
        import theme
        from v08_widgets import _rasterize_text, _widget_pixels

        title = "A particularly long track title from a very wide collection " * 3
        self.media.playback = replace(self.media.playback, title=title)
        for scale in (1, 1.5, 2):
            for expanded in (False, True):
                with self.subTest(scale=scale, expanded=expanded):
                    with (patch("v08_widgets._cached_widget_pixels", _widget_pixels),
                          patch("v08_widgets._rasterize_text", wraps=_rasterize_text) as rasterize):
                        self.paint(self.canvas(scale, expanded))
                    runs = {call.args[3][0][0]: call.args for call in rasterize.call_args_list}
                    run, = (value for value in runs if value.startswith("A "))
                    self.assertTrue(run.endswith("…"))
                    self.assertTrue(title.startswith(run[:-1]))
                    self.assertEqual(runs[run][-1], round(theme.color("text_primary")[3] * 255))
                    self.assertEqual(runs["Juniper Vale"][-1], round(theme.color("label")[3] * 255))

    def test_compact_content_leaves_most_of_the_pill_clear_at_100_percent(self):
        m = self.module
        width, height = m.COMPACT
        radius = m.TOKENS["radius"]["island"]
        playback = self.media.playback
        artwork = self.native.Artwork(solid_bmp(128, 64))
        self.addCleanup(artwork.close)
        for state, data, has_art in (
            ("idle", m.v08_media.Playback(), False),
            ("no artwork", playback, False),
            ("artwork and hover", replace(playback, title="Long title " * 10,
                                          artist="Long artist " * 10), True),
        ):
            with self.subTest(state=state):
                self.media.playback = data
                if has_art:
                    self.media.art = artwork
                    self.island.controls["expand"] = m.Transition(
                        m.IDLE, (1, m.MOTION["hover_lift"]), 0)
                canvas = self.canvas(1)
                self.paint(canvas)
                self.native.bind(self.native.gdiplus, "GdipFlush", self.native.I,
                                 self.native.P, self.native.I)(canvas.graphics, 1)
                alpha = bytes(canvas.pixels)[3::4]
                pill = [(x, y) for y in range(height) for x in range(width)
                        if max(radius - x - .5, x + .5 - width + radius, 0) ** 2
                        + max(radius - y - .5, y + .5 - height + radius, 0) ** 2 <= radius ** 2]
                clear = sum(alpha[y * width + x] == 0 for x, y in pill)
                self.assertGreaterEqual(clear / len(pill), .75)
                opaque = [(x, y) for x, y in pill if alpha[y * width + x] == 255]
                if has_art:
                    top = (height - m.COMPACT_ART) // 2
                    self.assertTrue(opaque)
                    self.assertTrue(all(m.PAD <= x < m.PAD + m.COMPACT_ART
                                        and top <= y < top + m.COMPACT_ART for x, y in opaque))
                else:
                    self.assertFalse(opaque)

    def test_art_crops_to_exact_device_pixels_and_antialiases_edges(self):
        art = self.native.Artwork(solid_bmp(128, 64))
        self.addCleanup(art.close)
        self.media.art = art
        m = self.module
        for scale in (1, 1.5, 2):
            for expanded in (False, True):
                with self.subTest(scale=scale, expanded=expanded):
                    canvas = self.canvas(scale, expanded)
                    self.paint(canvas)
                    self.native.bind(self.native.gdiplus, "GdipFlush", self.native.I,
                                     self.native.P, self.native.I)(canvas.graphics, 1)
                    dip = m.EXPANDED_ART if expanded else m.COMPACT_ART
                    top = m.ART_Y if expanded else (m.COMPACT[1] - dip) / 2
                    left, top, size = map(canvas.px, (m.PAD, top, dip))
                    pitch = canvas.px(canvas.width)

                    def pixel(x, y):
                        offset = (y * pitch + x) * 4
                        return bytes(canvas.pixels[offset:offset + 4])

                    middle = top + size // 2
                    self.assertEqual(pixel(left, top), bytes(4))
                    self.assertEqual(pixel(left + size - 1, middle), b"\x00\x00\xff\xff")
                    self.assertEqual(pixel(left + size, middle), bytes(4))
                    self.assertTrue(any(0 < pixel(x, top)[3] < 255 for x in range(left, left + size)))

    def test_fluent_icon_map_and_playback_capabilities(self):
        m = self.module
        for name in m.GLYPHS.values():
            codepoint = self.native.ICON_GLYPHS[name] if isinstance(name, str) else name
            self.assertTrue(0xE000 <= codepoint <= 0xF8FF)
        for playing, glyph in ((True, "pause"), (False, "play")):
            with self.subTest(playing=playing):
                self.island.expanded = True
                self.media.playback = replace(self.media.playback, playing=playing, previous=False)
                canvas = self.canvas(1, True)
                with patch.object(canvas, "icon", wraps=canvas.icon) as icons:
                    self.paint(canvas)
                self.assertEqual([call.args[0] for call in icons.call_args_list],
                                 [m.GLYPHS[name] for name in
                                  ("collapse", "hide", "art", "previous", glyph, "next", "notices")])
                self.assertTrue(all(call.args[3] == 16 for call in icons.call_args_list))
                hits = {hit[-1]: hit[4:6] for hit in canvas.hits}
                self.assertNotIn("previous", hits)
                for key, action in (("expand", self.island.toggle), ("notices", self.island.notification_list)):
                    hits[key][0]()
                    self.desktop.defer.assert_called_with(action)
                hits["toggle"][0]()
                self.desktop.defer.call_args.args[0]()
                self.media.action.assert_called_with("toggle")
                hits[None][1]()
                self.desktop.defer.assert_called_with(self.island.notification_list)
                hits["hide"][0]()
                self.desktop.defer.call_args.args[0]()
                self.desktop.change.assert_called_with("notch", False)

        self.desktop.cfg["media_enabled"] = False
        self.paint(self.canvas(1, True))
        self.assertEqual([hit[-1] for hit in self.surface.hits], ["expand", "hide", None, "notices"])

    def test_control_motion_is_speed_scaled_and_hit_rect_is_stable(self):
        m = self.module
        self.desktop.cfg["animation_speed"] = 200
        self.paint(self.canvas(1, True))
        hit = next(hit for hit in self.surface.hits if hit[-1] == "toggle")
        left, top, right, bottom = hit[:4]
        self.surface.pressed = (*hit[:4], hit[-1])
        with patch.object(m, "monotonic", return_value=0):
            self.island.event("down", self.surface, (left + right) / 2, (top + bottom) / 2)
        transition = self.island.controls["toggle"]
        self.assertEqual(transition.sample(0, 200), (1, 0))
        self.assertEqual(transition.sample(.060, 200), (.98, -2))
        canvas = self.canvas(1, True)
        with patch.object(m, "monotonic", return_value=.060), patch.object(canvas, "icon") as icons:
            self.paint(canvas)
        new_hit = next(hit for hit in self.surface.hits if hit[-1] == "toggle")
        pause, = [call for call in icons.call_args_list if call.args[0] == m.GLYPHS["pause"]]
        self.assertEqual(new_hit[:4], hit[:4])
        self.assertAlmostEqual(pause.args[2], (top + bottom - 16 * .98) / 2 - 2)
        self.assertAlmostEqual(pause.args[3], 16 * .98)

    def test_surface_events_and_expand_toggle_still_reach_the_desktop(self):
        m = self.module
        self.island.event("display", self.surface, 0, 0)
        self.desktop.surface_event.assert_called_once_with("display", self.surface, 0, 0)
        self.desktop.cfg["animation_speed"] = 0
        self.island.toggle()
        self.assertEqual(self.island.dimensions(), m.EXPANDED)
        self.island.toggle()
        self.assertEqual(self.island.dimensions(), m.COMPACT)
        self.assertEqual(self.desktop.place_island.call_count, 2)
        self.desktop.root.after.assert_not_called()
