"""Clock open is retimed independently of the shared overlay motion."""

from datetime import timedelta
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows compositor")
class ClockOpenMotionTests(unittest.TestCase):
    def setUp(self):
        import v08_native as native

        self.native = native
        self.surface = native.Surface.__new__(native.Surface)
        self.surface.title = "GlassDesk Clock"
        self.surface.target = Mock()
        self.surface.compositor = Mock()
        self.surface.root_visual = Mock()
        self.surface.easing = object()
        self.surface.animation_speed = 100

    def test_open_queues_both_keyframes_before_showing_prepared_frame(self):
        surface = self.surface
        surface.hwnd = 123
        surface.visible, surface.prepared, surface.content_dirty = False, True, False
        surface.bounds, surface.card_pixels = None, ((220, 100), 1)
        surface._pending_placements, surface.hide_batch = None, None
        surface.update_tint, surface.prepare = Mock(), Mock()
        surface.margin = 0
        turn = Mock()
        turn.show.return_value = True
        turn.attach_mock(surface.root_visual.start_animation, "start")
        with patch.object(self.native, "surface_scale", return_value=1), \
                patch.object(self.native, "set_pos", turn.show), patch.object(self.native, "bind"):
            surface.place(10, 20, 220, 100, 1, True)
        opacity = surface.compositor.create_scalar_key_frame_animation.return_value
        scale = surface.compositor.create_vector3_key_frame_animation.return_value
        self.assertEqual(turn.mock_calls[:2], [call.start("Opacity", opacity), call.start("Scale", scale)])
        self.assertEqual(len(turn.mock_calls), 3)
        self.assertEqual(turn.mock_calls[2][0], "show")
        self.assertTrue(turn.mock_calls[2].args[-1] & 0x40)  # SWP_SHOWWINDOW
        surface.prepare.assert_not_called()
        self.assertTrue(surface.visible)
        self.assertEqual(opacity.duration, timedelta(milliseconds=150))
        self.assertEqual(scale.duration, opacity.duration)
        opacity.insert_key_frame.assert_called_once_with(1, 1.0, surface.easing)
        scale.insert_key_frame.assert_called_once_with(1, (1, 1, 1), surface.easing)

    def test_speed_and_shared_motion(self):
        surface = self.surface
        surface.animation_speed = 200
        self.assertEqual(surface.fade(True), 75)
        self.assertEqual(surface.fade(False), 90)
        surface.animation_speed = 0
        self.assertEqual(surface.fade(True), 0)
        self.assertEqual(surface.root_visual.opacity, 1)
        self.assertEqual(surface.root_visual.scale, (1, 1, 1))
        surface.root_visual.stop_animation.assert_has_calls([call("Opacity"), call("Scale")])
        surface.animation_speed = 100
        for title in ("GlassDesk Island", "GlassDesk Dock", "GlassDesk Date"):
            with self.subTest(title=title):
                surface.title = title
                self.assertEqual(surface.fade(True), 180)
