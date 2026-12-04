"""Widget resize submission and private-desktop raster regressions."""

from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]


@unittest.skipUnless(sys.platform == "win32", "Windows Composition")
class ResizeAlignmentTests(unittest.TestCase):
    def test_visible_resize_submits_complete_scene_and_host_once(self):
        import v08_native as native
        from winrt.windows.ui.composition import CompositionSurfaceBrush

        self.assertTrue(native.gdiplus_ready())
        surface = native.Surface("Off-screen widget resize", lambda *_: None)
        self.addCleanup(surface.close)
        self.assertTrue(surface.target, surface.renderer_error)
        surface.style("#141a24", 62, 20, "#141a24")
        surface.animation_speed = 0
        surface.place(-16000, -16000, 218, 112, 1, False)
        brush = surface.face.brush.as_(CompositionSurfaceBrush)
        previous = brush.surface
        self.assertIsNotNone(previous)
        size = (236, 120)
        original_set_pos = native.set_pos
        calls = []
        original_publish = surface.texture.publish

        def publish_scene():
            rect = native.W.RECT()
            self.assertTrue(native.client_rect(surface.hwnd, native.C.byref(rect)))
            self.assertEqual((rect.right, rect.bottom), tuple(n + 2 * surface.margin for n in size))
            for visual in (surface.card, surface.geometry, surface.face, surface.rim):
                self.assertEqual((visual.size.x, visual.size.y), size)
            calls.append("publish")
            original_publish()

        def place_host(hwnd, z, x, y, w, h, flags):
            if flags & 0x8:  # SWP_NOREDRAW
                self.assertEqual(brush.surface, previous)
                self.assertTrue(surface.texture.pending_source)
                self.assertEqual(surface.texture.size, size)
                self.assertEqual((surface.geometry.size.x, surface.geometry.size.y), (218, 112))
                self.assertEqual((w, h), tuple(n + 2 * surface.margin for n in size))
                self.assertTrue(flags & 0x100)  # SWP_NOCOPYBITS
                calls.append("resize")
            return original_set_pos(hwnd, z, x, y, w, h, flags)

        with patch.object(native, "set_pos", place_host), patch.object(surface.texture, "publish", publish_scene):
            surface.place(-16000, -16000, *size, 1, False)
            surface.place(-16010, -16010, *size, 1, False)
        self.assertEqual(calls, ["resize", "publish"])
        self.assertIsNotNone(brush.surface)
        self.assertNotEqual(brush.surface, previous)

    def test_private_desktop_gesture_stays_within_one_pixel(self):
        try:
            import winrt.windows.graphics.capture
            import winrt.windows.graphics.directx.direct3d11.interop
            import winrt.windows.graphics.imaging
            from tools.qa.frame_checks import image_box
        except ImportError as error:
            self.skipTest(f"Windows Graphics Capture or QA dependency unavailable: {error}")
        child = subprocess.run([sys.executable, __file__, "--capture"], text=True,
                               capture_output=True, timeout=60)
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        self.assertIn("30 resize steps", child.stdout)


