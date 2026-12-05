"""Theme contract and off-screen overlay style regressions."""

import ctypes
from pathlib import Path
from queue import SimpleQueue
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import theme


class ThemeContractTests(unittest.TestCase):
    def setUp(self):
        self.actions = SimpleQueue()
        self.enterContext(patch.multiple(theme, _appearance="System", _override=None,
                                         _system_mode=None, _actions=self.actions, _callbacks=[]))

    def drain(self):
        while not self.actions.empty():
            callback, args = self.actions.get_nowait()
            callback(*args)

    def test_appearance_and_registry_resolution(self):
        with patch.object(theme.winreg, "OpenKey") as open_key, patch.object(theme.winreg, "QueryValueEx") as query:
            for appearance in ("System", "Light", "Dark"):
                for value in (0, 1, None):
                    with self.subTest(appearance=appearance, registry=value):
                        query.side_effect = OSError if value is None else None
                        query.return_value = (value, theme.winreg.REG_DWORD)
                        theme._set_appearance(appearance)
                        expected = ("light" if value else "dark") if appearance == "System" else appearance.lower()
                        self.assertEqual(theme.mode(), expected)
            query.assert_called_with(open_key.return_value.__enter__.return_value, "AppsUseLightTheme")

    def test_manual_appearance_overrides_wallpaper_and_changes_queue_once(self):
        callback = Mock()
        theme.on_change(callback)
        with patch.object(theme, "_read_system_mode", return_value="dark") as system_mode:
            theme._use_ui_queue(self.actions)
            theme.set_override("light")
            theme.set_override("light")
            self.assertEqual(theme.mode(), "light")
            callback.assert_not_called()
            self.drain()
            callback.assert_called_once_with()
            theme._set_appearance("Dark")
            theme._set_appearance("Dark")
            self.assertEqual(theme.mode(), "dark")
            self.drain()
            self.assertEqual(callback.call_count, 2)
            theme.set_override(None)
            theme.set_override(None)
            self.drain()
            self.assertEqual(callback.call_count, 3)
            theme._set_appearance("System")
            system_mode.return_value = "light"
            theme._refresh_system_mode()
            theme._refresh_system_mode()
            self.assertEqual(theme.mode(), "light")
            self.drain()
            self.assertEqual(callback.call_count, 4)

    def test_token_values_and_default_roles(self):
        expected = {
            "dark": ((255, 255, 255, .95), (125, 211, 252, 1.), "#141A24", .18, .06),
            "light": ((14, 20, 32, .92), (3, 105, 161, 1.), "#F3F6FA", .60, .28),
        }
        for mode, (text, chart, tint, border_alpha, sheen_alpha) in expected.items():
            with self.subTest(mode=mode):
                theme._set_appearance(mode.title())
                self.assertEqual(theme.color("text_primary"), text)
                self.assertEqual(theme.color("chart.cpu", mode), chart)
                self.assertEqual(theme.glass_tint(), tint)
                self.assertEqual(theme.border()["top"][3], border_alpha)
                self.assertEqual(theme.sheen()["top"][3], sheen_alpha)
        for role, value in (("dock", .55), ("island", .55), ("widget", .62), ("search", .62), ("menu", .62)):
            self.assertEqual(theme.tint_opacity(role), value)

    def test_contrast_at_sampled_luminances(self):
        def luminance(rgb):
            channels = [c / 255 for c in rgb]
            linear = [c / 12.92 if c < .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
            return sum(c * weight for c, weight in zip(linear, (.2126, .7152, .0722)))

        for mode in ("light", "dark"):
            for role in ("island", "widget", "search", "menu", "recovery"):
                base = theme.tint_opacity(role)
                for backdrop in (0., .5, 1.):
                    with self.subTest(mode=mode, role=role, backdrop=backdrop):
                        value = theme.tint_opacity(role, backdrop, mode)
                        self.assertGreaterEqual(value, base)
                        self.assertLessEqual(value, .85)
                        tint, byte = theme._glass_brush(theme.glass_tint(mode), base, backdrop,
                                                       mode, role == "widget")
                        self.assertEqual(round(value * 255), byte)
                        gray = 255 * (1.055 * backdrop ** (1 / 2.4) - .055) if backdrop else 0
                        if mode == "light":
                            gray *= .8 * .65  # Center of the two black shadow casters.
                        glass = [round(c * byte / 255 + gray * (1 - byte / 255)) for c in tint]
                        for token in ("text_primary", "label", "icon"):
                            *rgb, alpha = theme.color(token, mode)
                            fg = [round(c * alpha + b * (1 - alpha)) for c, b in zip(rgb, glass)]
                            low, high = sorted((luminance(fg), luminance(glass)))
                            self.assertGreaterEqual((high + .05) / (low + .05), 4.5)

    def test_dock_keeps_its_tint_across_backdrops_and_caps_custom_opacity(self):
        for mode in ("light", "dark"):
            tint = tuple(bytes.fromhex(theme.glass_tint(mode)[1:]))
            self.assertEqual(theme.tint_opacity("dock", mode=mode), .55)
            self.assertEqual(theme.glass_brush("dock", mode=mode), (tint, 140))
            self.assertEqual(theme.glass_brush("dock", mode=mode, tint="#486077", base=.85),
                             ((72, 96, 119), 166))
            self.assertEqual(theme.glass_brush("dock", mode=mode, base=.60), (tint, 153))
            for options in ({}, {"tint": "#486077", "base": .85}, {"base": .60}):
                brush = theme.glass_brush("dock", 0., mode, **options)
                for backdrop in (0., .5, 1.):
                    with self.subTest(mode=mode, backdrop=backdrop, options=options):
                        self.assertEqual(theme.glass_brush("dock", backdrop, mode, **options), brush)
                        self.assertLessEqual(brush[1] / 255, .70)
                        ink = theme.ink_mode("dock", backdrop, mode, brush=brush)
                        self.assertGreaterEqual(min(theme._dock_ink_ratios(*brush, backdrop, mode, ink)), 4.5)


class OverlayThemeTests(unittest.TestCase):
    def test_system_message_updates_theme_and_relayouts_through_ui_queue(self):
        from desktop_core import Desktop
        from desktop_settings import SettingsMixin

        desktop = Desktop.__new__(Desktop)
        desktop.native_actions = SimpleQueue()
        desktop.applied_mode = "dark"
        desktop.running = True
        desktop.layout = Mock()
        self.enterContext(patch.multiple(theme, _appearance="System", _override=None, _system_mode="dark",
                                         _actions=desktop.native_actions, _callbacks=[]))
        self.enterContext(patch.object(theme, "_read_system_mode", return_value="light"))
        self.enterContext(patch.object(SettingsMixin, "settings_receiver", return_value=Mock()))
        theme.on_change(desktop.theme_changed)
        receiver = desktop.theme_settings_receiver()
        setting = ctypes.create_unicode_buffer("ImmersiveColorSet")

        for _ in range(2):
            receiver(0x1A, 0, ctypes.addressof(setting))
        self.assertEqual(theme.mode(), "dark")
        desktop.layout.assert_not_called()
        while not desktop.native_actions.empty():
            action, args = desktop.native_actions.get_nowait()
            action(*args)
        self.assertEqual(theme.mode(), "light")
        desktop.layout.assert_called_once_with()

    def test_existing_surface_updates_tint_border_and_sheen(self):
        import v08_native as native

        self.assertTrue(native.gdiplus_ready())
        surface = native.Surface("Off-screen theme test", lambda *_: None, role="widget")
        self.addCleanup(surface.close)
        if not surface.target or not surface.can_sample:
            self.skipTest(surface.renderer_error or "Host backdrop is unavailable")
        from winrt.windows.ui.composition import CompositionColorBrush, CompositionLinearGradientBrush

        surface.adapt_tint = True
        dark_at_white = theme.tint_opacity("widget", 1, "dark")
        position = (-16000, -16000, 240, 120)
        with patch.object(native, "_wallpaper_luma", return_value=1) as luma:
            surface.style(theme.glass_tint("dark"), 62, 20, "#141a24", color_mode="dark")
            surface.animation_speed = 0
            surface.place(*position, 1, False)
            luma.assert_called_with(surface.position, "dark")
            tint = surface.tint.brush.as_(CompositionColorBrush).color
            self.assertGreaterEqual(tint.a / 255, dark_at_white)
            self.assertEqual((tint.r, tint.g, tint.b), (20, 26, 36))
            surface.style(theme.glass_tint("light"), 62, 20, "#f3f6fa", color_mode="light")
        tint = surface.tint.brush.as_(CompositionColorBrush).color
        self.assertEqual((tint.r, tint.g, tint.b), (243, 246, 250))
        self.assertEqual(tint.a, round(255 * theme.tint_opacity("widget", 1, "light")))
        for brush, tokens in ((surface.sheen.brush, theme.sheen("light")),
                              (surface.stroke.stroke_brush, theme.border("light"))):
            brush = brush.as_(CompositionLinearGradientBrush)
            for index, stop in enumerate(("top", "bottom")):
                color = brush.color_stops[index].color
                self.assertEqual((color.a, color.r, color.g, color.b), native.composition_color(tokens[stop]))

    def test_wallpaper_regions_use_image_samples_and_cache_until_notification(self):
        from PIL import Image
        import v08_native as native

        self.addCleanup(native.invalidate_wallpaper)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "wallpaper.png"
            image = Image.new("RGB", (200, 100), "black")
            image.paste("white", (100, 0, 200, 100))
            image.save(path)

            def monitor(_, output):
                output._obj.monitor = native.W.RECT(0, 0, 200, 100)
                return True

            with patch.object(native, "_current_wallpaper", return_value=str(path)), \
                    patch.object(native.winreg, "OpenKey"), \
                    patch.object(native.winreg, "QueryValueEx",
                                 side_effect=lambda _, name: ({"WallPaper": str(path), "WallpaperStyle": "2", "BackgroundType": 0,
                                                               "TileWallpaper": "0"}[name], None)), \
                    patch.object(native, "monitor_at", return_value=1), \
                    patch.object(native, "get_monitor", side_effect=monitor) as query:
                native.invalidate_wallpaper()
                left, right = (10, 20, 40, 60), (150, 20, 40, 60)
                self.assertAlmostEqual(native._wallpaper_luma(left), 0.)
                self.assertAlmostEqual(native._wallpaper_luma(right), 1.)
                self.assertAlmostEqual(native._wallpaper_luma(right), 1.)
                self.assertEqual(query.call_count, 2)
                Image.new("RGB", image.size, "black").save(path)
                self.assertAlmostEqual(native._wallpaper_luma(right), 1.)
                native.invalidate_wallpaper()
                self.assertAlmostEqual(native._wallpaper_luma(right), 0.)
