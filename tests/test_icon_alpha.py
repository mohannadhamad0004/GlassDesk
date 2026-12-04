import ctypes as C
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from tests.test_icons import write_ico

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if sys.platform == "win32":
    import v08_native as n
    import v08_shell as shell
    import windows_icons


RGB = (231, 161, 77)
FRAME = 256
# The edges cross source pixels. Some destination footprints also straddle
# corners, where coverage is the product of the two axis overlaps.
BOUNDS = (39.5, 47.25, 210.75, 219.5)


def coverage(px, x, y):
    step = FRAME / px

    def axis(index, lower, upper):
        # A partially covered source texel stores one constant opacity across
        # its width, including when a destination boundary cuts that texel.
        def integral(at):
            whole = int(at)
            complete = max(0, min(whole, upper) - lower)
            last = max(0, min(whole + 1, upper) - max(whole, lower))
            return complete + (at - whole) * last
        return (integral((index + 1) * step) - integral(index * step)) / step

    return axis(x, BOUNDS[0], BOUNDS[2]) * axis(y, BOUNDS[1], BOUNDS[3])


def draw_icon(handle, scale, dip, background=None):
    px = round(dip * scale)
    canvas = n.ContentCanvas(None, scale, px, px)
    try:
        if background is not None:
            fill = bytes((background, background, background, 255)) * px**2
            C.memmove(canvas.pixels, fill, len(fill))
        canvas.icon(0, 0, dip, handle)
        n.bind(n.gdiplus, "GdipFlush", n.I, n.P, n.I)(canvas.graphics, 1)
        return bytes(canvas.pixels)
    finally:
        canvas.close()


def read_surface(texture, px):
    """Read the completed CompositionDrawingSurface without a window or screen."""
    device = texture.device
    # D3D11_TEXTURE2D_DESC: single BGRA8 mip, staging usage, CPU read access.
    desc = (n.U * 11)(px, px, 1, 1, 87, 1, 0, 3, 0, 0x20000, 0)
    staging = n.P()
    create = n.com_call(device.device, 5, n.I, n.P, n.P, C.POINTER(n.P))
    n._check(create(device.device, desc, None, C.byref(staging)))
    try:
        interop = n._query(texture.drawing, "41e64aae-98c0-4239-8e95-a330dd6aa18b")
        try:
            copy_surface = n.com_call(interop, 9, n.I, n.P, n.I, n.I, n.P)
            n._check(copy_surface(interop, staging, 0, 0, None))
        finally:
            n._release_com(interop)

        class Mapped(C.Structure):
            _fields_ = [("data", n.P), ("row_pitch", n.U), ("depth_pitch", n.U)]

        mapped = Mapped()
        map_read = n.com_call(device.context, 14, n.I, n.P, n.U, n.I, n.U, n.P)
        n._check(map_read(device.context, staging, 0, 1, 0, C.byref(mapped)))
        try:
            return b"".join(C.string_at(mapped.data + y * mapped.row_pitch, 4 * px) for y in range(px))
        finally:
            n.com_call(device.context, 15, None, n.P, n.U)(device.context, staging, 0)
    finally:
        n._release_com(staging)


@unittest.skipUnless(sys.platform == "win32", "Windows shell icons")
class IconAlphaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not n.gdiplus_ready():
            raise RuntimeError("GDI+ unavailable")
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.icon_path = Path(folder.name) / "alpha.ico"
        rgba = bytearray()
        for y in range(FRAME):
            for x in range(FRAME):
                alpha = round(255 * coverage(FRAME, x, y))
                # Hidden magenta must never bleed through the contour.
                rgba.extend((*RGB, alpha) if alpha else (255, 0, 255, 0))
        write_ico(cls.icon_path, [(FRAME, rgba)])

    def handle(self, px):
        handle = shell.get_icon(self.icon_path, px)
        self.assertTrue(handle)
        self.addCleanup(shell.destroy_icon, handle)
        return handle

    def assert_composite(self, pixels, px, background):
        worst, overshoot, partial = 0, 0, 0
        for y in range(px):
            for x in range(px):
                alpha = coverage(px, x, y)
                if 0 < alpha < 1:
                    partial += 1
                start = 4 * (y * px + x)
                for actual, color in zip(pixels[start:start + 3], reversed(RGB)):
                    expected = alpha * color + (1 - alpha) * background
                    worst = max(worst, abs(actual - expected))
                    overshoot = max(overshoot, min(background, color) - actual, actual - max(background, color))
        self.assertGreater(partial, 0)
        self.assertLessEqual(overshoot, 8, "pixel outside the interior/background range")
        self.assertLessEqual(worst, 2, "pixel differs from analytic source-over coverage")

    def test_white_and_black_edges_at_device_size(self):
        for px in (30, 40, 60, 80):
            handle = self.handle(px)
            for background in (0, 255):
                with self.subTest(px=px, background=background):
                    self.assert_composite(draw_icon(handle, 1, px, background), px, background)

    def test_composition_upload_rest_and_hover(self):
        device = n._CompositionDevice()
        self.addCleanup(device.close)
        brush = device.compositor.create_surface_brush()
        texture = n._ContentTexture(device, brush)
        self.addCleanup(texture.close)
        for scale in (1, 2):
            prefetched = self.handle(round(40 * 1.08 * scale))
            for factor in (1, 1.04, 1.08):
                dip = 40 * factor
                px = round(dip * scale)
                with self.subTest(scale=scale, factor=factor):
                    pending = draw_icon(prefetched, scale, dip)
                    exact = draw_icon(self.handle(px), scale, dip)
                    self.assertEqual(pending, exact, "loading the exact icon changed the contour")
                    texture.upload(exact, px, px)
                    uploaded = read_surface(texture, px)
                    self.assertEqual(uploaded, exact, "BGRA changed during composition upload")
                    for bg in (0, 255):
                        composed = bytearray(uploaded)
                        for i in range(0, len(uploaded), 4):
                            for c in range(3):
                                composed[i + c] += (255 - uploaded[i + 3]) * bg // 255
                        self.assert_composite(composed, px, bg)

    def test_and_mask_and_zero_alpha_color(self):
        init = n.bind(C.windll.ole32, "CoInitializeEx", n.I, n.P, n.D)
        if init(None, 2) >= 0:
            self.addCleanup(n.bind(C.windll.ole32, "CoUninitialize", None))
        create = n.bind(n.user, "CreateIcon", n.P, n.P, n.I, n.I, n.U, n.U, n.P, n.P)
        mask = b"\xff\x00" * 16  # Left half transparent.
        for depth, xor, opaque in ((1, b"\x00\xff" * 16, b"\xff" * 4),
                                   (32, bytes((7, 198, 42, 0)) * 256, bytes((7, 198, 42, 255)))):
            with self.subTest(depth=depth):
                handle = create(None, 16, 16, 1, depth, mask, xor)
                self.assertTrue(handle)
                self.addCleanup(shell.destroy_icon, handle)
                bitmap = windows_icons.load_bitmap(handle, 16)
                self.assertEqual(bitmap.pixels, (bytes(8 * 4) + opaque * 8) * 16)

    def test_rectangular_source_preserves_axes_and_padding(self):
        source = b"".join(bytes((30 * x, 15 * y, 0, 255)) for y in range(3) for x in range(5))
        expected = b"".join(bytes((blue, green, 0, 255)) for green in (5, 25) for blue in (12, 60, 108))
        self.assertEqual(windows_icons._device_pixels((source, 5, 3), 3), expected + bytes(3 * 4))
