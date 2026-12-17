"""Wallpaper matching tests and optional off-screen evidence export."""

from datetime import datetime
from math import prod
import os
from pathlib import Path
from queue import SimpleQueue
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import desktop_core
from settings_qt.quick_setup import PRESETS
import theme
import v08_widgets as widgets
import v09_settings as settings
import wallpaper_theme as wallpaper


FIXTURES = ROOT / "tools" / "qa" / "fixtures"
TEXT_ROLES = ("text_primary", "label", "icon", "text_secondary")


def contrast_plate(pixels, mode, opacity, tint):
    """Return the limiting backdrop and the wallpaper brush drawn over it."""
    edge = min if mode == "light" else max
    channel = edge(edge(pixel) for pixel in pixels)
    base = min(opacity, int(.85 * 255) / 255)
    material, alpha = theme._glass_brush(tint, base, theme._LINEAR[channel], mode, False)
    if mode == "light":
        channel = round(channel * prod(1 - layer["color"][3] for layer in theme._GLASS["shadow"]))
    return (channel,) * 3, material, alpha


def text_ratio(role, tint, plate, alpha, mode):
    glass = theme._over(tint, plate, alpha / 255)
    if mode == "light":
        glass = tuple(max(0, value - 2) for value in glass)
    else:
        glass = tuple(min(255, value + 2) for value in glass)
        *sheen, opacity = theme.sheen(mode)["top"]
        glass = theme._over(sheen, glass, opacity)
    if role in ("text_primary", "icon"):
        *hover, opacity = theme.color("control_fill_hover", mode)
        glass = theme._over(hover, glass, opacity)
    *ink, opacity = theme.color(role, mode)
    return wallpaper.contrast_ratio(theme._over(ink, glass, round(opacity * 255) / 255), glass)


def modeled_ratios(pixels, colors, opacity):
    mode = colors.mode
    edge = min if mode == "light" else max
    limit = edge(edge(pixel) for pixel in pixels)
    levels = range(limit, 256) if mode == "light" else range(limit + 1)
    transmission = prod(1 - layer["color"][3] for layer in theme._GLASS["shadow"])
    lowest = dict.fromkeys(TEXT_ROLES, float("inf"))
    for level in levels:
        brush, alpha = theme._glass_brush(colors.tint, opacity, theme._LINEAR[level], mode, False)
        backdrop = (round(level * transmission),) * 3
        for role in TEXT_ROLES:
            lowest[role] = min(lowest[role], text_ratio(role, brush, backdrop, alpha, mode))
    return lowest


def signature(path):
    stat = path.stat()
    return path, stat.st_mtime_ns, stat.st_size


def saturated_fixture(path):
    image = Image.new("RGB", (480, 270), "#145846")
    draw = ImageDraw.Draw(image)
    draw.ellipse((-110, 130, 530, 600), fill="#0b3531")
    draw.polygon(((340, 0), (480, 0), (480, 165), (285, 94)), fill="#ff4351")
    draw.ellipse((40, 37, 93, 90), fill="#ffe98b")
    image.save(path)


class SimulatedRoot:
    def __init__(self):
        self.timers = []
        self.elapsed = 0
        self.bind = Mock(return_value="destroy-binding")
        self.unbind = Mock()

    def after(self, milliseconds, callback):
        self.timers.append((self.elapsed + milliseconds, callback))

    def run_timers(self):
        while self.timers:
            self.elapsed, callback = self.timers.pop(0)
            callback()


class Overlay(desktop_core.Desktop):
    """Use the production app's settings, message and wallpaper hooks without HWNDs."""

    def __init__(self, path, values):
        self.root = SimulatedRoot()
        self.native_actions = SimpleQueue()
        self.path = path
        self.edition = settings
        self.cfg = settings.normalize(values)
        settings.save(self.cfg, path)
        self.surfaces = [Mock(role="widget")]
        self.search_panel = self.taskbar = None
        self.search_hotkey_collision = False
        self.running = True
        self.backend = None
        self.safe = False

    def layout(self):
        self.style_surfaces(False)

    def drain_actions(self):
        while not self.native_actions.empty():
            callback, args = self.native_actions.get()
            callback(*args)


class WallpaperThemeTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.temp = Path(temp)
        self.saturated = self.temp / "saturated.png"
        saturated_fixture(self.saturated)
        self.light = FIXTURES / "wallpaper-light.png"
        self.dark = FIXTURES / "wallpaper-dark.png"
        self.enterContext(patch.object(theme, "_override", None))
        self.enterContext(patch.object(theme, "_accent_override", None))
        self.enterContext(patch.object(theme, "_tint_override", None))
        self.enterContext(patch.object(theme, "_appearance", "System"))
        self.enterContext(patch.object(theme, "_system_mode", "dark"))
        self.enterContext(patch.object(theme, "_actions", None))
        self.enterContext(patch.object(desktop_core, "high_contrast", return_value=False))
        self.enterContext(patch.object(desktop_core, "personalize", return_value=True))
        self.enterContext(patch.object(wallpaper.native, "fallback_reason", return_value=None))
        self.enterContext(patch.object(wallpaper.native, "invalidate_wallpaper"))

    def overlay(self, values=None):
        self.sources = self.enterContext(patch.object(wallpaper, "_sources", return_value=(signature(self.light),)))
        self.watch = self.enterContext(patch.object(wallpaper, "WallpaperWatch"))
        overlay = Overlay(self.temp / "settings.json", PRESETS[-1]["values"] if values is None else values)
        overlay.layout()
        self.addCleanup(lambda: overlay._wallpaper_match and overlay._wallpaper_match.close())
        return overlay

    def test_warm_image_tints_every_glass_surface_despite_larger_gray_regions(self):
        image = Image.new("RGB", (96, 64), (123, 123, 123))
        ImageDraw.Draw(image).rectangle((48, 8, 89, 55), fill=(230, 108, 35))
        path = self.temp / "sunset.png"
        image.save(path)
        overlay = self.overlay()
        self.sources.return_value = (signature(path),)
        overlay.surfaces = [Mock(role=role) for role in ("dock", "island", "widget")]
        overlay.layout()
        for surface in overlay.surfaces:
            tint = surface.style.call_args.args[0]
            r, g, b = bytes.fromhex(tint[1:])
            self.assertGreater(r - b, 45)
            self.assertGreater(g, b)
        pixels = wallpaper._sample(*signature(path))
        colors = wallpaper.derive(pixels, opacity=.62)
        self.assertGreaterEqual(min(modeled_ratios(pixels, colors, .62).values()), 4.5)

    def test_selected_monitor_precedes_global_theme_cache(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "monitor.jpg"
            path.write_bytes(b"monitor")
            screen = (-1920, 0, 0, 1080)
            with patch.object(wallpaper.native, "monitor_wallpaper", return_value=str(path)) as get:
                self.assertEqual(wallpaper._sources(screen)[0][0], path)
                get.assert_called_once_with(screen)

    def test_theme_accent_adjusts_for_both_modes_and_the_current_tint(self):
        accent = (120, 120, 120)
        theme.set_accent_override("#787878")
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                theme.set_override(mode)
                background = bytes.fromhex(theme.glass_tint()[1:])
                self.assertLess(wallpaper.contrast_ratio(accent, background), 4.5)
                *ink, alpha = theme.color("accent")
                self.assertGreaterEqual(wallpaper.contrast_ratio(ink, background), 4.5)
                self.assertEqual(alpha, 1.0)
                self.assertEqual(theme.color("accent", mode), (*ink, alpha))
                if mode == "light":
                    self.assertLess(ink[0], accent[0])
                else:
                    self.assertGreater(ink[0], accent[0])

        theme.set_tint_override("#ffffff")
        self.assertEqual(theme.glass_tint(), "#ffffff")
        self.assertGreaterEqual(wallpaper.contrast_ratio(theme.color("accent")[:3], (255, 255, 255)), 4.5)

    def test_theme_color_setters_queue_changes_and_none_restores_tokens(self):
        actions = SimpleQueue()
        callback = Mock()
        self.enterContext(patch.object(theme, "_callbacks", []))
        theme._actions = actions
        theme.on_change(callback)

        accent, tint = theme.color("accent"), theme.glass_tint()
        theme.set_accent_override("#face83")
        theme.set_tint_override("#102030")
        self.assertEqual(theme.color("accent"), (250, 206, 131, 1.0))
        self.assertEqual(theme.glass_tint(), "#102030")
        theme.set_accent_override("#FACE83")
        theme.set_tint_override("#102030")
        theme.set_tint_override(None)
        self.assertEqual(theme.glass_tint(), tint)
        self.assertEqual(theme.color("accent"), (250, 206, 131, 1.0))
        theme.set_accent_override(None)
        self.assertEqual(theme.color("accent"), accent)
        theme.set_tint_override(None)
        theme.set_accent_override(None)

        callback.assert_not_called()
        for _ in range(4):
            action, args = actions.get_nowait()
            action(*args)
        self.assertTrue(actions.empty())
        self.assertEqual(callback.call_count, 4)

    def test_derivation_on_three_fixtures(self):
        results = []
        for fixture in (self.light, self.dark, self.saturated):
            with self.subTest(path=fixture.name):
                colors = wallpaper.derive(wallpaper._sample(*signature(fixture)))
                self.assertEqual(colors.mode, "dark")
                accent = bytes.fromhex(colors.accent[1:])
                self.assertGreaterEqual(wallpaper.contrast_ratio(accent, colors.background), 4.5)
                results.append(colors)
        self.assertEqual(len({colors.tint for colors in results}), 3)
        preset_opacity = PRESETS[-1]["values"]["opacity"] / 100
        preset_colors = wallpaper.derive(wallpaper._sample(*signature(self.saturated)), opacity=preset_opacity)
        red, green, blue = bytes.fromhex(preset_colors.accent[1:])
        self.assertGreater(red, max(green, blue) + 30)

    def test_calibrated_text_contrast_on_qa_and_wallpaper_fixtures(self):
        # W1 also used the QA light/dark fixtures, plus its saturated image.
        for fixture in (self.light, self.dark, self.saturated):
            pixels = wallpaper._sample(*signature(fixture))
            for mode in ("light", "dark"):
                for opacity in (.55, .62, .85):
                    with self.subTest(fixture=fixture.name, mode=mode, opacity=opacity):
                        colors = wallpaper.derive(pixels, mode, opacity=opacity)
                        plate, tint, alpha = contrast_plate(pixels, mode, opacity, colors.tint)
                        self.assertEqual(colors.mode, mode)
                        self.assertLessEqual(alpha / 255, .85)
                        for role in TEXT_ROLES:
                            self.assertGreaterEqual(text_ratio(role, tint, plate, alpha, mode), 4.5, role)

    def test_automatic_tints_meet_the_modeled_contrast_floor(self):
        for fixture in (self.light, self.dark, self.saturated):
            pixels = wallpaper._sample(*signature(fixture))
            for opacity in (.55, .62, .85):
                with self.subTest(fixture=fixture.name, opacity=opacity):
                    colors = wallpaper.derive(pixels, opacity=opacity)
                    for role, ratio in modeled_ratios(pixels, colors, opacity).items():
                        self.assertGreaterEqual(ratio, 5.2, role)

    def test_automatic_mode_keeps_light_glass_when_it_can_meet_the_floor(self):
        pixels = ((255, 249, 240),) * 25
        colors = wallpaper.derive(pixels, opacity=.85)
        self.assertEqual(colors.mode, "light")
        self.assertGreaterEqual(min(modeled_ratios(pixels, colors, .85).values()), 5.2)

    def test_match_wallpaper_light_fixture_compact_island_clock(self):
        # QA's C4 profile enabled matching with per-role default opacity.
        overlay = self.overlay({"match_wallpaper": True})
        overlay.surfaces[0].role = "island"
        overlay.layout()
        tint, opacity = overlay.surfaces[0].style.call_args.args[:2]
        self.assertEqual(theme.mode(), "dark")
        self.assertEqual(opacity, 55)
        pixels = wallpaper._sample(*signature(self.light))
        chosen = wallpaper.derive(pixels, opacity=opacity / 100)
        self.assertEqual(tint, chosen.tint)
        forced = wallpaper.derive(pixels, mode="light", opacity=opacity / 100)
        self.assertEqual(forced.mode, "light")
        self.assertLess(modeled_ratios(pixels, forced, .55)["label"], 5.2)
        self.assertGreaterEqual(modeled_ratios(pixels, chosen, .55)["label"], 5.2)

    def test_dark_fixture_uses_a_chromatic_tint_and_legible_accent(self):
        pixels = wallpaper._sample(*signature(self.dark))
        colors = wallpaper.derive(pixels)
        self.assertEqual(colors.mode, "dark")
        tint = bytes.fromhex(colors.tint[1:])
        self.assertGreater(max(tint) - min(tint), 12)
        self.assertGreaterEqual(wallpaper.contrast_ratio(bytes.fromhex(colors.accent[1:]), colors.background), 4.5)

    def test_slideshow_notification_updates_overlay_inside_two_seconds(self):
        overlay = self.overlay()
        self.assertEqual(theme.mode(), "dark")
        initial = overlay.surfaces[0].style.call_args.args[0]
        self.sources.return_value = (signature(self.dark),)
        notify = self.watch.call_args.args[0]
        start = perf_counter()
        notify()
        notify()
        self.assertEqual(overlay.root.timers, [])
        overlay.drain_actions()
        self.assertEqual(len(overlay.root.timers), 1)
        self.assertEqual(overlay.surfaces[0].style.call_args.args[0], initial)
        overlay.root.run_timers()
        self.assertEqual(theme.mode(), "dark")
        self.assertNotEqual(overlay.surfaces[0].style.call_args.args[0], initial)
        self.assertLess(perf_counter() - start + overlay.root.elapsed / 1000, 2)

        accent, tint = theme.color("accent"), theme.glass_tint()
        self.sources.return_value = (signature(self.saturated),)
        notify()
        overlay.drain_actions()
        overlay.root.run_timers()
        self.assertEqual(theme.mode(), "dark")
        self.assertNotEqual(theme.color("accent"), accent)
        self.assertNotEqual(theme.glass_tint(), tint)
        expected = wallpaper.derive(wallpaper._sample(*signature(self.saturated)), opacity=.62)
        self.assertEqual(theme.glass_tint(), expected.tint)
        self.assertGreaterEqual(wallpaper.contrast_ratio(theme.color("accent")[:3], expected.background), 4.5)

    def test_mixed_wallpaper_keeps_dark_mode_accent_readable(self):
        red = (230, 0, 0)
        white = (255, 255, 255)
        colors = wallpaper.derive((red,) * 80 + (white,) * 20)
        self.assertEqual(colors.mode, "dark")
        accent = bytes.fromhex(colors.accent[1:])
        tint = bytes.fromhex(colors.tint[1:])
        for backdrop in (red, white):
            background = wallpaper._blend(tint, backdrop, .55)
            self.assertGreaterEqual(wallpaper.contrast_ratio(accent, background), 4.5)

    def test_native_setting_change_uses_the_existing_ui_queue(self):
        overlay = self.overlay()
        initial = theme.glass_tint()
        receive = overlay.theme_settings_receiver()
        self.sources.return_value = (signature(self.dark),)
        self.assertEqual(receive(0x1A, 0x14, 0), 0)
        self.assertEqual(theme.glass_tint(), initial)
        overlay.drain_actions()
        self.assertNotEqual(theme.glass_tint(), initial)

    def test_updated_spi_source_wins_until_the_transcoded_cache_catches_up(self):
        overlay = self.overlay()
        cache = self.temp / "TranscodedWallpaper"
        cache.write_bytes(self.light.read_bytes())
        self.sources.return_value = (signature(cache), signature(self.light))
        overlay.wallpaper_changed()
        self.assertEqual(theme.glass_tint(), wallpaper.derive(wallpaper._sample(*signature(self.light)), opacity=.62).tint)
        self.sources.return_value = (signature(cache), signature(self.dark))
        dark = wallpaper.derive(wallpaper._sample(*signature(self.dark)), opacity=.62)
        overlay.wallpaper_changed()
        self.assertEqual(theme.glass_tint(), dark.tint)
        overlay.layout()
        self.assertEqual(theme.glass_tint(), dark.tint)

        cache.write_bytes(self.saturated.read_bytes())
        self.sources.return_value = (signature(cache), signature(self.dark))
        self.watch.call_args.args[0]()
        overlay.drain_actions()
        overlay.root.run_timers()
        expected = wallpaper.derive(wallpaper._sample(*signature(cache)), opacity=.62)
        self.assertEqual(overlay.surfaces[0].style.call_args.args[0], expected.tint)

    def test_unreadable_slideshow_cache_falls_back_and_can_be_retried(self):
        overlay = self.overlay()
        cache = self.temp / "TranscodedWallpaper"
        cache.write_bytes(b"incomplete")
        self.sources.return_value = (signature(cache), signature(self.light))
        overlay.wallpaper_changed()
        initial = theme.glass_tint()
        self.assertEqual(initial, wallpaper.derive(wallpaper._sample(*signature(self.light)), opacity=.62).tint)
        cache.write_bytes(self.dark.read_bytes())
        # The same signature models a cache that was temporarily unreadable.
        self.watch.call_args.args[0]()
        overlay.drain_actions()
        overlay.root.run_timers()
        self.assertNotEqual(theme.glass_tint(), initial)

    def test_manual_setting_persists_only_its_own_override(self):
        for field, value, flag in (("tint", "#102030", "tint"), ("theme", "Ocean", "accent"),
                                   ("appearance", "Light", "mode")):
            with self.subTest(field=field):
                overlay = self.overlay()
                settings.save({**overlay.cfg, field: value}, overlay.path)
                overlay.reload_settings()
                self.assertEqual(settings.load(overlay.path)["match_wallpaper_overrides"],
                                 {kind: kind == flag for kind in wallpaper.SETTINGS})
                self.assertTrue(overlay.cfg["match_wallpaper"])
                self.sources.return_value = (signature(self.saturated),)
                overlay.wallpaper_changed()
                self.assertEqual(overlay.cfg[field], value)
                if flag == "tint":
                    self.assertEqual(overlay.surfaces[0].style.call_args.args[0], value)
                    self.assertEqual(theme.glass_tint(), theme.TOKENS["modes"][theme.mode()]["glass_tint"])
                elif flag == "accent":
                    token = theme.TOKENS["modes"][theme.mode()]["accent"]
                    self.assertEqual(theme.color("accent"), (*bytes.fromhex(token[1:]), 1.0))
                elif flag == "mode":
                    self.assertEqual(theme.mode(), "light")
                if flag != "tint":
                    self.assertEqual(theme.glass_tint(), overlay.surfaces[0].style.call_args.args[0])
                if flag != "accent":
                    self.assertNotEqual(theme.color("accent"), (*bytes.fromhex("8ab4f8"), 1.0))
                overlay.apply_settings(settings.normalize(PRESETS[-1]["values"]), save=True)
                self.assertFalse(any(overlay.cfg["match_wallpaper_overrides"].values()))
                overlay.apply_settings(settings.normalize({}), save=True)
                self.assertIsNone(theme._override)
                self.watch.return_value.close.assert_called_once()


def render_evidence(output):
    """Render the actual Calendar painter over a software-composited fixture."""
    native = wallpaper.native
    output.mkdir(parents=True, exist_ok=True)
    saturated = output / "wallpaper-saturated.png"
    saturated_fixture(saturated)
    rows = []
    date = datetime(2026, 12, 4, 12, 0)
    controller = widgets.Widgets.__new__(widgets.Widgets)
    controller.desktop = SimpleNamespace(cfg={"week_sunday": False, "animation_speed": 0}, defer=Mock())
    controller.calendar_month = None
    controller.selected_day = None
    flush = native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)
    opacity = PRESETS[-1]["values"]["opacity"] / 100
    for name, path in (("light", FIXTURES / "wallpaper-light.png"),
                       ("dark", FIXTURES / "wallpaper-dark.png"), ("saturated", saturated)):
        colors = wallpaper.derive(wallpaper._sample(*signature(path)), opacity=opacity)
        accent = bytes.fromhex(colors.accent[1:])
        ratio = wallpaper.contrast_ratio(accent, colors.background)
        rows.append(f"| {name} | `{colors.tint}` | `{colors.accent}` | {colors.mode} | {ratio:.2f}:1 |")
        with Image.open(path) as image:
            for scale in (1, 1.5, 2):
                width, height = (round(dip * scale) for dip in widgets.DIMENSIONS["Calendar"])
                margin = native.shadow_margin(scale)
                outer = width + 2 * margin, height + 2 * margin
                scene = image.convert("RGBA").resize(outer, Image.Resampling.LANCZOS)
                blur = scene.convert("RGB").filter(ImageFilter.GaussianBlur(scale * 14))
                glass = Image.blend(blur, Image.new("RGB", outer, colors.tint), opacity)
                canvas = native.ContentCanvas(None, scale, width, height)
                original_color = theme.color

                def color(role, mode=None):
                    if role == "accent":
                        return (*accent, 1.0)
                    return original_color(role, mode)

                try:
                    with patch.object(theme, "mode", return_value=colors.mode), patch.object(theme, "color", color):
                        layers = []
                        for fill in ("#000000", "#ffffff"):
                            skin = native.ContentCanvas(None, scale, *outer)
                            try:
                                native.software_skin(skin, margin, width, height, 20, fill, None)
                                flush(skin.graphics, 1)
                                layers.append(Image.frombytes("RGBA", outer, bytes(skin.pixels), "raw", "BGRa"))
                            finally:
                                skin.close()
                        controller.calendar(None, canvas, date)
                    # The difference between two flat fills measures how much
                    # of the glass color remains after the rim and sheen.
                    black, white = layers
                    weight = ImageChops.subtract(white.convert("RGB"), black.convert("RGB"))
                    material = ImageChops.add(black.convert("RGB"), ImageChops.multiply(glass, weight))
                    material.putalpha(black.getchannel("A"))
                    scene.alpha_composite(material)
                    flush(canvas.graphics, 1)
                    scene.alpha_composite(Image.frombytes("RGBA", (width, height), bytes(canvas.pixels),
                                                         "raw", "BGRa"), (margin, margin))
                    scene.save(output / f"calendar-{name}-{scale:g}x.png")
                finally:
                    canvas.close()
    (output / "README.md").write_text(
        "# W1 wallpaper matching evidence\n\n"
        "The Calendar widget uses its native GDI+ painter over a software-composited fixture. "
        "The PNGs cover 1×, 1.5× and 2×. Contrast is measured against the worst sampled backdrop "
        "at the Match wallpaper preset's 62% opacity. Light and dark inputs are in `tools/qa/fixtures/`.\n\n"
        "| Fixture | Tint | Accent | Mode | Accent contrast |\n"
        "| --- | --- | --- | --- | --- |\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    evidence = os.environ.get("GLASSDESK_WALLPAPER_EVIDENCE")
    if evidence:
        render_evidence(Path(evidence))
    else:
        unittest.main()
