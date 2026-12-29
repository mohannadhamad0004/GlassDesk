import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v08_settings as settings
import v09_settings


class MaterialProfileTests(unittest.TestCase):
    def test_default_radius_and_effective_tint_by_role(self):
        profile = v09_settings.normalize(dict(dock_glass="Original", island_glass="Original", widget_glass="Original"))
        clear = v09_settings.normalize({})
        self.assertEqual([settings.surface_style(role, clear)[0] for role in ("dock", "island", "widget")], [26, 28, 24])
        expected = {"dock": (22, 55), "island": (18, 55), "widget": (20, 62),
                    "search": (20, 62), "recovery": (8, 55)}
        for role, values in expected.items():
            with self.subTest(role=role):
                self.assertEqual(settings.surface_style(role, profile), values)

    def test_old_pair_migrates_once_and_keeps_unrelated_data(self):
        with TemporaryDirectory() as folder:
            for edition, version in ((settings, 8), (v09_settings, 9)):
                path = Path(folder) / f"v{version}.json"
                path.write_text(json.dumps(dict(version=version, opacity=100, intensity=76, unknown="keep")))
                profile = edition.load(path)
                self.assertEqual(settings.surface_style("dock", profile), (26, 55))
                raw = json.loads(path.read_text())
                self.assertEqual((raw["opacity"], raw["role_tint"], raw["unknown"]), (62, True, "keep"))
                with patch.object(settings, "save_normalized", side_effect=AssertionError("repeated migration")):
                    self.assertEqual(edition.load(path), profile)

    def test_explicit_values_survive_load_save_and_render_without_transfer(self):
        for opacity, intensity in ((100, 75), (62, 76), (23, 90)):
            profile = v09_settings.normalize(dict(version=9, opacity=opacity, intensity=intensity,
                                                  dock_transparency=82))
            self.assertEqual(profile, v09_settings.normalize(profile))
            for role in ("dock", "island", "widget", "search", "recovery"):
                self.assertEqual(settings.surface_style(role, profile)[1], opacity)

    def test_new_profile_input_is_limited_to_token_range(self):
        for raw, expected in ((12, 55), (59, 59), (95, 65)):
            self.assertEqual(settings.normalize({"opacity": raw})["opacity"], expected)


