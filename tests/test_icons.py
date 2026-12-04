import base64
import ctypes as C
import math
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import windows_icons as wi
if sys.platform == "win32":
    import v08_native as n
    import v08_shell as shell


def write_ico(path, images):
    """Make real Shell input from square, straight-RGBA frames."""
    offset = 6 + len(images) * 16
    entries, frames = [], []
    for size, rgba in images:
        frame = wi.png_rgba(size, size, rgba)
        entries.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(frame), offset))
        frames.append(frame)
        offset += len(frame)
    path.write_bytes(struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries + frames))


def rise_width(row):
    """Distance in device pixels between interpolated 10% and 90% alpha crossings."""
    def crossing(level):
        for x, (a, b) in enumerate(zip(row, row[1:])):
            if a < level <= b:
                return x + (level - a) / (b - a)
        raise AssertionError(f"no rising edge at {level}")
    return crossing(0.9 * 255) - crossing(0.1 * 255)


@unittest.skipUnless(sys.platform == "win32", "Windows shell and icon fonts")
class IconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.explorer = Path(os.environ["SystemRoot"]) / "explorer.exe"
        if n.bind(C.windll.ole32, "CoInitializeEx", n.I, n.P, n.D)(None, 2) >= 0:
            cls.addClassCleanup(n.bind(C.windll.ole32, "CoUninitialize", None))
        if not n.gdiplus_ready():
            raise RuntimeError("GDI+ unavailable")

    def setUp(self):
        shell._cached_bitmap.cache_clear()
        self.addCleanup(shell._cached_bitmap.cache_clear)

    def icon(self, path, *args):
        handle = shell.get_icon(path, *args)
        self.assertTrue(handle)
        self.addCleanup(shell.destroy_icon, handle)
        return handle

    def render(self, scale, width, height, paint):
        canvas = n.ContentCanvas(None, scale, width, height)
        try:
            paint(canvas)
            n.bind(n.gdiplus, "GdipFlush", n.I, n.P, n.I)(canvas.graphics, 1)
            return bytes(canvas.pixels)
        finally:
            canvas.close()

    def test_exact_native_sizes_and_default(self):
        class IconInfo(C.Structure):
            _fields_ = [("icon", n.BOOL), ("x", n.D), ("y", n.D), ("mask", n.P), ("color", n.P)]
        class Bitmap(C.Structure):
            _fields_ = [(k, n.I) for k in ("type", "width", "height", "stride")] + [
                ("planes", C.c_ushort), ("depth", C.c_ushort), ("bits", n.P)]
        info_for = n.bind(n.user, "GetIconInfo", n.BOOL, n.P, C.POINTER(IconInfo))
        describe = n.bind(n.gdi, "GetObjectW", n.I, n.P, n.I, n.P)
        for args in ((), (30,), (40,), (60,), (80,)):
            px = args[0] if args else 48
            with self.subTest(px=px):
                info, bitmap = IconInfo(), Bitmap()
                icon = self.icon(self.explorer, *args)
                self.assertTrue(info_for(icon, C.byref(info)))
                try:
                    self.assertTrue(describe(info.color, C.sizeof(bitmap), C.byref(bitmap)))
                    self.assertEqual((bitmap.width, bitmap.height), (px, px))
                finally:
                    n.delete(info.color)
                    n.delete(info.mask)
                data = icon.bitmap.pixels
                self.assertTrue(any(0 < a < 255 for a in data[3::4]))
                self.assertTrue(all(max(b, g, r) <= a for b, g, r, a in zip(*[iter(data)] * 4)))
                self.assertEqual(self.render(1, px, px, lambda c: c.icon(0, 0, px, icon)), data)

    def test_lru_path_size_recency_and_native_ownership(self):
        native_release = shell.destroy_icon
        def bitmap(handle, px, **kwargs):
            pixels = b"\0\0\x7f\xff" * px**2
            return wi.IconBitmap(pixels, px, (pixels, px, px))

        with (patch.object(shell, "get_file_info", return_value=True),
              patch.object(shell, "shell_image", return_value=123) as fetch,
              patch.object(wi, "load_bitmap", side_effect=bitmap),
              patch.object(shell, "destroy_icon") as release):
            first = shell.get_icon("app0", 4)
            self.addCleanup(native_release, first)
            for i in range(1, 128):
                shell.icon_bitmap(f"app{i}", 4)
            second = shell.get_icon("app0", 4)
            self.addCleanup(native_release, second)
            self.assertIs(first.bitmap, second.bitmap)
            self.assertNotEqual(first, second)
            shell.icon_bitmap("app0", 5)
            self.assertIs(shell.icon_bitmap("app0", 4), first.bitmap)
            shell.icon_bitmap("app1", 4)  # oldest untouched entry was evicted
            self.assertEqual(fetch.call_count, 130)
            self.assertEqual(release.call_count, fetch.call_count)
            self.assertEqual(shell._cached_bitmap.cache_info().currsize, 128)
            shell._cached_bitmap.cache_clear()
        self.assertEqual(wi.load_bitmap(first, 4).pixels, first.bitmap.pixels)
        self.assertEqual(wi.load_bitmap(second, 4).pixels, second.bitmap.pixels)

    def test_extra_large_fallback_preserves_native_size_and_translucent_color(self):
        path = self.enterContext(TemporaryDirectory())
        icon_path = Path(path) / "small.ico"
        write_ico(icon_path, [(48, bytes((255, 0, 0, 128)) * 48**2)])
        original = shell.shell_image
        with patch.object(shell, "shell_image", side_effect=lambda i, size: None if size == 4 else original(i, size)) as fetch:
            icon = self.icon(icon_path, 80)
        self.assertEqual([call.args[1] for call in fetch.call_args_list], [4, 2])
        data = wi.load_bitmap(icon, 80).pixels
        self.assertEqual(data, icon.bitmap.pixels)
        row = data[40 * 80 * 4:41 * 80 * 4]
        self.assertEqual(row[3::4], bytes(16) + bytes([128]) * 48 + bytes(16))
        self.assertEqual(row[40 * 4:41 * 4], bytes((0, 0, 128, 128)))
        shell._cached_bitmap.cache_clear()
        self.assertEqual(self.icon(icon_path, 80).bitmap.pixels, data)

    def test_forced_scale_shell_and_glyph_at_device_size(self):
        with patch.dict(os.environ, GLASSDESK_FORCE_SCALE="2"):
            scale = n.surface_scale(1.0)
        size = 16
        icon = self.icon(self.explorer, round(size * scale))
        actual = self.render(scale, 32, 32, lambda c: c.icon(0, 0, size, icon))
        self.assertEqual(actual, icon.bitmap.pixels)
        for name, code in n.ICON_GLYPHS.items():
            with self.subTest(name=name):
                named = self.render(scale, 40, 40, lambda c: c.icon(name, 1.2, 1.6, size, "#ffffff"))
                raw = self.render(1, 40, 40, lambda c: c.icon(code, 2, 3, 32, "#ffffff"))
                self.assertEqual(named, raw)
                alpha = named[3::4]
                self.assertTrue(any(0 < a < 255 for a in alpha))
                for channel in range(3):
                    self.assertEqual(named[channel::4], alpha)
                self.assertTrue(all(2 <= i % 40 < 34 and 3 <= i // 40 < 35
                                    for i, a in enumerate(alpha) if a))

    def test_fallback_font_draws_all_names(self):
        with patch.dict(n.TYPE, icon_family="GlassDesk missing font"):
            for name in n.ICON_GLYPHS:
                with self.subTest(name=name):
                    image = self.render(1, 16, 16, lambda c: c.icon(name, 0, 0, 16, n.TOKENS["color"]["label"]))
                    self.assertGreater(max(image[3::4]), 0)
                    self.assertLessEqual(max(image[3::4]), round(255 * n.TOKENS["color"]["label"][3]))

    def test_shell_edge_rise_against_bilinear_upscale(self):
        # An authored vertical edge makes this independent of installed app art.
        folder = self.enterContext(TemporaryDirectory())
        path = Path(folder) / "edge.ico"
        frames = []
        for size in (48, 256):
            inset = size // 4
            row = bytes(4 * inset) + bytes([255]) * (4 * (size - 2 * inset)) + bytes(4 * inset)
            transparent = bytes(4 * size * inset)
            frames.append((size, transparent + row * (size - 2 * inset) + transparent))
        write_ico(path, frames)
        def scanline(px):
            icon = self.icon(path, px)
            image = self.render(1, px, px, lambda c: c.icon(0, 0, px, icon))
            start = px // 2 * px
            return image[3::4][start:start + px]
        small = scanline(48)
        enlarged = []
        for x in range(80):
            pos = min(47, max(0, (x + 0.5) * 48 / 80 - 0.5))
            i = math.floor(pos)
            enlarged.append(small[i] + (pos - i) * (small[min(47, i + 1)] - small[i]))
        self.assertLessEqual(rise_width(scanline(80)), 1.0)
        self.assertGreater(rise_width(enlarged), 1.0)
        # The search panel asks for the default HICON and sets its destination
        # at paint time. That path must also render from the jumbo source.
        legacy = self.icon(path)
        image = self.render(2, 80, 80, lambda c: c.icon(0, 0, 40, legacy))
        self.assertLessEqual(rise_width(image[3::4][40 * 80:41 * 80]), 1.0)

    def test_legacy_png_export_and_missing_paths(self):
        for args, size in [((), 32), ((60,), 60)]:
            png = base64.b64decode(wi.icon_data(self.explorer, *args))
            self.assertEqual(struct.unpack(">II", png[16:24]), (size, size))
        self.assertIsNone(shell.get_icon(None))
        self.assertIsNone(shell.get_icon("https://example.com/app"))
        with self.assertRaises(ValueError):
            shell.get_icon(self.explorer, 0)
