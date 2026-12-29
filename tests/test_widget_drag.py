from collections import deque
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v08_settings
import v09_settings


class WidgetProfileTests(unittest.TestCase):
    def test_old_global_lock_migrates_once_and_preserves_per_widget_lock(self):
        for edition, version in ((v08_settings, 8), (v09_settings, 9)):
            with self.subTest(version=version), TemporaryDirectory() as folder:
                location = Path(folder) / "profile.json"
                self.assertIs(edition.load(location)["widgets_locked"], False)
                self.assertIs(edition.load(location)["widget_snap"], True)
                legacy = {
                    "version": version, "widgets_locked": True, "widget_snap": False, "unknown": 7,
                    "widget_layout": {"Clock": {"x": 30, "y": 50, "locked": True}},
                }
                v08_settings.save_normalized(legacy, location)
                loaded = edition.load(location)
                self.assertIs(loaded["widgets_locked"], False)
                self.assertIs(loaded["widget_snap"], False)
                self.assertEqual(loaded["widget_layout"]["Clock"], legacy["widget_layout"]["Clock"])
                self.assertEqual(v08_settings.read(location), {
                    **legacy, "widgets_locked": False, "widget_lock_migrated": True,
                })
                with patch.object(v08_settings, "save_normalized") as save:
                    self.assertEqual(edition.load(location), loaded)
                    save.assert_not_called()
                edition.save({**loaded, "widgets_locked": True}, location)
                self.assertIs(edition.load(location)["widgets_locked"], True)

    def test_partial_screen_position_and_invalid_flags_are_ignored(self):
        loaded = v08_settings.normalize({
            "widget_snap": "false",
            "widget_layout": {"Clock": {"screen_x": -600, "x": 75, "locked": "true"}},
        })
        self.assertIs(loaded["widget_snap"], True)
        self.assertEqual(loaded["widget_layout"]["Clock"], {"x": 75})


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class WidgetDragTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets

        self.module = widgets
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "profile.json"
        self.actions = deque()
        self.primary = widgets._Display("primary", (0, 0, 1600, 900), (0, 0, 1600, 860), 1)
        self.secondary = widgets._Display("secondary", (-1200, -200, 0, 800), (-1200, -160, 0, 800), 1.5)
        self.displays = [self.primary, self.secondary]
        self.enterContext(patch.object(widgets, "_displays", side_effect=lambda: self.displays))
        self.alt = self.enterContext(patch.object(widgets, "_key_state", return_value=0))
        self.desktop = SimpleNamespace(
            edition=v09_settings, path=self.path, cfg=v09_settings.load(self.path),
            area=self.primary.work, scale=self.primary.scale, summoned=True,
            island_controller=SimpleNamespace(fullscreen=False), surface_event=Mock(),
            defer=lambda fn, *args: self.actions.append((fn, args)),
            apply_settings=Mock(side_effect=self.apply_settings), sync_widget_controls=Mock(),
        )
        self.desktop.cfg["widget"] = True
        v09_settings.save(self.desktop.cfg, self.path)
        with patch.object(widgets.native, "Surface", side_effect=lambda *_: self.surface()):
            self.widgets = widgets.Widgets(self.desktop)
        self.clock = self.widgets.surfaces["Clock"]
        self.widgets.layout()

    @staticmethod
    def surface():
        surface = SimpleNamespace(hwnd=None, visible=False, position=None, scale=1,
                                  hits=[], pressed=None, redraw=Mock())

        def place(x, y, w, h, scale, topmost):
            surface.visible = True
            surface.position = x, y, round(w * scale), round(h * scale)
            surface.scale = scale

        surface.place = Mock(side_effect=place)
        surface.hide = Mock(side_effect=lambda: setattr(surface, "visible", False))
        return surface

    def apply_settings(self, profile, *, save):
        if save:
            v09_settings.save(profile, self.path)
        self.desktop.cfg = profile
        self.widgets.layout()

    def drain(self):
        while self.actions:
            fn, args = self.actions.popleft()
            fn(*args)

    def event(self, event, x, y):
        return self.widgets.event("Clock", event, self.clock, x, y)

    def at_screen(self, event, x, y):
        left, top, _, _ = self.clock.position
        return self.event(event, (x - left) / self.clock.scale, (y - top) / self.clock.scale)

    def test_body_drag_threshold_coalesces_and_saves_on_drop_only(self):
        left, top, _, _ = self.clock.position
        self.assertTrue(self.event("down", 70, 60))
        self.assertFalse(self.event("move", 72, 63))
        self.assertFalse(self.event("up", 72, 63))
        self.assertFalse(self.actions)
        self.assertNotIn("Clock", v09_settings.load(self.path)["widget_layout"])

        self.assertTrue(self.event("down", 70, 60))
        self.assertTrue(self.event("move", 74, 60))
        self.assertTrue(self.event("move", 90, 80))
        self.assertEqual(len(self.actions), 1)
        self.assertEqual(self.clock.position[:2], (left, top))
        self.drain()
        self.assertEqual(self.clock.position[:2], (left + 20, top + 20))
        self.desktop.apply_settings.assert_not_called()
        self.assertTrue(self.event("up", 70, 60))
        self.desktop.apply_settings.assert_not_called()
        self.drain()
        self.desktop.apply_settings.assert_called_once()
        saved = v09_settings.load(self.path)["widget_layout"]["Clock"]
        self.assertEqual((saved["screen_x"], saved["screen_y"]), (left + 20, top + 20))

    def test_round_trip_crosses_dpi_boundary_and_clamps_after_monitor_removal(self):
        self.event("down", 60, 40)
        self.at_screen("move", -500, -60)
        self.drain()
        self.assertEqual(self.clock.position, (-590, -120, 327, 168))
        self.assertEqual(self.clock.scale, 1.5)
        self.at_screen("up", -500, -60)
        self.drain()
        self.desktop.cfg = v09_settings.load(self.path)
        saved = self.desktop.cfg["widget_layout"]["Clock"]
        self.assertEqual(saved, dict(screen_x=-590, screen_y=-120, w=218, h=112, display="secondary"))
        self.widgets.layout()
        self.assertEqual(self.clock.position, (-590, -120, 327, 168))
        self.displays.remove(self.secondary)
        self.widgets.layout()
        self.assertEqual(self.clock.position, (0, 0, 218, 112))
        self.assertEqual(v09_settings.load(self.path)["widget_layout"]["Clock"], saved)

    def test_legacy_relative_position_uses_selected_monitor(self):
        self.desktop.area, self.desktop.scale = self.secondary.work, self.secondary.scale
        self.desktop.cfg["widget_layout"]["Clock"] = {"x": 40, "y": 60, "w": 220}
        self.widgets.layout()
        self.assertEqual(self.clock.position, (-1140, -70, 330, 168))

    def test_per_widget_lock_blocks_move_and_resize_but_leaves_control_clicks(self):
        _, _, w, h = self.clock.position
        self.desktop.cfg["widgets_locked"] = True
        self.assertTrue(self.event("down", 70, 60))
        self.event("cancel", 0, 0)
        self.desktop.cfg["widget_layout"]["Clock"] = {"locked": True}
        self.assertFalse(self.event("down", 70, 60))
        self.assertFalse(self.event("down", w - 14, h - 14))
        self.assertIsNone(self.widgets.drag)
        for locked in (True, False):
            self.desktop.cfg["widget_layout"]["Clock"]["locked"] = locked
            control = Mock()
            self.clock.hits = [(w - 20, h - 20, w, h, control, None, "test-control")]
            # The real Win32 dispatcher invokes the hit action when the widget
            # leaves the button-up unhandled and the press matches the hit.
            with patch.object(self.module.native, "capture"), patch.object(self.module.native, "release"):
                self.clock.tray = self.clock.message_hook = None
                self.clock.event = lambda kind, surface, x, y: self.event(kind, x, y)
                for msg, offset in ((0x201, 14), (0x202, 13)):
                    self.module.native._Window.message(self.clock, msg, 0, (w - offset) | (h - offset) << 16)
            control.assert_called_once_with()
        self.assertFalse(self.actions)

    def test_cancel_restores_position_and_removes_guides(self):
        original = self.clock.position
        self.event("down", 60, 40)
        self.at_screen("move", 67, 240)
        self.drain()
        self.assertEqual(self.clock.position[0], 0)
        self.assertEqual(self.widgets.guide, ("Clock", ((0, 0),)))
        self.event("cancel", 0, 0)
        self.drain()
        self.assertIsNone(self.widgets.guide)
        self.assertEqual(self.clock.position, original)
        self.desktop.apply_settings.assert_not_called()

    def test_alt_and_profile_switch_bypass_snapping(self):
        self.event("down", 60, 40)
        self.at_screen("move", 67, 240)
        self.drain()
        self.assertEqual(self.clock.position[0], 0)
        self.alt.return_value = -32768
        self.at_screen("move", 67, 241)
        self.drain()
        self.assertEqual(self.clock.position[0], 7)
        self.assertIsNone(self.widgets.guide)
        self.alt.return_value = 0
        self.desktop.cfg["widget_snap"] = False
        self.at_screen("move", 67, 242)
        self.drain()
        self.assertEqual(self.clock.position[0], 7)
        self.assertIsNone(self.widgets.guide)

    def test_snap_math_uses_screen_work_and_nearby_widget_edges(self):
        snap = self.module._snap_position
        monitor = self.secondary
        self.assertEqual(snap(-1183, -188, 300, 150, monitor, []), (-1200, -200, ((0, 0), (1, 0))))
        self.assertEqual(snap(-900, -148, 300, 150, monitor, []), (-900, -160, ((1, 0),)))
        neighbor = (-890, 200, -590, 350)
        self.assertEqual(snap(-1181, 207, 300, 150, monitor, [neighbor]), (-1190, 200, ((0, 1), (1, 0))))
        self.assertEqual(snap(-1181, 480, 300, 150, monitor, [neighbor]), (-1181, 480, ()))
        self.assertEqual(snap(-1183, -188, 300, 150, monitor, [], bypass=True), (-1183, -188, ()))

    def test_snap_guides_render_both_edges_on_a_native_canvas(self):
        native = self.module.native
        self.assertTrue(native.gdiplus_ready())
        width, height = 318, 156
        canvas = native.ContentCanvas(None, 1.5, width, height)
        try:
            self.module._paint_snap_guides(canvas, ((0, 0), (1, 0)), v08_settings.TOKENS["color"]["accent"])
            native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
            alpha = canvas.pixels[3::4]
            self.assertGreater(alpha[height // 2 * width + 2], 0)
            self.assertGreater(alpha[2 * width + width // 2], 0)
            self.assertEqual(alpha[height // 2 * width + width // 2], 0)
        finally:
            canvas.close()

    def test_resize_saves_dimensions_without_repositioning(self):
        left, top, w, h = self.clock.position
        self.assertTrue(self.event("down", w - 14, h - 14))
        self.assertTrue(self.event("up", w + 6, h + 16))
        self.drain()
        self.assertEqual(self.clock.position, (left, top, w + 20, h + 30))


if __name__ == "__main__":
    unittest.main()
