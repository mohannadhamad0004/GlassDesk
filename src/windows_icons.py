"""Shell icon pixels for the native composition and Tk rendering paths."""
import base64
from array import array
from contextlib import contextmanager, ExitStack
import ctypes as C
from functools import cached_property
import struct
import sys
import zlib


def png_rgba(width, height, rgba):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

    stride = width * 4
    rows = b"".join(b"\0" + rgba[i:i + stride] for i in range(0, len(rgba), stride))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def _straight_bgra(pixels):
    """PNG and Win32 icon resources store straight alpha at the output boundary."""
    bgra = bytearray(pixels)
    for i in range(0, len(pixels), 4):
        a = bgra[i + 3]
        if 0 < a < 255:
            bgra[i:i + 3] = bytes(min(255, (c * 255 + a // 2) // a) for c in bgra[i:i + 3])
    return bgra


def straight_rgba(pixels):
    rgba = _straight_bgra(pixels)
    rgba[0::4], rgba[2::4] = rgba[2::4], rgba[0::4]
    return bytes(rgba)


def _check(hr):
    if hr < 0:
        raise OSError(f"Windows Imaging Component HRESULT 0x{hr & 0xffffffff:08x}")


def _filter_rows(pixels, width, height, target_height):
    """Area-average PARGB scanlines, weighting partial source rows exactly."""
    if height == target_height:
        return pixels

    # Pack a whole scanline into independent 32-bit sums so filtering a jumbo
    # icon during a hover frame doesn't loop over each channel in Python.
    # The weights in an output row sum to height, so no lane can carry.
    stride = width * 4
    lanes = bytearray(stride * 4)
    rounding = int.from_bytes((height // 2).to_bytes(4, "little") * stride, "little")
    result = bytearray()
    total, needed = 0, height
    for offset in range(0, len(pixels), stride):
        lanes[::4] = pixels[offset:offset + stride]
        row = int.from_bytes(lanes, "little")
        # Each input row covers target_height units; each output covers height.
        available = target_height
        while available:
            weight = min(available, needed)
            total += row * weight
            available -= weight
            needed -= weight
            if needed == 0:
                sums = (total + rounding).to_bytes(len(lanes), "little")
                if height == 256:  # Dividing JUMBO's sums by 256 selects byte 1.
                    result.extend(sums[1::4])
                else:
                    result.extend(value // height for value in memoryview(sums).cast("I"))
                total, needed = 0, height
    return bytes(result)


def _transpose(pixels, width):
    # Treat each BGRA pixel as a unit when exchanging the two filter axes.
    rows = array("I", pixels)
    return b"".join(rows[x::width].tobytes() for x in range(width))


def _device_pixels(source, px):
    pixels, w, h = source
    if max(w, h) > px:
        factor = px / max(w, h)
        width, height = max(1, round(w * factor)), max(1, round(h * factor))
        pixels = _filter_rows(pixels, w, h, height)
        if width != w:
            columns = _filter_rows(_transpose(pixels, w), height, w, width)
            pixels = _transpose(columns, height)
        w, h = width, height
    if w == h == px:
        return pixels

    # Keep undersized or rectangular artwork centered at its native aspect.
    result = bytearray(4 * px * px)
    offset = 4 * (((px - h) // 2) * px + (px - w) // 2)
    for y in range(h):
        start = offset + y * px * 4
        result[start:start + w * 4] = pixels[y * w * 4:(y + 1) * w * 4]
    return bytes(result)


SHARPEN = 72  # 256ths of the difference from the four neighbors


def _sharpen(pixels, px):
    """Restore the fine detail that averaging a large icon down removes.

    Only fully opaque pixels surrounded by opaque ones change, so the smooth
    contour of the icon keeps its exact coverage.
    """
    stride = 4 * px
    if px < 8:
        return pixels
    alpha = pixels[3::4]
    result = bytearray(pixels)
    for y in range(1, px - 1):
        base = y * px
        for i in range(base + 1, base + px - 1):
            if alpha[i] == alpha[i - 1] == alpha[i + 1] == alpha[i - px] == alpha[i + px] == 255:
                j = 4 * i
                for k in (j, j + 1, j + 2):
                    value = pixels[k]
                    change = 4 * value - pixels[k - 4] - pixels[k + 4] - pixels[k - stride] - pixels[k + stride]
                    if change:
                        value += (change * SHARPEN) // 1024
                        result[k] = 0 if value < 0 else 255 if value > 255 else value
    return bytes(result)


def _icon_pixels(source, px):
    pixels = _device_pixels(source, px)
    return _sharpen(pixels, px) if max(source[1:]) > 1.3 * px else pixels


def load_bitmap(hicon, px, *, extra_large=None):
    """Decode a native HICON with its alpha/mask, then area-filter at most once."""
    import v08_native as n

    with ExitStack() as stack:
        def interface():
            pointer = n.P()
            stack.callback(n._release_com, pointer)
            return pointer

        factory = interface()
        create = n.bind(C.windll.ole32, "CoCreateInstance", n.I, n.P, n.P, n.D, n.P, C.POINTER(n.P))
        _check(create(n._iid("cacaf262-9370-4615-a13b-9f5539da4c0a"), None, 1,
                      n._iid("ec5ec8a9-c395-4314-9c77-54d7a935ff70"), C.byref(factory)))

        def decode(handle):
            source, premult = interface(), interface()
            from_icon = n.com_call(factory, 22, n.I, n.P, C.POINTER(n.P))
            _check(from_icon(factory, handle, C.byref(source)))
            convert = n.bind(C.windll.windowscodecs, "WICConvertBitmapSource", n.I, n.P, n.P, C.POINTER(n.P))
            _check(convert(n._iid("6fddc324-4e03-4bfe-b185-3d77768dc910"), source, C.byref(premult)))
            width, height = n.U(), n.U()
            _check(n.com_call(premult, 3, n.I, C.POINTER(n.U), C.POINTER(n.U))(
                premult, C.byref(width), C.byref(height)))
            return premult, width.value, height.value

        def read(image, w, h):
            data = (C.c_ubyte * (w * h * 4))()
            _check(n.com_call(image, 7, n.I, n.P, n.U, n.U, n.P)(image, None, w * 4, len(data), data))
            return bytes(data)

        premult, w, h = decode(hicon)
        original = read(premult, w, h)
        if extra_large:
            # Shell may pad a copy of the extra-large icon at (0, 0) in a
            # 256px list entry. Confirm the copy before removing any padding
            # so artwork intentionally drawn in a corner retains its layout.
            alpha = original[3::4]
            used_height = (len(alpha.rstrip(b"\0")) + w - 1) // w
            if used_height <= h // 2 and (alternate := extra_large()):
                small, sw, sh = decode(alternate)
                if sw < w and used_height <= sh <= h:
                    little = read(small, sw, sh)
                    padded_row = bytes((w - sw) * 4)
                    row, small_row = 4 * w, 4 * sw
                    if all(original[y * row:(y + 1) * row] == little[y * small_row:(y + 1) * small_row] + padded_row
                           for y in range(sh)):
                        w, h, original = sw, sh, little
        source = original, w, h
        return IconBitmap(_icon_pixels(source, px), px, source)


@contextmanager
def pixel_bitmap(pixels, width, height):
    """Borrow a GDI+ PARGB view for the lifetime of its backing bytes."""
    import v08_native as n

    bitmap = n.P()
    make = n.bind(n.gdiplus, "GdipCreateBitmapFromScan0", n.I, n.I, n.I, n.I, n.I, n.P, C.POINTER(n.P))
    if make(width, height, width * 4, 0xe200b, pixels, C.byref(bitmap)):
        raise OSError("Could not open shell icon pixels")
    try:
        yield bitmap
    finally:
        n.gdip_delete_image(bitmap)


class IconBitmap:
    """Cached pixels and, when needed, their Win32 icon resource representation."""

    def __init__(self, pixels, px, source):
        self.pixels, self.px = pixels, px
        self.source = source
        self.sizes = {}

    def pixels_at(self, px):
        if px == self.px:
            return self.pixels
        # A hover animation passes through a handful of sizes again and again.
        if px not in self.sizes:
            if len(self.sizes) >= 8:
                self.sizes.clear()
            self.sizes[px] = _icon_pixels(self.source, px)
        return self.sizes[px]

    @cached_property
    def resource(self):
        # DIB icon resources contain bottom-up BGRA followed by a DWORD-aligned
        # 1-bit AND mask. Windows premultiplies this straight color on drawing.
        px = self.px
        bgra = _straight_bgra(self.pixels)
        stride = px * 4
        rows = (bgra[i:i + stride] for i in range(len(bgra) - stride, -1, -stride))
        header = struct.pack("<IiiHHIIiiII", 40, px, 2 * px, 1, 32, 0, len(bgra), 0, 0, 0, 0)
        mask_stride = ((px + 31) // 32) * 4
        mask = bytearray(mask_stride * px)
        for y in range(px):
            start = (px - 1 - y) * stride
            for x, alpha in enumerate(bgra[start + 3:start + stride:4]):
                if alpha == 0:
                    mask[y * mask_stride + x // 8] |= 0x80 >> (x % 8)
        return header + b"".join(rows) + mask


class ShellIcon(int):
    """Caller-owned HICON with the original PARGB pixels for composition."""

    def __new__(cls, bitmap):
        import v08_native as n

        data = bitmap.resource
        create = n.bind(n.user, "CreateIconFromResourceEx", n.P, n.P, n.D, n.BOOL, n.D, n.I, n.I, n.U)
        handle = create(data, len(data), True, 0x30000, bitmap.px, bitmap.px, 0)
        if not handle:
            raise C.WinError()
        result = super().__new__(cls, handle)
        result.bitmap = bitmap
        return result


def icon_data(path, px=32):
    if sys.platform != "win32":
        return None
    from v08_shell import icon_bitmap
    bitmap = icon_bitmap(path, px)
    if bitmap is not None:
        return base64.b64encode(png_rgba(px, px, straight_rgba(bitmap.pixels))).decode("ascii")
