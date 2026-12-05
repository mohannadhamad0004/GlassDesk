import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    import psutil
except ImportError as error:
    raise unittest.SkipTest("Install the Windows QA requirements for the harness tests") from error

from tools.qa import contrast, pixels, recovery_checks, review_pixels, runtime
from tools.qa.contrast_report import cells
from tools.qa.contrast_run import Capture, readings
from tools.qa.display import Desktop
from tools.qa.f2a import mica_verdict
from tools.qa.final_levels import latency_evidence
from tools.qa.geometry import dock_text_format, project_box
from tools.qa.live_batch import bar_fraction, restyle_time
from tools.qa.live_drag import NativePointer
from tools.qa.qt_observer import page_name
from tools.qa.recovery_checks import appearance_outcome
from tools.qa.run import app_command, arguments, assess, glass_insets, manual_review, measure
from tools.qa.settings_checks import activate_settings
from tools.qa.soak import Workload, target_point
from tools.qa.soak_v3 import exercise, service
from tools.qa.widget_checks import inspect_menu, menu_path, restore_from_dock


class ContrastTests(unittest.TestCase):
    def test_dock_text_format_records_the_clock_weight_override(self):
        body = {"size": 13, "weight": 400}
        caption = {"size": 11, "weight": 500}
        self.assertEqual(dock_text_format(body, 26, weight=300), (26, 300))
        self.assertEqual(dock_text_format(caption), (11, 500))

    def test_mica_requires_in_place_foreground_type_two_samples_at_the_verified_scale(self):
        dark = {"rgb": [20, 30, 40], "foreground": True, "type": 2, "scale_verified": True,
                "box": (200, 100, 300, 120)}
        light = {**dark, "rgb": [19, 30, 42]}
        self.assertEqual(mica_verdict(light, dark), {"shift_rgb": 2, "pass": True})
        for invalid in ({"rgb": [19, 30, 41.99]}, {"foreground": False}, {"type": 1},
                        {"scale_verified": False}, {"box": (200, 101, 300, 121)}):
            with self.subTest(invalid=invalid):
                self.assertFalse(mica_verdict({**light, **invalid}, dark)["pass"])

    def test_c1_excludes_shell_icons_and_uses_chart_threshold(self):
        clean = Image.new("RGB", (60, 12), "white")
        frame = clean.copy()
        draw = ImageDraw.Draw(frame)
        for x, gray in ((0, 140), (12, 140), (24, 140), (36, 148), (48, 149)):
            draw.rectangle((x + 2, 4, x + 9, 7), fill=(gray,) * 3)
        observed = {
            "lines": [(0, 0, 12, 12, "Text", 12, 400, (140, 140, 140, 1))],
            "icons": [("glyph", 12, 0, 12, 12, "\ue713", 12, (140, 140, 140, 1)),
                      ("shell", 24, 0, 12, 12, "app.exe"),
                      ("shell", 60, 0, 12, 12, "file.txt")],
            "charts": [(36, 0, 12, 12, "good"), (48, 0, 12, 12, "low")],
        }

        result = readings(frame, clean, observed)

        self.assertEqual([(row["kind"], row["minimum_ratio"], row["pass"]) for row in result],
                         [("text", 4.5, False), ("glyph", 4.5, False),
                          ("chart", 3.0, True), ("chart", 3.0, False)])

    def test_v16_composites_theme_alpha_over_the_ring_and_keeps_ink_peak(self):
        clean = Image.new("RGB", (34, 30), "#e0e0e0")
        ImageDraw.Draw(clean).rectangle((12, 11, 20, 18), fill="#b0b0b0")
        frame = clean.copy()
        draw = ImageDraw.Draw(frame)
        draw.rectangle((12, 11, 20, 18), fill="#969696")
        # Neighboring glyph strokes overlap the sampling ring.
        draw.rectangle((8, 7, 10, 22), fill="#101010")
        draw.rectangle((22, 7, 24, 22), fill="#101010")
        observed = {"lines": [(12, 10, 9, 10, "Text", 16, 400, (0, 0, 0, .8))], "icons": []}
        row, = readings(frame, clean, observed)
        self.assertEqual(row["ink_box"], (12, 11, 21, 19))
        self.assertEqual(row["background_rgb"], [224, 224, 224])
        self.assertLess(row["samples"], 126)
        self.assertAlmostEqual(row["ratio"], contrast.ratio((44.8,) * 3, (224,) * 3))
        self.assertAlmostEqual(row["ink_peak"]["ratio"], contrast.ratio((150,) * 3, (176,) * 3))
        self.assertTrue(row["pass"])
        self.assertFalse(row["ink_peak"]["pass"])

    def test_v16_requires_unpainted_ring_pixels(self):
        clean = Image.new("RGB", (20, 20), "white")
        frame = Image.new("RGB", clean.size, "black")
        observed = {"lines": [(4, 4, 12, 12, "Text", 12, 400, (0, 0, 0, 1))], "icons": []}
        row, = readings(frame, clean, observed)
        self.assertIsNone(row["ratio"])
        self.assertEqual(row["reason"], "no clean pixels in the background ring")
        self.assertEqual(row["ink_peak"]["ratio"], 21)

    def test_c1_report_requires_all_seven_settings_pages(self):
        condition = {"scale": "100", "appearance": "Light", "wallpaper": "light", "surface": "settings"}
        draw = {"kind": "text", "ratio": 5.0, "pass": True,
                "ink_peak": {"ratio": 3.0, "pass": False}, "native": {"ratio": 4.6, "pass": True}}
        captures = [{**condition, "page": page, "scale_verified": True, "draws": [draw]}
                    for page in range(6)]
        matrix = list(cells({"captures": captures}))
        settings = next(row for row in matrix if row["key"] == ("100", "Light", "light", "settings"))
        self.assertEqual(len(matrix), 192)
        self.assertEqual(settings["missing_captures"], 1)
        self.assertEqual(settings["primary"][1:], (0, 0))
        self.assertEqual(settings["peak"][1:], (6, 0))

    def test_c1_rejects_a_frame_if_a_different_window_covers_the_surface(self):
        desktop = Mock(spec=Desktop)
        desktop.root_at.side_effect = [40, 41]
        capture = Capture(desktop, None, None)
        self.assertIsNone(capture.visible_frame(40, (10, 20, 50, 60), 0))
        desktop.grab.assert_called_once_with((10, 20, 50, 60))

    def test_settings_page_names_include_quick_setup_and_legacy_pages(self):
        self.assertEqual([page_name(index) for index in range(-1, 6)], [
            "quickSetupPage", "appearancePage", "dockPage", "widgetPage",
            "clockPage", "startupPage", "searchPage",
        ])

    def test_level_bar_fraction_uses_content_width_inside_shadow_gutters(self):
        panel = SimpleNamespace(PAD=16, ICON=24, GAP=12)
        frame = Image.new("RGB", (368, 136), "#171a1f")
        ImageDraw.Draw(frame).rectangle((92, 67, 263, 69), fill=(138, 180, 248))
        island = (100, 100, 468, 236)
        self.assertAlmostEqual(bar_fraction(frame, island, island, panel, (138, 180, 248), 40),
                               172 / 220, places=4)
        self.assertIsNone(bar_fraction(frame, (100, 100, 467, 236), island, panel, (138, 180, 248), 40))

    def test_restyle_timing_ignores_a_transient_match(self):
        before = Image.new("RGB", (12, 12), "#171a1f")
        after = Image.new("RGB", (12, 12), "#f8f8f8")
        self.assertEqual(restyle_time(before, [(100, after), (120, before), (160, after), (180, after)]), 160)
        self.assertIsNone(restyle_time(before, [(100, before), (120, before)]))

    def test_wcag_uses_linearized_srgb_and_unrounded_threshold(self):
        self.assertEqual(contrast.ratio((255, 255, 255), (0, 0, 0)), 21)
        self.assertEqual(contrast.ratio((25, 50, 75), (25, 50, 75)), 1)
        clean = np.full((12, 16, 3), 255, dtype=np.uint8)
        for gray, expected in ((118, True), (119, False)):
            with self.subTest(gray=gray):
                ink = clean.copy()
                ink[3:9, 5:11] = gray
                self.assertEqual(contrast.measure(ink, clean)["pass"], expected)

    def test_uses_local_composited_background_in_both_polarities(self):
        for levels, ink_gray in ((np.arange(208, 232), 42), (np.arange(24, 48), 219)):
            with self.subTest(ink_gray=ink_gray):
                clean = np.broadcast_to(levels[None, :, None], (12, 24, 3)).copy()
                ink = clean.copy()
                ink[4:8, 2:22] = ink_gray
                ink[3, 2:22] = (levels[2:22, None] + ink_gray) // 2
                expected = np.quantile(contrast.ratio(ink[4:8, 2:22], clean[4:8, 2:22]), 0.1)
                reading = contrast.measure(ink, clean)
                self.assertEqual(reading["samples"], 80)
                self.assertAlmostEqual(reading["ratio"], expected)
                self.assertTrue(reading["pass"])

    def test_identical_and_misaligned_images_do_not_pass(self):
        image = np.full((8, 8, 3), 16, dtype=np.uint8)
        self.assertIsNone(contrast.measure(image, image)["ratio"])
        with self.assertRaises(ValueError):
            contrast.measure(image, image[:4])

    def test_nearly_opaque_antialiasing_does_not_lower_stroke_ratio(self):
        clean = np.full((16, 18, 3), 24, dtype=np.uint8)
        ink = clean.copy()
        ink[3:13, 5:13] = 232
        ink[4:12, 6:12] = 248
        reading = contrast.measure(ink, clean)
        self.assertEqual(reading["samples"], 48)
        self.assertAlmostEqual(reading["ratio"], contrast.ratio((248,) * 3, (24,) * 3))


