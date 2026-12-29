"""Antialiased rings and capsules shared by the widgets and island panels."""

import ctypes as C

import v08_native as native


def ring(canvas, x, y, size, fraction, color, alpha, track, track_alpha, thickness):
    """Draw a progress ring with round ends inside a square of the given size."""
    if not getattr(canvas, "graphics", None) or not native.gdiplus or size <= thickness:
        return
    scale = canvas.scale
    width = thickness * scale
    left, top, extent = x * scale + width / 2, y * scale + width / 2, size * scale - width
    make_pen = native.bind(native.gdiplus, "GdipCreatePen1", native.I, native.D, C.c_float, native.I,
                           C.POINTER(native.P))
    caps = native.bind(native.gdiplus, "GdipSetPenLineCap197819", native.I, native.P, native.I, native.I, native.I)
    arc = native.bind(native.gdiplus, "GdipDrawArc", native.I, native.P, native.P,
                      C.c_float, C.c_float, C.c_float, C.c_float, C.c_float, C.c_float)
    fraction = max(0.0, min(1.0, fraction))
    for sweep, ink, opacity in ((360, track, track_alpha), (360 * fraction, color, alpha)):
        if sweep <= 0:
            continue
        pen = native.P()
        if make_pen(native.argb(ink, opacity), width, 2, C.byref(pen)):
            continue
        try:
            caps(pen, 2, 2, 0)  # Round start and end
            arc(canvas.graphics, pen, left, top, extent, extent, -90, sweep)
        finally:
            native.gdip_delete_pen(pen)
