"""Optical pass regression tests on a hidden native surface."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import liquid_layer as layer
import v08_dock as dock
import v08_native as n
import v09_settings as settings


class LiquidOptics(unittest.TestCase):
    def test_battery_widget_and_live_glass_share_the_native_signature(self):
        import v08_shell
        for _ in range(2):
            v08_shell.power_status()
            ac, percent = layer.power()
            self.assertIn(ac, (0, 1, 255))
            self.assertTrue(0 <= percent <= 100 or percent == 255)

    def test_fullscreen_manual_dock_preserves_static_glass(self):
        from desktop_settings import SettingsMixin
        from types import SimpleNamespace
        cfg = dict(dock=True, dock_glass="Silk", island_glass="Liquid")
        d = SimpleNamespace(cfg=cfg, summoned=True, island_controller=SimpleNamespace(fullscreen=True),
                            dock=SimpleNamespace(role="dock"), island=SimpleNamespace(role="island"))
        with patch.object(layer, "power", return_value=(1, 80)):
            SettingsMixin.refresh_optics(d)
            self.assertEqual(d.dock.optics[0], "Silk")
            self.assertFalse(d.dock.pointer_light)
            self.assertIsNone(getattr(d.island, "optics", None))
            cfg["dock_autohide"] = True
            SettingsMixin.refresh_optics(d)
            self.assertIsNone(d.dock.optics)
            cfg.update(dock_autohide=False, graphics_policy="Economy")
            SettingsMixin.refresh_optics(d)
            self.assertIsNone(d.dock.optics)
            cfg.update(graphics_policy="Adaptive")
            d.island_controller.fullscreen = False
            SettingsMixin.refresh_optics(d)
            self.assertTrue(d.dock.pointer_light)
            self.assertEqual(d.island.optics[0], "Liquid")

    def test_frost_and_modes_roundtrip(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            cfg = dict(dock_glass="Liquid", island_glass="Liquid", lens_frost=43)
            settings.save(cfg, path)
            result = settings.load(path)
            self.assertEqual(cfg, {k: result[k] for k in cfg})
            self.assertEqual(settings.normalize({"dock_glass": "Silk"})["dock_glass"], "Silk")
            self.assertEqual(settings.normalize({"lens_frost": 1000})["lens_frost"], 90)

    def test_refraction_frost_and_fallback(self):
        n.gdiplus_ready()
        s = dock.DockSurface("Liquid test", lambda s, c: None, role="dock")
        self.addCleanup(s.close)
        s.style("#15202e", 39, 18, "#15202e", None, None, "dark")
        w, h = 249, 59
        s.prepare(w, h, 1)
        photo = (w, h, b"".join(bytes((y * 4, x, (y * 87) % 256, 255))
                               for y in range(h) for x in range(w)))
        cfg = dict(dock_glass="Liquid", lens_bend=0, lens_frost=0)
        with patch.object(layer, "source", return_value=(photo, (0, 0, 1/w, 1/h), False)):
            layer.configure(s, cfg, 2)
            pixels = s.optical_layer.gpu.preview_pixels
            clear = pixels()
            self.assertEqual(clear[3], 0)
            center = (w * 29 + 40) * 4
            self.assertTrue(0 < clear[center+3] < 255)
            layer.configure(s, dict(cfg, lens_bend=24), 2)
            self.assertNotEqual(clear[:w*16], pixels()[:w*16])
            layer.configure(s, dict(cfg, lens_frost=60), 2)
            self.assertNotEqual(clear[center:center+3], pixels()[center:center+3])
        with patch.object(layer, "source", return_value=(None, (0, 0, 0, 0), False)):
            layer.configure(s, cfg, 1)
            self.assertTrue(any(pixels()))
            self.assertFalse(s.pointer_light)
        layer.configure(s, dict(cfg, dock_glass="Silk"), 2)
        self.assertIsNotNone(s.optical_layer.image)
        self.assertNotEqual(clear, pixels())
        layer.configure(s, cfg, 0)
        self.assertIsNone(s.optical_layer)