class PixelTests(unittest.TestCase):
    def test_shell_sharpness_calibrates_against_the_same_source_artwork(self):
        alpha = np.zeros((28, 28), dtype=float)
        alpha[5:23, 7:21] = 255
        alpha[5:23, (6, 21)] = 100
        reference = np.dstack((alpha * .86, alpha * .9, alpha, alpha))
        padded = np.pad(reference, ((2, 2), (2, 2), (0, 0)))
        composed = padded[:, :, :3] + 48 * (1 - padded[:, :, 3:] / 255)
        image = Image.fromarray(np.rint(composed).astype(np.uint8))
        self.assertTrue(pixels.shell_sharpness(image, reference)["pass"])
        self.assertFalse(pixels.shell_sharpness(image.filter(ImageFilter.GaussianBlur(2)), reference)["pass"])

    def test_shell_fringe_handles_artwork_with_no_clear_exterior_inside_its_rect(self):
        reference = np.full((12, 12, 4), 255., dtype=float)
        reference[:, 0] = [80, 80, 80, 100]
        padded = np.pad(reference, ((2, 2), (2, 2), (0, 0)))
        capture = np.rint(padded[:, :, :3] + 55 * (1 - padded[:, :, 3:] / 255)).astype(np.uint8)
        good = pixels.shell_fringe(Image.fromarray(capture), reference)
        self.assertTrue(good["pass"])
        self.assertEqual(good["clear_exterior"]["samples"], 0)
        capture[5, 2] += 20
        self.assertFalse(pixels.shell_fringe(Image.fromarray(capture), reference)["pass"])

    def test_glyph_fringe_accepts_thin_strokes_separated_by_one_pixel(self):
        image = Image.new("RGB", (25, 25), "#303030")
        draw = ImageDraw.Draw(image)
        for x in (8, 10, 12):
            draw.line((x, 6, x, 18), fill="#e8e8e8")
        self.assertTrue(pixels.icon_fringe(image, "dark")["pass"])

    def rounded(self, antialias):
        size = (110, 90)
        scale = 8 if antialias else 1
        mask = Image.new("L", tuple(value * scale for value in size))
        ImageDraw.Draw(mask).rounded_rectangle(tuple(value * scale for value in (20, 20, 90, 75)),
                                               radius=20 * scale, fill=255)
        mask = mask.resize(size, Image.Resampling.BOX)
        outside = Image.new("RGB", size, (220, 210, 200))
        return Image.composite(Image.new("RGB", size, (35, 38, 40)), outside, mask), outside

    def test_corner_rejects_one_bit_and_accepts_coverage(self):
        smooth, background = self.rounded(True)
        hard, _ = self.rounded(False)
        good = pixels.corner(smooth, background, (20, 20), 20)
        bad = pixels.corner(hard, background, (20, 20), 20)
        self.assertTrue(good["pass"], good)
        self.assertFalse(bad["pass"], bad)
        self.assertEqual(bad["intermediate_fraction"], 0)

    def test_corner_rejects_colour_and_bright_rings(self):
        smooth, background = self.rounded(True)
        for colour, key in (((222, 40, 220), "fringe_rgb"), ((255, 255, 255), "halo_luma")):
            with self.subTest(key=key):
                bad = smooth.copy()
                for y in range(23, 36):
                    x = next(x for x in range(20, 40) if smooth.getpixel((x, y))[0] < 100)
                    bad.putpixel((x - 1, y), colour)
                result = pixels.corner(bad, background, (20, 20), 20)
                self.assertFalse(result["pass"], result)
                self.assertGreater(result[key], 23)

    def test_sharpness_rejects_blurred_edges(self):
        native = Image.new("RGB", (90, 50))
        draw = ImageDraw.Draw(native)
        for x in (12, 28, 45, 59, 75):
            draw.rectangle((x, 10, x + 5, 40), fill="white")
        self.assertTrue(pixels.sharpness(native, native)["pass"])
        self.assertFalse(pixels.sharpness(native.filter(ImageFilter.GaussianBlur(2)), native)["pass"])
        self.assertEqual(pixels.edge_profile(Image.new("RGB", (30, 40))), {"edges": 0})

    def test_glass_rejects_opaque_and_clear(self):
        stripe = np.tile((np.arange(128) % 10 < 3) * 65, (80, 1))
        fixtures = [Image.fromarray(np.uint8(stripe + value)).convert("RGB") for value in (140, 25)]
        blurred = [Image.blend(Image.new("RGB", source.size, (28, 32, 44)),
                               source.filter(ImageFilter.GaussianBlur(4)), 0.45) for source in fixtures]
        opaque = Image.new("RGB", fixtures[0].size, (28, 32, 44))
        self.assertTrue(pixels.glass(*zip(blurred, fixtures))["pass"])
        self.assertFalse(pixels.glass(*zip(fixtures, fixtures))["pass"])
        self.assertFalse(pixels.glass(*[(opaque, source) for source in fixtures])["pass"])

    def test_zoom_retains_exact_pixels(self):
        image = Image.new("RGB", (2, 1), "white")
        image.putpixel((1, 0), (0, 0, 0))
        result = pixels.zoom(image)
        self.assertEqual(result.size, (8, 4))
        self.assertEqual([result.getpixel((x, 0)) for x in range(8)], [(255, 255, 255)] * 4 + [(0, 0, 0)] * 4)

    def test_icon_fringe_accepts_correct_premultiplication_and_flags_both_polarities(self):
        coverage = Image.new("L", (240, 240))
        ImageDraw.Draw(coverage).ellipse((47, 49, 192, 190), fill=255)
        alpha = np.asarray(coverage.resize((30, 30), Image.Resampling.BOX), dtype=float)[:, :, None] / 255
        for tone, background, foreground, fringe in (
            ("light", (164, 170, 184), (210, 220, 194), (15, 12, 10)),
            ("dark", (45, 55, 57), (12, 20, 32), (238, 236, 230)),
        ):
            with self.subTest(tone=tone):
                premultiplied = alpha * np.array(foreground)
                composed = np.rint(premultiplied + (1 - alpha) * background).astype(np.uint8)
                good = pixels.icon_fringe(Image.fromarray(composed), tone)
                self.assertTrue(good["pass"], good)
                composed[15, 5] = fringe
                bad = pixels.icon_fringe(Image.fromarray(composed), tone)
                self.assertFalse(bad["pass"], bad)
                self.assertIn([5, 15], bad["points_xy"])

    def test_icon_fringe_does_not_treat_interior_artwork_as_an_outer_edge(self):
        image = Image.new("RGB", (32, 32), (140, 150, 160))
        draw = ImageDraw.Draw(image)
        draw.rectangle((5, 5, 26, 26), fill=(220, 205, 150))
        draw.rectangle((10, 10, 22, 18), fill=(140, 150, 160))
        draw.line((10, 19, 22, 19), fill=(20, 25, 30), width=1)
        self.assertTrue(pixels.icon_fringe(image, "light")["pass"])

    def test_shell_fringe_checks_alpha_and_clear_exterior_separately(self):
        center = np.zeros((20, 20, 4), dtype=float)
        center[4:16, 4:16] = [116, 120, 44, 128]
        center[5:15, 5:15] = [231, 188, 103, 255]
        center[5, 7] = [0, 98, 180, 255]  # Opaque blue within the pale art
        expected = np.pad(center, ((2, 2), (2, 2), (0, 0)))
        h, w = expected.shape[:2]
        backdrop = np.linspace(110, 160, w)[None, :, None] + np.linspace(0, 15, h)[:, None, None]
        screenshot = np.rint(expected[:, :, :3] + backdrop * (1 - expected[:, :, 3, None] / 255)).astype(np.uint8)

        good = pixels.shell_fringe(Image.fromarray(screenshot), center)
        self.assertTrue(good["pass"], good)
        self.assertGreater(good["fractional"]["samples"], 0)
        self.assertGreater(good["clear_exterior"]["samples"], 0)
        self.assertGreater(good["opaque_samples"], 0)

        # The two-pixel margin can contain host UI outside the shell draw.
        with_dot = screenshot.copy()
        with_dot[-2, 11] += 25
        self.assertTrue(pixels.shell_fringe(Image.fromarray(with_dot), center)["pass"])

        edged = screenshot.copy()
        edged[6, 6] -= 20
        bad_edge = pixels.shell_fringe(Image.fromarray(edged), center)
        self.assertFalse(bad_edge["pass"], bad_edge)
        self.assertEqual(bad_edge["fractional"]["points_xy"], [[6, 6]])
        self.assertEqual(bad_edge["clear_exterior"]["failures"], 0)

        halo = screenshot.copy()
        halo[5, 6] += 20
        bad_exterior = pixels.shell_fringe(Image.fromarray(halo), center)
        self.assertFalse(bad_exterior["pass"], bad_exterior)
        self.assertEqual(bad_exterior["clear_exterior"]["points_xy"], [[6, 5]])
        self.assertEqual(bad_exterior["fractional"]["failures"], 0)

    def test_shell_reference_uses_fractional_texel_areas_and_source_aspect(self):
        source = np.zeros((3, 3, 4), dtype=np.uint8)
        source[:, 1] = [22, 33, 66, 255]
        sample = pixels.shell_reference(source, 2)
        np.testing.assert_allclose(sample, np.tile([22, 11, 22 / 3, 85], (2, 2, 1)))
        source = np.full((2, 4, 4), 250, dtype=np.uint8)
        result = pixels.shell_reference(source, 8)
        self.assertEqual(result[3:5, 2:6, 3].sum(), 250 * 8)
        self.assertEqual(result[:, :, 3].sum(), 250 * 8)

    def test_missing_surface_matches_the_fixture(self):
        fixture = Image.new("RGB", (30, 30), "white")
        self.assertTrue(pixels.wallpaper_match(fixture.copy(), fixture))
        self.assertFalse(pixels.wallpaper_match(Image.new("RGB", fixture.size, "navy"), fixture))

    def test_settings_exterior_can_ignore_two_shadowed_corners(self):
        fixture = Image.new("RGB", (40, 40), "white")
        capture = fixture.copy()
        ImageDraw.Draw(capture).rectangle((0, 32, 39, 39), fill="#dddddd")
        bounds = (10, 10), (20, 20)
        self.assertGreater(pixels.exterior_error(capture, fixture, *bounds), 10)
        self.assertEqual(pixels.exterior_error(capture, fixture, *bounds, minimum_clear=2), 0)
        self.assertIsNone(pixels.exterior_error(capture, fixture, (0, 0), (30, 30), minimum_clear=2))

    def test_visible_body_offset_tracks_composited_edges(self):
        fixture = Image.new("RGB", (100, 100), "white")
        image = fixture.copy()
        ImageDraw.Draw(image).rectangle((24, 17, 82, 76), fill="navy")
        self.assertEqual(pixels.body_offset(image, fixture, (20, 20, 80, 80)), (4, -3))

    def test_small_surface_does_not_crash_the_matrix(self):
        image = Image.new("RGB", (100, 60), "white")
        row, interior = measure(None, image, image, (20, 20, 80, 40), "island-compact", 2,
                                None, "short-surface", {})
        self.assertFalse(row["valid"])
        self.assertIsNone(interior)

    def test_compact_island_preserves_one_full_stripe_tile_after_filtering(self):
        self.assertEqual(glass_insets("island-compact", 40, 1, {}), (18, 8))
        self.assertEqual(glass_insets("island-compact", 80, 2, {}), (36, 24))
        self.assertEqual(glass_insets("island-expanded", 200, 1, {}), (12, 12))
        pattern = np.tile((np.arange(200) % 10 < 3) * 65 + 100, (40, 1))
        fixture = Image.fromarray(pattern.astype(np.uint8)).convert("RGB").crop((18, 8, 182, 32))
        blurred = fixture.filter(ImageFilter.GaussianBlur(3))
        self.assertGreater(pixels.stripe_transfer(blurred, fixture)["tiles"], 0)


class ReviewDetectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = json.loads((Path(__file__).resolve().parents[1] / "contracts/tokens.json").read_text())

    def test_flat_depth_distinguishes_missing_layers_and_bad_padding(self):
        raster = np.full((144, 160), 128, dtype=float)
        box = (20, 20, 140, 100)
        base = 62
        sheen = np.maximum(0, .06 * (1 - np.arange(80) / 32))
        raster[20:100, 20:140] = (base + (255 - base) * sheen)[:, None]
        raster[20, 20:140] += (255 - raster[20, 20:140]) * .18
        raster[99, 20:140] = base + (255 - base) * .04
        ambient = np.maximum(0, 20 - np.arange(44) * .75)
        ambient[:2] += [10, 4]
        raster[100:, 20:140] -= ambient[:, None]

        def detect(values, padding=16):
            image = Image.fromarray(np.rint(values).astype(np.uint8)).convert("RGB")
            return review_pixels.depth(image, Image.new("RGB", image.size, "#808080"),
                                       box, 1, self.design, padding, True)

        good = detect(raster)
        self.assertTrue(good["pass"], good)
        bad = raster.copy()
        bad[20:100, 20:140] = base
        bad[102:, :] = 128
        verdict = detect(bad, padding=9)
        for part in ("border", "sheen", "shadow", "padding"):
            self.assertFalse(verdict[part + "_pass"], verdict)

    def test_radius_is_fitted_from_pixels_at_both_scales(self):
        for scale in (1, 2):
            for radius in (16, 18, 20, 22, 25):
                with self.subTest(scale=scale, radius=radius):
                    size = (110 * scale, 95 * scale)
                    mask = Image.new("L", tuple(d * 8 for d in size))
                    box = tuple(d * scale for d in (14, 14, 95, 80))
                    ImageDraw.Draw(mask).rounded_rectangle(tuple(p * 8 for p in box), radius * scale * 8, fill=255)
                    bg = Image.new("RGB", size, "#808080")
                    frame = Image.composite(Image.new("RGB", size, "#303030"), bg,
                                            mask.resize(size, Image.Resampling.BOX))
                    measured = review_pixels.arc_radius(frame, box, scale, 20, background=bg)
                    self.assertEqual(measured["pass"], radius == 20, measured)
                    self.assertAlmostEqual(measured["radius_dip"], radius, delta=1)
                    if radius in (18, 20, 22):
                        expected = review_pixels.arc_radius(frame, box, scale, radius, background=bg)
                        self.assertTrue(expected["pass"], expected)

    def test_icon_policy_rejects_letters_and_unicode_stand_ins(self):
        self.assertTrue(review_pixels.private_use("\ue721"))
        for value in ("x", "×", "⌄", "✅", "", None):
            self.assertFalse(review_pixels.private_use(value), value)

    def test_clock_type_matches_weight_tabular_and_caption_roles(self):
        rows = [dict(value="10:54", size=40, weight=300, role="text_primary", tabular=True),
                dict(value="MONDAY", size=11, weight=500, role="text_secondary", tabular=False)]
        self.assertTrue(review_pixels.clock_type(rows, self.design))
        rows[0]["weight"] = 400
        self.assertFalse(review_pixels.clock_type(rows, self.design))

    def test_motion_rejects_stutter_abrupt_changes_and_out_of_range_duration(self):
        good = [(step * 10, min(1, step / 15)) for step in range(20)]
        self.assertTrue(review_pixels.motion(good, 10)["pass"])
        edge = [(step * 10, min(1, step / 11)) for step in range(16)]
        self.assertTrue(review_pixels.motion(edge, 10)["duration_pass"])
        short = [(step * 10, min(1, step / 10)) for step in range(16)]
        self.assertFalse(review_pixels.motion(short, 10)["duration_pass"])
        self.assertFalse(review_pixels.motion(good[1:], 10)["pass"])
        steady = [(stamp, .25 if 4 <= i <= 7 else progress) for i, (stamp, progress) in enumerate(good)]
        self.assertFalse(review_pixels.motion(steady, 10)["pass"])
        self.assertFalse(review_pixels.motion([(stamp * 2, progress) for stamp, progress in good], 20)["pass"])
        self.assertFalse(review_pixels.motion([(0, 0), (10, 0), (20, 1), (30, 1)], 10)["pass"])

    def test_motion_distinguishes_missing_captures_from_unchanged_frames(self):
        regular = [(step * 10, min(1, step / 15)) for step in range(20)]
        missed = [sample for step, sample in enumerate(regular) if step not in (5, 6)]
        held = [(stamp, 4 / 15 if step in (5, 6) else progress)
                for step, (stamp, progress) in enumerate(regular)]
        scores = [review_pixels.motion(rows, 10) for rows in (missed, held)]
        self.assertEqual([(row["capture_gap_count"], row["stutter_gaps"]) for row in scores], [(1, 0), (0, 1)])
        self.assertEqual([row["pass"] for row in scores], [True, False])

    def test_motion_calibrates_trimmed_progress_against_design_easing(self):
        easing = self.design["motion"]["easing"]
        u = np.linspace(0, 1, 1001)
        x = 3 * (1 - u) ** 2 * u * easing[0] + u ** 3
        y = 3 * (1 - u) * u ** 2 + u ** 3
        stamps = np.arange(24) * 7
        samples = list(zip(stamps, np.interp(stamps / 120, x, y)))
        self.assertFalse(review_pixels.motion(samples, 7)["duration_pass"])
        self.assertTrue(review_pixels.motion(samples, 7, easing=easing)["duration_pass"])

    def test_motion_applies_refresh_tolerance_after_estimating_full_duration(self):
        easing = self.design["motion"]["easing"]
        samples = [(step * 10, min(1, step / 14)) for step in range(18)]
        outcome = review_pixels.motion(samples, 10, easing=easing)
        for measured, expected in zip(outcome["threshold_crossings_ms"], (2.8, 137.2)):
            self.assertAlmostEqual(measured, expected)
        self.assertGreater(outcome["estimated_full_duration_ms"], 180)
        self.assertTrue(outcome["duration_pass"])
        longer = [(step * 11, progress) for step, (_, progress) in enumerate(samples)]
        self.assertFalse(review_pixels.motion(longer, 11, easing=easing)["duration_pass"])

    def test_motion_does_not_count_uncaptured_parts_of_threshold_frames(self):
        easing = self.design["motion"]["easing"]
        samples = [(0, 0), (14, 0), (35, .19), (49, .45), (70, .68),
                   (90, .77), (111, .87), (125, .93), (146, .979), (167, .995), (187, 1)]
        result = review_pixels.motion(samples, 7, easing=easing)
        self.assertEqual(result["duration_ms"], 153)
        self.assertTrue(result["duration_pass"])
        self.assertGreater(result["capture_gap_count"], 0)

    def test_typography_checks_the_active_mode_label_token_with_v2_fallback(self):
        legacy = {key: value for key, value in self.design.items() if key != "modes"}
        design = {**legacy, "modes": {"dark": {"label": [255, 255, 255, .66]}}}
        style = design["type"]["label"]
        label = dict(style, value="Artist", role="label", alpha=168 / 255)
        self.assertTrue(review_pixels.type_contrast([label], design)["pass"])
        label["alpha"] = design["color"]["label"][3]
        self.assertFalse(review_pixels.type_contrast([label], design)["pass"])
        self.assertTrue(review_pixels.type_contrast([label], legacy)["pass"])

    def test_alignment_raster_outline_excludes_neutral_shadows(self):
        from tools.qa.frame_checks import image_box

        image = Image.new("RGB", (120, 100), (128,) * 3)
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 109, 89), fill=(62,) * 3)
        draw.rounded_rectangle((20, 18, 99, 77), radius=10, fill=(61, 65, 71))
        self.assertEqual(image_box(image, 128), [20, 18, 80, 60])

    def test_recovery_requires_completed_actions_defaults_and_unrelated_preference(self):
        defaults = {"theme": "Midnight", "dock_thickness": 56}
        after = {**defaults, "clock_seconds": True}
        self.assertTrue(appearance_outcome(after, defaults, 3, True)["pass"])
        self.assertFalse(appearance_outcome(after, defaults, 2, True)["pass"])
        self.assertFalse(appearance_outcome({**after, "theme": "Violet"}, defaults, 3, True)["pass"])
        self.assertFalse(appearance_outcome({**after, "clock_seconds": False}, defaults, 3, True)["pass"])
        self.assertFalse(appearance_outcome(after, defaults, 3, False)["pass"])

    def test_taskbar_probe_replays_journal_when_launch_fails(self):
        before = [1, {"Shell_TrayWnd": True}]
        snapshot = {"state": before[0], "bars": before[1], "hide": True}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            journal = root / "taskbar-local/GlassDesk/taskbar-v09-recovery.json"
            env = {"LOCALAPPDATA": str(root / "real-local")}

            def failed_launch(*_args):
                recovery_checks.write(journal, snapshot)
                raise RuntimeError("overlay startup failed")

            def restore(_target, isolated_env, args):
                self.assertEqual(Path(isolated_env["LOCALAPPDATA"]), root / "taskbar-local")
                self.assertIn("t.restore_now()", args[-1])
                self.assertEqual(recovery_checks.read(journal), snapshot)
                journal.unlink()

            def state(_target, _env):
                if journal.exists():
                    raise OSError("Explorer state read failed before recovery")
                return before

            with (patch.object(runtime, "launch", side_effect=failed_launch),
                  patch.object(recovery_checks, "taskbar_state", side_effect=state),
                  patch.object(recovery_checks, "child", side_effect=restore) as child):
                with self.assertRaisesRegex(RuntimeError, "overlay startup failed"):
                    recovery_checks.restore_taskbar(None, root, None, env, root, root)
            child.assert_called_once()
            self.assertFalse(journal.exists())

    def test_alignment_needs_movement_and_rejects_one_bad_or_missing_frame(self):
        frames = [[[x, 4, 218, 112]] * 4 for x in range(5)]
        self.assertTrue(review_pixels.alignment(frames)["pass"])
        self.assertFalse(review_pixels.alignment(frames[:1] * 5)["pass"])
        frames[3] = [*frames[3][:3], [9, 4, 218, 112]]
        verdict = review_pixels.alignment(frames)
        self.assertFalse(verdict["pass"])
        self.assertEqual(verdict["max_error_px"], 6)
        frames[3] = []
        self.assertFalse(review_pixels.alignment(frames)["pass"])