def capture_gesture():
    from test_threading import private_desktop
    private_desktop()
    import asyncio
    from contextlib import ExitStack
    from time import monotonic, sleep
    import tkinter as tk
    import numpy as np
    from PIL import Image
    from winrt.windows.graphics.capture import Direct3D11CaptureFramePool, GraphicsCaptureItem
    from winrt.windows.graphics.directx import DirectXPixelFormat
    from winrt.windows.graphics.directx.direct3d11.interop import create_direct3d11_device
    from winrt.windows.graphics.imaging import BitmapAlphaMode, SoftwareBitmap
    from winrt.windows.storage.streams import Buffer
    import v08_native as native
    from v08_widgets import Widgets, _Display
    from tools.qa.geometry import project_box
    from tools.qa.frame_checks import image_box

    native.enable_dpi()
    assert native.gdiplus_ready()
    step = 0

    def render(_surface, canvas):
        # The texture identifies its own submission even in delayed frames.
        canvas.box(12, 12, 24, 24, f"#{8 * step:02x}ff00")

    with ExitStack() as stack:
        root = tk.Tk()
        root.withdraw()
        stack.callback(root.destroy)
        surface = native.Surface("Private resize probe", render)
        stack.callback(surface.close)
        assert surface.target, surface.renderer_error
        surface.style("#141a24", 62, 20, "#141a24")
        surface.animation_speed = 0
        widgets = Widgets.__new__(Widgets)
        widgets.desktop = Mock(cfg={"widget_layout": {}, "clock_topmost": False})
        widgets.desktop.defer.side_effect = lambda action, *args: action(*args)
        display = _Display("private", (0, 0, 1000, 800), (0, 0, 1000, 800), 1)
        widgets.displays, widgets.widget_displays = [display], {}
        widgets.drag = widgets.guide = None
        widgets.surfaces = {"Clock": surface}
        widgets.change_widget = Mock()
        surface.event = lambda *args: widgets.event("Clock", *args)
        widgets.place("Clock", 120, 120, 218, 112, display)

        def pointer(message, x, y):
            surface.message(message, 0, (surface.margin + y) << 16 | (surface.margin + x))

        pointer(0x200, 208, 102)
        pointer(0x201, 208, 102)
        assert widgets.drag.resizing
        # A fixed capture envelope preserves edges that extend beyond the card.
        # Capture only the HWND's attached visual tree on the inactive desktop.
        surface.root_visual.size = (420, 300)
        item = GraphicsCaptureItem.create_from_visual(surface.root_visual)
        device = stack.enter_context(create_direct3d11_device())
        pool = stack.enter_context(Direct3D11CaptureFramePool.create_free_threaded(
            device, DirectXPixelFormat.B8_G8_R8_A8_UINT_NORMALIZED, 8, item.size))
        session = stack.enter_context(pool.create_capture_session(item))
        session.is_cursor_capture_enabled = False
        session.start_capture()

        async def pixels(frame):
            copy = SoftwareBitmap.create_copy_from_surface_async(frame.surface, BitmapAlphaMode.PREMULTIPLIED)
            with await copy as bitmap:
                buffer = Buffer(bitmap.pixel_width * bitmap.pixel_height * 4)
                bitmap.copy_to_buffer(buffer)
                return np.frombuffer(buffer, np.uint8).reshape(bitmap.pixel_height, bitmap.pixel_width, 4)

        def measure(bgra):
            # Separate the tinted card from the neutral shadows at half the
            # interior chroma, then replay the QA detector on its gray fixture.
            mid_x, mid_y = surface.margin + 109, surface.margin + 56
            chroma = bgra[:, :, 0].astype(np.int16) - bgra[:, :, 2]
            assert chroma[mid_y, mid_x] > 0, "card tint missing"
            mask = chroma >= chroma[mid_y, mid_x] / 2
            xs, ys = np.flatnonzero(mask[mid_y]), np.flatnonzero(mask[:, mid_x])
            tint = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
            gray = 128
            rgb = bgra[:, :, 2::-1] + (255 - bgra[:, :, 3:]) * (gray / 255)
            x, y, w, h = image_box(Image.fromarray(np.rint(rgb).clip(0, 255).astype(np.uint8)), gray)
            return tint, (x, y, x + w, y + h)

        expected = {}
        errors = []
        get_bounds = native.bind(native.user, "GetWindowRect", native.BOOL, native.P, native.RECT)
        for step in range(31):
            # Grow on both axes, then reverse the same held gesture.
            dx = 4 * step if step <= 20 else 80 - 7 * (step - 20)
            dy = 3 * step if step <= 20 else 60 - 5 * (step - 20)
            if step:
                pointer(0x200, 208 + dx, 102 + dy)
            width, height = 218 + dx, 112 + dy
            rect = native.W.RECT()
            assert get_bounds(surface.hwnd, native.C.byref(rect))
            margin = surface.margin
            assert (rect.left, rect.top, rect.right, rect.bottom) == (
                120 - margin, 120 - margin, 120 + width + margin, 120 + height + margin)
            x, y, w, h = project_box((margin, margin), (width, height),
                                     (surface.interaction, surface.root_visual))
            expected[step] = tuple(round(edge) for edge in (x, y, x + w, y + h))
            deadline = monotonic() + 3
            while monotonic() < deadline:
                root.update()
                frame = pool.try_get_next_frame()
                if frame is None:
                    sleep(.001)
                    continue
                with frame:
                    bgra = asyncio.run(pixels(frame))
                blue, green, red, alpha = map(int, bgra[margin + 24, margin + 24])
                assert (blue, green, alpha, red % 8) == (0, 255, 255, 0), "missing texture marker"
                submitted = red // 8
                observed = measure(bgra)
                error = max(abs(a - b) for box in observed for a, b in zip(box, expected[submitted]))
                assert error <= 1, (step, submitted, observed, expected[submitted], error)
                errors.append(error)
                if submitted == step:
                    break
            else:
                raise AssertionError(f"No complete capture of resize step {step}")
        pointer(0x202, 208 + dx, 102 + dy)
        assert widgets.drag is None
        print(f"30 resize steps, {len(errors)} captured frames, max outline error {max(errors)} px")


if __name__ == "__main__":
    if sys.argv[1:] == ["--capture"]:
        capture_gesture()
    else:
        unittest.main()