@unittest.skipUnless(sys.platform == "win32", "Windows compositor")
class NativeMaterialTests(unittest.TestCase):
    def setUp(self):
        import v08_native as native
        self.n = native
        scale_override = patch.dict(os.environ, {"GLASSDESK_FORCE_SCALE": ""})
        scale_override.start()
        self.addCleanup(scale_override.stop)
        self.assertTrue(native.gdiplus_ready())

    def test_fallback_selection(self):
        for values, reason in [
            ((False, False, "Acrylic", True), None),
            ((True, False, "Acrylic", True), "safe mode"),
            ((False, True, "Acrylic", True), "high contrast"),
            ((False, False, "Acrylic", False), "Windows transparency disabled"),
            ((False, False, "Solid", True), "solid material"),
            ((False, False, "Acrylic", True, "solid"), "solid material"),
        ]:
            with self.subTest(values=values):
                self.assertEqual(self.n.fallback_reason(*values), reason)

    def test_composition_loss_keeps_the_hwnd_and_paints_aa_solid(self):
        n = self.n
        with patch.object(n, "_CompositionDevice", side_effect=OSError("device unavailable")):
            s = n.Surface("Off-screen fallback", lambda _, c: c.box(4, 4, 50, 30, "#e01209"))
        self.addCleanup(s.close)
        s.style("#141a24", 55, 22, "#141a24", contrast_rim="#ffffff")
        frame = {}
        def receive(hwnd, dc, pixels, w, h):
            frame.update(hwnd=hwnd, width=w, pixels=bytes(pixels))
        with patch.object(n, "layered_bitmap", side_effect=receive):
            s.place(-16000, -16000, 100, 60, 1, False)
        self.assertEqual(frame["hwnd"], s.hwnd)
        self.assertEqual(s.backdrop, "solid")
        self.assertIn("device unavailable", s.fallback)
        def pixel(x, y):
            start = ((s.margin + y) * frame["width"] + s.margin + x) * 4
            return tuple(frame["pixels"][start:start + 4])
        self.assertEqual(pixel(15, 15), (9, 18, 224, 255))
        self.assertEqual(pixel(60, 40), (36, 26, 20, 255))
        self.assertLess(pixel(0, 0)[3], 128)
        self.assertTrue(any(128 < pixel(x, y)[3] < 255 for x in range(22) for y in range(22)))

    def test_move_reuses_texture_and_resize_repaints_once(self):
        n = self.n
        frames = []
        s = n.Surface("Off-screen geometry", lambda _, c: frames.append((c.width, c.height)), role="dock")
        self.addCleanup(s.close)
        if not s.target:
            self.skipTest(s.renderer_error)
        from winrt.windows.ui.composition import CompositionColorBrush
        s.style("#141a24", 55, 22, "#141a24")
        s.animation_speed = 0
        s.place(-16000, -16000, 200, 60, 1.5, False)
        self.assertEqual(s.geometry.corner_radius.x, 33)
        self.assertEqual(s.tint.brush.as_(CompositionColorBrush).color.a, 140)
        s.place(-15000, -16000, 200, 60, 1.5, False)
        self.assertEqual(frames, [(200, 60)])
        s.place(-15000, -16000, 220, 64, 1.5, False)
        self.assertEqual(frames, [(200, 60), (220, 64)])
        self.assertEqual(s.texture.size, s.position[2:])
        self.assertEqual(s.casters[0][0].offset, s.card.offset)

    def test_native_search_edit_is_positioned_relative_to_card(self):
        from v09_search import SearchPanel

        n = self.n
        panel = SearchPanel.__new__(SearchPanel)
        panel.desktop = Mock(area=(-16000, -16000, -14500, -15000), scale=1.5,
                             cfg={"dock_position": "top"})
        panel.desktop.dock.visible = False
        panel.results = []
        panel.send = Mock()
        surface = panel.surface = n.Surface("Off-screen search", lambda *_: None, role="search", activating=True)
        self.addCleanup(surface.close)
        surface.animation_speed = 0
        surface.style("#141a24", 62, 20, "#141a24")
        panel.edit = n.create(0, "EDIT", "", 0x50010080, 0, 0, 1, 1, surface.hwnd, None, n.get_module(None), None)
        self.assertTrue(panel.edit)
        panel.position()
        rect = n.W.RECT()
        self.assertTrue(n.bind(n.user, "GetWindowRect", n.BOOL, n.P, n.RECT)(panel.edit, n.C.byref(rect)))
        self.assertEqual(surface.content_origin, (60, 60))
        x, y = surface.position[:2]
        self.assertEqual((rect.left, rect.top), (x + 80, y + 33))

    def test_forced_scale_sets_layout_and_surface_pixels(self):
        n = self.n
        surface = n.Surface("Off-screen 2×", lambda *_: None, role="widget")
        self.addCleanup(surface.close)
        surface.animation_speed = 0
        surface.style("#141a24", 62, 20, "#141a24")
        area, _ = n.desktop(primary=True)
        with patch.dict(os.environ, {"GLASSDESK_FORCE_SCALE": "2"}):
            self.assertEqual(n.desktop(primary=True), (area, 2.0))
            surface.place(-16000, -16000, 200, 80, 1, False)
        self.assertEqual(surface.position, (-16000, -16000, 400, 160))
        self.assertEqual(surface.card_pixels, ((400, 160), 2.0))
        self.assertEqual(surface.content_origin, (80, 80))

    def test_loss_during_texture_upload_recovers_in_the_same_frame(self):
        n = self.n
        s = n.Surface("Off-screen device loss", lambda *_: None)
        self.addCleanup(s.close)
        if not s.target:
            self.skipTest(s.renderer_error)
        s.style("#141a24", 62, 20, "#141a24")
        hwnd = s.hwnd
        with patch.object(s.texture, "upload", side_effect=OSError("device removed")):
            s.place(-16000, -16000, 140, 100, 1, False)
        self.assertEqual(s.hwnd, hwnd)
        self.assertEqual(s.backdrop, "solid")
        self.assertIn("device removed", s.fallback)
        self.assertEqual(s.skin[0], ((140, 100), 1))