class HarnessTests(unittest.TestCase):
    def test_sendinput_chord_batches_key_down_and_reverse_release(self):
        pointer = object.__new__(NativePointer)
        pointer._send = Mock()
        pointer.chord((0x11, 0x12, 0x47))
        self.assertEqual(
            [(event.type, event.data.keyboard.key, event.data.keyboard.flags)
             for event in pointer._send.call_args.args],
            [(1, 0x11, 0), (1, 0x12, 0), (1, 0x47, 0),
             (1, 0x47, 2), (1, 0x12, 2), (1, 0x11, 2)],
        )

    def test_final_level_latency_requires_complete_matrix_and_unrounded_size_aware_onset(self):
        matrix = [
            {"phase": phase, "popup_ms": 150.0}
            for phase, count in (("first-after-start", 3), ("after-hide", 21),
                                 ("before-mid-morph", 3), ("mid-morph", 3))
            for _ in range(count)
        ]
        follow_up = [{"phase": "mid-morph", "popup_ms": 195.0, "moving_bar_ms": 150.0}
                     for _ in range(3)]
        reading = latency_evidence(matrix, follow_up)
        self.assertTrue(reading["matrix_pass"])
        self.assertTrue(reading["follow_up_pass"])

        follow_up[1]["moving_bar_ms"] = 150.0001
        reading = latency_evidence(matrix[:-1], follow_up)
        self.assertFalse(reading["matrix_pass"])
        self.assertFalse(reading["follow_up_pass"])
        self.assertEqual(reading["follow_up_samples_ms"], [150.0, 150.0001, 150.0])

    def test_dock_menu_checks_for_occlusion_after_the_pointer_move(self):
        desktop, app = Mock(), Mock()
        app.window.return_value = 99
        app.windows.return_value = {}
        desktop.root_at.side_effect = lambda _: 42 if desktop.move_pointer.called else 99
        state = {"position": [20, 40, 100, 50], "scale": 1,
                 "hits": [[12, 10, 28, 30, "control:settings", True]]}
        with (patch("tools.qa.widget_checks.geometry", return_value=state),
              patch("tools.qa.widget_checks.time.sleep")):
            result = restore_from_dock(desktop, app, None, None, "clock")
        desktop.move_pointer.assert_called_once_with(40, 60)
        desktop.button.assert_not_called()
        self.assertFalse(result["dock_hit_verified"])
        self.assertFalse(result["dock_restore"])

    def test_settings_waits_for_an_owned_click_target_and_foreground(self):
        desktop = Mock()
        desktop.root_at.side_effect = [42, 99, 99]
        desktop.foreground.side_effect = [42, 42, 99]
        activate_settings(desktop, 99, (100, 200))
        desktop.raise_window.assert_called_once_with(99)
        self.assertEqual(desktop.activate.call_args_list, [call(99, (100, 200))] * 2)

    def test_native_drag_cancels_before_release_if_target_becomes_occluded(self):
        pointer = Mock()
        pointer.require_target.side_effect = [None, None, RuntimeError("occluded")]
        with patch("tools.qa.live_drag.time.sleep"), self.assertRaisesRegex(RuntimeError, "occluded"):
            NativePointer.drag(pointer, 100, (20, 30), 200, (500, 600))
        self.assertEqual(pointer.require_target.call_count, 3)
        self.assertEqual(pointer.move.call_args.args, ((500, 600),))
        self.assertEqual([entry[0] for entry in pointer.mock_calls[-2:]], ["key", "mouse"])
        pointer.key.assert_called_once_with(0x1B)
        self.assertEqual(pointer.mouse.call_args.args, (4,))

    def test_settings_uses_physical_dpi_for_native_corner_at_forced_qt_scale(self):
        frame = Image.new("RGB", (440, 300), "#808080")
        background = frame.copy()
        body = (25, 25, 415, 275)
        ImageDraw.Draw(frame).rectangle(body, fill="#303030")
        desktop = Mock()
        desktop.glyph.return_value = Image.new("RGB", (32, 32))
        with TemporaryDirectory() as directory, patch.object(pixels, "corner", return_value={}) as corner:
            measure(desktop, frame, background, body, "settings", 2, Path(directory), "settings", {}, window_dpi=96)
        corner.assert_called_once_with(frame, background, (25, 25), 8)

    def test_flat_fixture_can_lock_widget_resize_grips(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "widget.json"
            runtime.profile(path, only_widget="clock", lock_widgets=True)
            self.assertEqual(json.loads(path.read_text())["widget_layout"]["Clock"],
                             {"show": True, "locked": True})

    def test_scene_projects_press_and_hover_before_the_root_transform(self):
        interaction = Mock(center_point=(150, 100, 0), offset=(0, -2, 0), scale=(.98, .98, 1))
        root = Mock(center_point=(0, 0, 0), offset=(5, 10, 0), scale=(2, 2, 1))
        self.assertEqual(project_box((50, 50), (200, 100), (interaction, root)), [109, 108, 392, 196])

    def test_warm_open_posts_close_then_open_for_each_trial_on_the_same_window(self):
        app = Mock()
        app.window.return_value = 123
        events = []
        app.desktop.post.side_effect = lambda *args: events.append(args) or True

        def record_open(_, __):
            events.append("stable")
            return len(events)

        with (patch.object(runtime.time, "sleep"), patch.object(runtime, "visible_overlays", return_value={}),
              patch.object(runtime, "stable_open", side_effect=record_open)):
            reading = runtime.warm_open_times(app)
        hotkey = (123, 0x0312, 1, (0x47 << 16) | 3)
        self.assertEqual(events, [hotkey, hotkey, "stable"] * 10)
        self.assertEqual(reading, {"samples_ms": list(range(3, 31, 3)), "median_ms": 16.5})

    def test_menu_probe_ignores_other_popup_and_uses_native_indices(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "menus.jsonl"
            tray = {"source": "tray", "items": [{"index": 0, "label": "Settings", "enabled": True}]}
            dock = {"source": "dock", "items": [
                {"index": 4, "label": "Show widget", "enabled": True, "children": [
                    {"index": 2, "label": "Clock", "enabled": True},
                ]},
            ]}

            def open_menu():
                path.write_text("\n".join(map(json.dumps, (tray, dock))) + "\n", encoding="utf-8")

            self.assertEqual(menu_path(inspect_menu(path, "dock", open_menu), ("Show widget", "Clock")),
                             [4, 2])

    def test_external_settings_can_take_its_own_flags(self):
        with TemporaryDirectory() as folder:
            profile = Path(folder) / "settings.json"
            args = arguments(["--worktree", ".", "--out", folder, "--settings-cmd", "settings.exe",
                              "--profile", "{settings}"])
            self.assertEqual(app_command(args, profile, True), ["settings.exe", "--profile", str(profile)])

    def test_restoration_attempts_both_changes_after_failed_capture(self):
        desktop = Mock(spec=Desktop)
        original = Mock()
        original.resolve.return_value = original
        desktop.scale.return_value = 100
        desktop.wallpaper.return_value = original
        desktop.wallpaper_mode.return_value = 3
        with self.assertRaisesRegex(ValueError, "capture failed"):
            with Desktop.restore_after(desktop, original):
                raise ValueError("capture failed")
        desktop.set_scale.assert_called_once_with(100)
        desktop.set_wallpaper.assert_called_once_with(original)
        desktop.restore_wallpaper_mode.assert_called_once_with(3)

    def test_restoration_verifies_wallpaper_mode(self):
        desktop = Mock(spec=Desktop)
        original = Mock()
        original.resolve.return_value = original
        desktop.scale.return_value = 100
        desktop.wallpaper.return_value = original
        desktop.wallpaper_mode.side_effect = [3, 0]
        with self.assertRaisesRegex(RuntimeError, "background mode"):
            with Desktop.restore_after(desktop, original):
                pass
        self.assertEqual(desktop.method_calls[2:4], [
            call.set_wallpaper(original), call.restore_wallpaper_mode(3),
        ])

    def test_restoration_attempts_wallpaper_after_scale_error(self):
        desktop = Mock(spec=Desktop)
        original = Mock()
        original.resolve.return_value = original
        desktop.set_scale.side_effect = OSError("scale restore failed")
        with self.assertRaisesRegex(OSError, "scale restore failed"):
            with Desktop.restore_after(desktop, original):
                pass
        desktop.set_wallpaper.assert_called_once_with(original)

    def test_trend_requires_sustained_growth(self):
        samples = [{"seconds": n * 10, **{key: 10 for key in runtime.LEAK_LIMITS},
                    "rss_mib": 30 + n / 3, "threads": 2 if n < 30 else 15}
                   for n in range(61)]
        trends = runtime.trends(samples)
        self.assertTrue(trends["rss_mib"]["leak"])
        self.assertFalse(trends["threads"]["leak"])
        self.assertFalse(trends["windows"]["leak"])

    def test_trend_reports_the_two_slope_readings_used_by_the_gate(self):
        samples = [{"seconds": n * 60, **dict.fromkeys(runtime.LEAK_LIMITS, 0),
                    "rss_mib": 100 + 0.1 * n + max(0, n - 4) * 3}
                   for n in range(10)]
        rss = runtime.trends(samples)["rss_mib"]
        self.assertAlmostEqual(rss["half_per_minute"][0], 0.1)
        self.assertAlmostEqual(rss["half_per_minute"][1], 3.1)
        self.assertGreater(rss["per_minute"], rss["limit"])
        self.assertFalse(rss["leak"])

    def test_soak_runs_workload_between_samples_without_touching_the_final_sample(self):
        elapsed = 0
        events = []
        progress = StringIO()
        app = Mock()
        metrics = dict.fromkeys(runtime.LEAK_LIMITS, 1)

        def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds

        def snapshot():
            events.append("sample")
            return metrics

        app.snapshot.side_effect = snapshot
        with (patch.object(runtime.time, "sleep", side_effect=sleep),
              patch.object(runtime.time, "monotonic", side_effect=lambda: elapsed)):
            result = runtime.soak(app, 0.5, progress=progress, exercise=lambda: events.append("exercise"))
        self.assertEqual(events, ["sample", "exercise"] * 3 + ["sample"])
        self.assertEqual([json.loads(line)["seconds"] for line in progress.getvalue().splitlines()],
                         [0, 10, 20, 30])
        self.assertIsNone(result["error"])

    def test_soak_hit_target_converts_dips_relative_to_the_painted_body(self):
        row = {"position": [300, 200, 240, 120], "scale": 1.5}
        track = [20, 10, 100, 26, "'music-track'"]
        self.assertEqual(target_point(row, track, 0.75), (420, 227))

    def test_search_prompt_pair_does_not_treat_the_moving_caret_as_ink(self):
        desktop = Mock()
        row = {"query": "", "edit": 42, "position": [10, 20, 40, 24],
               "prompt": [2, 2, 30, 16, "Search prompt", 8, 400, [1, 1, 1, 1]]}

        def type_char(_hwnd, _message, char, _repeat):
            row["query"] = " " if char == ord(" ") else ""
            return True

        desktop.post.side_effect = type_char
        before = Image.new("RGB", (40, 24), "black")
        without_prompt = before.copy()
        ImageDraw.Draw(before).line((3, 4, 3, 14), fill="white")
        ImageDraw.Draw(without_prompt).line((7, 4, 7, 14), fill="white")
        with TemporaryDirectory() as folder:
            capture = Capture(desktop, None, Path(folder))
            with (patch.object(capture, "observe", side_effect=lambda _: dict(row)),
                  patch.object(capture, "visible_frame", side_effect=[before, without_prompt, before])):
                draw, = capture.search_prompt(11, "prompt")
        self.assertIsNone(draw["ratio"])
        self.assertEqual(draw["reason"], "fewer than three changed pixels")
        self.assertEqual(row["query"], "")
        self.assertEqual(desktop.post.call_args_list, [
            call(42, 0x0102, ord(" "), 1), call(42, 0x0102, 8, 1),
        ])

    def test_soak_shelf_checks_the_reference_and_clears_the_store(self):
        desktop = Mock()
        panel = Mock()
        host = desktop.island_controller
        host._panels = {"shelf": panel}
        host.current.return_value = "shelf"
        panel.paths = []
        with self.assertRaisesRegex(RuntimeError, "fixture reference"):
            exercise(desktop, "shelf", "fixture.txt")
        panel.paths = ["fixture.txt"]
        self.assertEqual(exercise(desktop, "shelf", "fixture.txt"), {"action": "shelf"})
        panel.clear.side_effect = lambda _host: panel.paths.clear()
        panel.store.load.return_value = ["fixture.txt"]
        with self.assertRaisesRegex(RuntimeError, "left references"):
            exercise(desktop, "dismiss", "shelf")
        host.hide.assert_not_called()
        panel.store.load.return_value = []
        exercise(desktop, "dismiss", "shelf")
        host.hide.assert_called_once_with("shelf")

    def test_soak_retries_a_locked_workload_request(self):
        desktop, state = Mock(), Mock()
        request, reply, pending = Mock(), Mock(), Mock()
        pending.exists.return_value = False
        state.with_suffix.side_effect = {".workload": request, ".reply": reply, ".pending": pending}.__getitem__
        request.read_text.side_effect = [PermissionError, '["settings", null]']
        service(desktop, state)
        desktop.open_settings.assert_not_called()
        service(desktop, state)
        desktop.open_settings.assert_called_once_with()
        pending.replace.assert_called_once_with(reply)

    def test_soak_retries_when_windows_temporarily_locks_the_observer_state(self):
        path = Mock()
        path.read_text.side_effect = [PermissionError, '{"5": {"position": [6, 7, 8, 9]}}']
        workload = Workload(Mock(), path, Mock(), StringIO(), Mock())
        with patch("tools.qa.widget_checks.time.sleep"):
            position = workload.expect(lambda: workload.row(5), "missing position")
        self.assertEqual(position["position"], [6, 7, 8, 9])

    def test_partial_run_does_not_pass_acceptance_gate(self):
        outcomes = assess({"captures": [], "glass": [], "surfaces": ["clock"], "tests_exit_code": 0,
                           "idle": {"cpu_percent": 0.1, "logical_cpus": 16, "ram_mib": 120,
                                    "sample_seconds": 20}})
        self.assertEqual(len(outcomes), 15)
        self.assertEqual([row["criterion"] for row in outcomes if row["status"] == "PASS"], [10])

    def test_mica_requires_a_live_type_and_colour_shift_at_both_fixture_tones(self):
        captures = []
        for tone, rgb, backdrop in (("light", [45, 43, 44], 2), ("dark", [41, 41, 41], 2)):
            captures.append({"scale": "100", "wallpaper": tone, "surface": "settings",
                             "mica_type": backdrop, "mica_rgb": rgb, "dpi": 96, "valid": False,
                             "mica_foreground": True})
        result = {"captures": captures, "glass": [], "surfaces": ["settings"]}
        assess(result)
        self.assertTrue(result["mica"][0]["pass"])
        captures[1]["mica_foreground"] = False
        assess(result)
        self.assertFalse(result["mica"][0]["pass"])
        captures[1]["mica_foreground"] = True
        captures[1]["mica_type"] = 3
        assess(result)
        self.assertFalse(result["mica"][0]["pass"])
        captures[1].update(mica_type=2, mica_rgb=[45, 43, 44])
        assess(result)
        self.assertFalse(result["mica"][0]["pass"])

    def test_clip_radius_checks_the_rounded_geometry_and_render_request(self):
        reading = review_pixels.clip_radius([40, 40], 2, 20, 20)
        self.assertTrue(reading["pass"])
        self.assertAlmostEqual(reading["radius_dip"], 20)
        self.assertFalse(review_pixels.clip_radius([40, 48], 2, 20, 20)["pass"])
        self.assertFalse(review_pixels.clip_radius([40, 40], 2, 20, 18)["pass"])

    def test_manual_evidence_must_match_the_target_commit(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.json"
            path.write_text(json.dumps({"commit": "abc", "criteria": {"9": {
                "pass": True, "evidence": "checked Settings interactions"}}}), encoding="utf-8")
            self.assertTrue(manual_review(path, "abc")["9"]["pass"])
            with self.assertRaisesRegex(ValueError, "different commit"):
                manual_review(path, "def")


if __name__ == "__main__":
    unittest.main()
