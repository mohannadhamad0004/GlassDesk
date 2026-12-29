"""Independent desktop widgets with shared media and telemetry data."""

import calendar
from collections import deque
from contextlib import ExitStack, contextmanager
import ctypes as C
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
import json
from math import cos, pi, sin
from pathlib import Path
from time import monotonic
import tkinter as tk

import clock_model
from focus_timer import FocusTimer
from media_scrub import Scrubber, paint_track
import theme
import v08_native as native
import v08_settings as settings
import v08_shell as shell
from v08_dock import FRAME_MS, Transition, ease, tk_body_font
import widget_cards


with (Path(__file__).resolve().parents[1] / "contracts" / "tokens.json").open(encoding="utf-8") as _tokens_file:
    _TOKENS = json.load(_tokens_file)

_TYPE = _TOKENS["type"]
_SPACE = _TOKENS["space"]
_MOTION = _TOKENS["motion"]
_WIDGET_CONTROL_GLYPHS = {"hide": "\ue8bb", "lock": "\ue72e", "unlock": "\ue785"}
_WIDGET_CONTROL_SIZE = _SPACE["icon_small"] + _SPACE["grid"]
_WIDGET_CONTROL_INSET = 2 * (_WIDGET_CONTROL_SIZE + _SPACE["grid"])
_CALENDAR_GLYPH = "\ue787"
_MONTH_CHEVRONS = {-1: "\ue76b", 1: "\ue76c"}
_CHEVRON_IDLE = (1, 0)
_MUSIC_GLYPHS = {"art": "\ue8d6", "previous": "\ue892", "play": "\ue768",
                 "pause": "\ue769", "next": "\ue893"}
_TRANSPORT = ("previous", "toggle", "next")
_MUSIC_TRACK = "music-track"
_CONTROL_IDLE = (1, 0)
_BATTERY_SETTINGS = "battery-settings"
_LOW_BATTERY_PERCENT = 15
_PERFORMANCE_ROWS = (("CPU", "\ue9f5", 0), ("GPU", "\ue7f4", 2), ("RAM", "\ue950", 1))
_NETWORK_SETTINGS = "network-settings"
_NETWORK_GLYPHS = {"offline": "\uf384", "ethernet": "\ue839", "other": "\ue774",
                   "down": "\ue74b", "up": "\ue74a"}
_WIFI_GLYPHS = ("\ueb5a", "\ue872", "\ue873", "\ue874", "\ue701", "\ue701")
_NETWORK_STATUS = ("Disconnected", "Local network", "Limited internet", "Connected")


@dataclass(frozen=True)
class _NetworkSample:
    name: str
    kind: str
    status: int
    bars: int | None
    luid: int
    time: float
    counters: tuple[int, int] | None


@dataclass(frozen=True)
class _NetworkDisplay:
    name: str
    glyph: str
    status: str
    rates: tuple[str, str] = ("—", "—")


_NETWORK_LOADING = _NetworkDisplay("Network", _NETWORK_GLYPHS["other"], "Checking connection")
_NETWORK_OFFLINE = _NetworkDisplay("No connection", _NETWORK_GLYPHS["offline"], _NETWORK_STATUS[0])
_NETWORK_UNAVAILABLE = _NetworkDisplay("Network", _NETWORK_GLYPHS["other"], "Status unavailable")


class _InterfaceRow(C.Structure):
    """MIB_IF_ROW2, including the unused fields needed to preserve its ABI."""
    _fields_ = [
        ("luid", C.c_uint64), ("index", native.D), ("guid", native.D * 4),
        ("alias", C.c_wchar * 257), ("description", C.c_wchar * 257),
        ("address_length", native.D), ("address", C.c_ubyte * 32), ("permanent_address", C.c_ubyte * 32),
        ("mtu", native.D), ("kind", native.D), ("tunnel", native.D), ("media", native.D),
        ("physical_medium", native.D), ("access", native.D), ("direction", native.D),
        ("flags", C.c_ubyte), ("oper_status", native.D), ("admin_status", native.D),
        ("media_state", native.D), ("network_guid", native.D * 4), ("connection_type", native.D),
        ("tx_speed", C.c_uint64), ("rx_speed", C.c_uint64), ("received", C.c_uint64),
        ("in_statistics", C.c_uint64 * 8), ("sent", C.c_uint64), ("out_statistics", C.c_uint64 * 9),
    ]


def _network_counters(adapter):
    library = C.windll.iphlpapi
    guid = (native.D * 4)()
    native._check(_com(adapter, 10, native.I, (native.P,), C.byref(guid)))  # get_NetworkAdapterId
    luid = C.c_uint64()
    convert = native.bind(library, "ConvertInterfaceGuidToLuid", native.D, native.P, native.P)
    if convert(C.byref(guid), C.byref(luid)):
        return 0, None
    row = _InterfaceRow(luid=luid.value)
    read = native.bind(library, "GetIfEntry2", native.D, C.POINTER(_InterfaceRow))
    return luid.value, None if read(C.byref(row)) else (row.received, row.sent)


def _network_property(pointer, index, value, *, optional=False):
    result = _com(pointer, index, native.I, (C.POINTER(type(value)),), C.byref(value))
    if result < 0 and not optional:
        native._check(result)
    return value.value if result >= 0 else None


def _network_sample():
    """Read Windows' preferred connection profile and its local adapter counters."""
    runtime = C.windll.combase
    create = native.bind(runtime, "WindowsCreateString", native.I, native.W.LPCWSTR, native.U,
                         C.POINTER(native.P))
    delete = native.bind(runtime, "WindowsDeleteString", native.I, native.P)
    raw_string = native.bind(runtime, "WindowsGetStringRawBuffer", native.W.LPCWSTR, native.P, native.P)
    activate = native.bind(runtime, "RoGetActivationFactory", native.I, native.P, native.P, C.POINTER(native.P))
    class_name = "Windows.Networking.Connectivity.NetworkInformation"
    name_handle, factory = native.P(), native.P()
    native._check(native.bind(runtime, "RoInitialize", native.I, native.I)(1))  # RO_INIT_MULTITHREADED
    with ExitStack() as resources:
        resources.callback(native.bind(runtime, "RoUninitialize", None))
        native._check(create(class_name, len(class_name), C.byref(name_handle)))
        resources.callback(delete, name_handle)
        statics_iid = native._iid("5074f851-950d-4165-9c15-365619481eea")
        native._check(activate(name_handle, statics_iid, C.byref(factory)))
        resources.callback(native._release_com, factory)

        profile = _network_property(factory, 7, native.P())  # GetInternetConnectionProfile
        if not profile:
            return None
        resources.callback(native._release_com, profile)
        status = _network_property(profile, 7, native.I())  # GetNetworkConnectivityLevel
        if status == 0:
            return None
        profile_name = _network_property(profile, 6, native.P())  # get_ProfileName
        resources.callback(delete, profile_name)
        name = raw_string(profile_name, None)

        adapter = _network_property(profile, 11, native.P())  # get_NetworkAdapter
        kind, bars, luid, counters = "other", None, 0, None
        if adapter:
            resources.callback(native._release_com, adapter)
            iana_type = _network_property(adapter, 8, native.D())  # get_IanaInterfaceType
            kind = {6: "ethernet", 71: "wifi"}.get(iana_type, "other")
            luid, counters = _network_counters(adapter)
        if kind == "wifi":
            profile2 = native._query(profile, "e2045145-4c9f-400c-9150-7ec7d6e2888a")
            resources.callback(native._release_com, profile2)
            reference = _network_property(profile2, 11, native.P(), optional=True)  # GetSignalBars
            if reference:
                resources.callback(native._release_com, reference)
                bars = _network_property(reference, 6, C.c_ubyte(), optional=True)  # IReference<byte>.Value
        fallback_name = {"wifi": "Wi-Fi", "ethernet": "Ethernet", "other": "Network"}
        return _NetworkSample(name or fallback_name[kind], kind, status, bars, luid, monotonic(), counters)


def _rate_text(bytes_per_second):
    rate = bytes_per_second
    for unit in ("B/s", "kB/s", "MB/s", "GB/s"):
        precision = int(unit != "B/s" and rate < 9.95)
        if round(rate, precision) < 1000 or unit == "GB/s":
            return f"{rate:.{precision}f} {unit}"
        rate /= 1000


def _network_display(sample, previous):
    if isinstance(sample, Exception):
        return _NETWORK_UNAVAILABLE
    if sample is None:
        return _NETWORK_OFFLINE
    if sample.kind == "wifi":
        glyph = "\ue701" if sample.bars is None else _WIFI_GLYPHS[min(5, max(0, sample.bars))]
    else:
        glyph = _NETWORK_GLYPHS[sample.kind]
    rates = ("—", "—")
    if (previous and sample.counters is not None and previous.counters is not None and
            (sample.luid, sample.name) == (previous.luid, previous.name) and sample.time > previous.time):
        elapsed = sample.time - previous.time
        rates = tuple(_rate_text((end - start) / elapsed) if end >= start else "—"
                      for start, end in zip(previous.counters, sample.counters))
    return _NetworkDisplay(sample.name, glyph, _NETWORK_STATUS[sample.status], rates)


def _ink(role, mode=None):
    red, green, blue, opacity = theme.color(role, mode)
    return "#" + bytes((red, green, blue)).hex(), round(opacity * 255)


class _WidgetMenu(tk.Menu):
    def __init__(self, parent):
        super().__init__(parent, tearoff=False, font=tk_body_font(parent),
                         postcommand=self.apply_theme)
        self.apply_theme()

    def apply_theme(self):
        # Tk menus are opaque. Composite translucent tokens over the menu base.
        base = theme.glass_tint()
        base_rgb = bytes.fromhex(base[1:])

        def blend(role):
            *rgb, alpha = theme.color(role)
            return "#" + bytes(round(channel * alpha + under * (1 - alpha))
                               for channel, under in zip(rgb, base_rgb)).hex()

        text, _ = _ink("text_primary")
        self.configure(background=base, foreground=text, activebackground=blend("control_fill_hover"),
                       activeforeground=text, disabledforeground=blend("text_secondary"),
                       selectcolor=_ink("accent")[0])


def widget_content_rect(canvas):
    """Return the padded content bounds in DIPs."""
    pad = _SPACE["widget_padding"]
    return pad, pad, max(0, canvas.width - 2 * pad), max(0, canvas.height - 2 * pad)


@contextmanager
def _pixel_centered_plates(canvas):
    """Sample inside the device-pixel edges snapped by Canvas.rounded_path."""
    if not isinstance(canvas, native.Canvas) or not canvas.graphics:
        yield
        return
    state = native.U()
    saved = native.gdip_save(canvas.graphics, C.byref(state)) == 0
    try:
        if saved:
            pixel_offset = native.bind(native.gdiplus, "GdipSetPixelOffsetMode", native.I, native.P, native.I)
            pixel_offset(canvas.graphics, 4)  # PixelOffsetModeHalf
        yield
    finally:
        if saved:
            native.gdip_restore(canvas.graphics, state)


def _music_layout(canvas):
    x, y, width, height = widget_content_rect(canvas)
    grid, icon = _SPACE["grid"], _SPACE["icon_small"]
    line_height = _TYPE["body"]["size"] + grid
    track_height = _SPACE["widget_gap"]
    button_height = icon + 2 * grid
    if height < 2 * line_height + track_height + button_height + 2 * grid:
        track_height -= grid
        button_height -= grid
    button_width = min(2 * icon, width / len(_TRANSPORT))
    button_height = min(button_height, height)
    button_y = y + height - button_height
    track_y = max(y, button_y - grid - track_height)
    art_size = min(_SPACE["dock_icon"] + grid + _TOKENS["radius"]["control"], width,
                   max(0, track_y - y - grid))
    line_height = min(line_height, art_size / 2)
    text_y = y + art_size / 2 - line_height
    text_x = x + art_size + 2 * grid
    text_width = max(0, x + width - text_x)
    controls_x = x + (width - len(_TRANSPORT) * button_width) / 2
    buttons = [(controls_x + i * button_width, button_y, button_width, button_height)
               for i in range(len(_TRANSPORT))]
    return ((x, y, art_size), (text_x, text_y, text_width, line_height),
            (text_x, text_y + line_height, text_width, line_height),
            (x, track_y, width, min(track_height, button_y - track_y)), buttons)


def _music_artwork(canvas, x, y, size, artwork, radius):
    """Fill an antialiased path with a center-cropped image at the target pixel size."""
    if not canvas.graphics or not artwork.image or canvas.px(size) <= 0:
        return False
    path = canvas.rounded_path(x, y, size, size, radius)
    if not path:
        return False
    ptr, status = native.P, native.I
    gdip = native.gdiplus
    brush = ptr()
    state = native.U()
    saved = native.gdip_save(canvas.graphics, C.byref(state)) == 0
    try:
        pixel_offset = native.bind(gdip, "GdipSetPixelOffsetMode", status, ptr, status)
        # PixelOffsetModeHalf places samples at pixel centers inside the exact bounds.
        if not saved or pixel_offset(canvas.graphics, 4):
            return False
        # High-quality bilinear prefilters a large cover, which stays crisp when small.
        native.bind(gdip, "GdipSetInterpolationMode", status, ptr, status)(canvas.graphics, 6)
        dimensions = []
        for axis in ("Width", "Height"):
            value = native.U()
            get_dimension = native.bind(gdip, f"GdipGetImage{axis}", status, ptr, C.POINTER(native.U))
            if get_dimension(artwork.image, C.byref(value)) or not value.value:
                return False
            dimensions.append(value.value)
        width, height = dimensions
        pixels = canvas.px(size)
        scale = pixels / min(width, height)
        # Use a texture fill so GDI+ antialiases the outline as it samples the art.
        create = native.bind(gdip, "GdipCreateTexture", status, ptr, status, C.POINTER(ptr))
        stretch = native.bind(gdip, "GdipScaleTextureTransform", status, ptr, C.c_float, C.c_float, status)
        translate = native.bind(gdip, "GdipTranslateTextureTransform", status, ptr, C.c_float, C.c_float, status)
        left = canvas.px(x) + (pixels - width * scale) / 2
        top = canvas.px(y) + (pixels - height * scale) / 2
        return not (create(artwork.image, 4, C.byref(brush)) or stretch(brush, scale, scale, 0)
                    or translate(brush, left, top, 1) or native.gdip_fill_path(canvas.graphics, brush, path))
    finally:
        if brush:
            native.gdip_delete_brush(brush)
        if saved:
            native.gdip_restore(canvas.graphics, state)
        native.gdip_delete_path(path)


class _TextMetrics(C.Structure):
    _fields_ = [(name, C.c_float) for name in (
        "left", "top", "width", "full_width", "height", "layout_width", "layout_height",
    )] + [("bidi_depth", native.U), ("line_count", native.U)]


class _BitmapHeader(C.Structure):
    _fields_ = [("size", native.D), ("width", native.I), ("height", native.I),
                ("planes", native.W.WORD), ("depth", native.W.WORD),
                ("compression", native.D), ("image_size", native.D),
                ("x_resolution", native.I), ("y_resolution", native.I),
                ("colors", native.D), ("important_colors", native.D)]


class _TargetProperties(C.Structure):
    _fields_ = [("kind", native.I), ("pixel_format", native.I), ("alpha_mode", native.I),
                ("dpi_x", C.c_float), ("dpi_y", C.c_float),
                ("usage", native.I), ("feature_level", native.I)]


class _PointF(C.Structure):
    _fields_ = [("x", C.c_float), ("y", C.c_float)]


def _percent_text(value):
    return "—" if value is None else f"{min(100, max(0, round(value)))}%"


def _sparkline_segments(values, bounds, scale):
    """Map uninterrupted runs to fractional device pixels, preserving sample gaps."""
    left, top, width, height = (edge * scale for edge in bounds)
    step = width / max(1, len(values) - 1)
    points = []
    for index, value in enumerate(values):
        if value is None:
            if points:
                yield points
                points = []
            continue
        x = left + (index * step if len(values) > 1 else width)
        y = top + height * (1 - min(100, max(0, value)) / 100)
        points.append((x, y))
    if points:
        yield points


def _sparkline(canvas, bounds, values, color):
    if not canvas.graphics or bounds[2] <= 0 or bounds[3] <= 0:
        return
    segments = list(_sparkline_segments(values, bounds, canvas.scale))
    if not segments:
        return

    gdip, ptr, status = native.gdiplus, native.P, native.I
    point_ptr = C.POINTER(_PointF)
    add_lines = native.bind(gdip, "GdipAddPathLine2", status, ptr, point_ptr, status)
    add_polygon = native.bind(gdip, "GdipAddPathPolygon", status, ptr, point_ptr, status)
    start_figure = native.bind(gdip, "GdipStartPathFigure", status, ptr)
    make_gradient = native.bind(gdip, "GdipCreateLineBrush", status, point_ptr, point_ptr,
                                native.D, native.D, status, C.POINTER(ptr))
    stroke, fill, pen, ink, gradient = (ptr() for _ in range(5))
    thickness = 2 * _TOKENS["glass"]["border"]["width"]
    _, top, _, height = bounds
    bottom = (top + height) * canvas.scale
    alpha = _ink("text_primary")[1]
    # A translucent wash below the data line stays legible on tinted glass.
    fill_alpha = min(72, 2 * _ink("control_fill_hover")[1])
    try:
        if (native.gdip_path(0, C.byref(stroke)) or native.gdip_path(0, C.byref(fill))
                or native.gdip_create_brush(native.argb(color, alpha), C.byref(ink))
                or native.gdip_pen(ink, thickness * canvas.scale, 2, C.byref(pen))):
            return

        native.bind(gdip, "GdipSetPenLineJoin", status, ptr, status)(pen, 2)  # Round join
        for cap in ("Start", "End"):
            native.bind(gdip, f"GdipSetPen{cap}Cap", status, ptr, status)(pen, 2)  # Round cap

        for points in segments:
            if len(points) == 1:
                x, y = (edge / canvas.scale - thickness / 2 for edge in points[0])
                canvas.plate(x, y, thickness, thickness, color, thickness / 2, alpha)
                continue
            start_figure(stroke)
            add_lines(stroke, (_PointF * len(points))(*(_PointF(*point) for point in points)), len(points))
            area = [*points, (points[-1][0], bottom), (points[0][0], bottom)]
            add_polygon(fill, (_PointF * len(area))(*(_PointF(*point) for point in area)), len(area))

        # Flip at the brush boundary so AA samples at the baseline stay transparent.
        if not make_gradient(C.byref(_PointF(0, top * canvas.scale)), C.byref(_PointF(0, bottom)),
                             native.argb(color, fill_alpha), native.argb(color, 0), 3, C.byref(gradient)):
            native.gdip_fill_path(canvas.graphics, gradient, fill)
        native.gdip_draw_path(canvas.graphics, pen, stroke)
    finally:
        if pen:
            native.gdip_delete_pen(pen)
        for brush in (ink, gradient):
            if brush:
                native.gdip_delete_brush(brush)
        for path in (stroke, fill):
            if path:
                native.gdip_delete_path(path)


class _FontAxisValue(C.Structure):
    _fields_ = [("tag", native.U), ("value", C.c_float)]


def _com(obj, index, result, types, *args):
    return native.com_call(obj, index, result, *types)(obj, *args)


@lru_cache(maxsize=1)
def _text_factories():
    ptr = native.P
    pp = C.POINTER(ptr)
    dwrite, d2d, fonts = ptr(), ptr(), ptr()
    create_dwrite = native.bind(C.windll.dwrite, "DWriteCreateFactory", native.I, native.I, ptr, pp)
    create_d2d = native.bind(C.windll.d2d1, "D2D1CreateFactory", native.I, native.I, ptr, ptr, pp)
    try:
        native._check(create_dwrite(0, native._iid("b859ee5a-d838-4b5b-a2e8-1adc7d93db48"), C.byref(dwrite)))
        native._check(create_d2d(0, native._iid("06152247-6f50-465a-9245-118bfd3b6007"), None, C.byref(d2d)))
        # IDWriteFactory.GetSystemFontCollection
        native._check(_com(dwrite, 3, native.I, (pp, native.BOOL), C.byref(fonts), False))
    except (OSError, AttributeError):
        for resource in (fonts, d2d, dwrite):
            native._release_com(resource)
        raise
    return dwrite, d2d, fonts


@lru_cache(maxsize=None)
def _widget_font(icon):
    _, _, fonts = _text_factories()
    names = ((_TYPE["icon_family"], _TYPE["icon_fallback"]) if icon
             else (_TYPE["family"], _TYPE["family"] + " Text", _TYPE["fallback"]))
    for name in names:
        index, exists = native.U(), native.BOOL()
        # IDWriteFontCollection.FindFamilyName
        native._check(_com(fonts, 5, native.I,
                           (native.W.LPCWSTR, C.POINTER(native.U), C.POINTER(native.BOOL)),
                           name, C.byref(index), C.byref(exists)))
        if exists.value:
            return name
    return names[-1]


def _tabular_runs(value, measure):
    digit_width = max(map(measure, "0123456789"))
    runs = []
    position = 0
    for char in value:
        advance = measure(char)
        cell = digit_width if char.isdecimal() else advance
        runs.append((char, position + (cell - advance) / 2))
        position += cell
    return runs, position


def _text_layout(dwrite, text_format, value, width, height):
    layout = native.P()
    # IDWriteFactory.CreateTextLayout
    native._check(_com(dwrite, 18, native.I,
                       (native.W.LPCWSTR, native.U, native.P, C.c_float, C.c_float, C.POINTER(native.P)),
                       value, len(value.encode("utf-16-le")) // 2, text_format, width, height, C.byref(layout)))
    return layout


def _set_variable_weight(text_format, weight):
    try:
        variable_format = native._query(text_format, "6d3b5641-e550-430d-a85b-b7bf48a93427")
    except OSError:
        return  # Older DirectWrite versions use the format's requested font weight.
    try:
        axis = _FontAxisValue(int.from_bytes(b"wght", "little"), weight)
        # IDWriteTextFormat3.SetFontAxisValues
        native._check(_com(variable_format, 38, native.I, (C.POINTER(_FontAxisValue), native.U),
                           C.byref(axis), 1))
    finally:
        native._release_com(variable_format)


def _text_runs(dwrite, text_format, value, width, height, tabular):
    @lru_cache(maxsize=None)
    def measure(text):
        layout = _text_layout(dwrite, text_format, text, width, height)
        try:
            metrics = _TextMetrics()
            # IDWriteTextLayout.GetMetrics
            native._check(_com(layout, 60, native.I, (C.POINTER(_TextMetrics),), C.byref(metrics)))
            return metrics.full_width
        finally:
            native._release_com(layout)

    if tabular:
        return _tabular_runs(value, measure)
    if measure(value) > width:
        while value and measure(value.rstrip() + "…") > width:
            value = value[:-1]
        value = value.rstrip() + "…"
    return [(value, 0)], 0


def _rasterize_text(width, height, text_format, runs, color, alpha):
    dwrite, d2d, _ = _text_factories()
    ptr, status = native.P, native.I
    pp = C.POINTER(ptr)
    dc, pixels = native.make_dc(None), ptr()
    bitmap, target, brush = None, ptr(), ptr()
    if not dc:
        raise OSError("Unable to allocate widget text DC")
    try:
        create_dib = native.bind(native.gdi, "CreateDIBSection", ptr, ptr, C.POINTER(_BitmapHeader),
                                 native.U, pp, ptr, native.D)
        info = _BitmapHeader(size=C.sizeof(_BitmapHeader), width=width, height=-height, planes=1, depth=32)
        bitmap = create_dib(dc, C.byref(info), 0, C.byref(pixels), None, 0)
        if not bitmap:
            raise OSError("Unable to allocate widget text bitmap")
        old_bitmap = native.select(dc, bitmap)

        properties = _TargetProperties(pixel_format=87, alpha_mode=1, dpi_x=96, dpi_y=96)
        # ID2D1Factory.CreateDCRenderTarget and ID2D1DCRenderTarget.BindDC
        native._check(_com(d2d, 16, status, (C.POINTER(_TargetProperties), pp),
                           C.byref(properties), C.byref(target)))
        native._check(_com(target, 57, status, (ptr, native.RECT), dc, C.byref(native.W.RECT(0, 0, width, height))))
        _com(target, 34, None, (native.I,), 2)  # Grayscale text antialiasing on transparent pixels
        rgba = (C.c_float * 4)(*(channel / 255 for channel in (*bytes.fromhex(color[1:]), alpha)))
        native._check(_com(target, 8, status, (ptr, ptr, pp), rgba, None, C.byref(brush)))
        _com(target, 48, None, ())  # BeginDraw
        try:
            _com(target, 47, None, (ptr,), (C.c_float * 4)())  # Clear to transparent
            for text, offset in runs:
                layout = _text_layout(dwrite, text_format, text, width, height)
                try:
                    # DrawTextLayout takes a D2D1_POINT_2F by value.
                    _com(target, 28, None, (_PointF, ptr, ptr, native.U), _PointF(offset, 0), layout, brush, 2)
                finally:
                    native._release_com(layout)
        finally:
            native._check(_com(target, 49, status, (ptr, ptr), None, None))  # EndDraw

        return C.string_at(pixels, width * height * 4)
    finally:
        for resource in (brush, target):
            native._release_com(resource)
        if bitmap:
            native.select(dc, old_bitmap)
            native.delete(bitmap)
        native.delete_dc(dc)


def _widget_pixels(width, height, value, pixels, weight, color, alpha, tabular, icon, center):
    text_format = native.P()
    try:
        dwrite, _, fonts = _text_factories()
        family = _widget_font(icon)
        ptr, integer = native.P, native.I
        while True:
            # IDWriteFactory.CreateTextFormat, with the actual requested weight.
            native._check(_com(dwrite, 15, integer,
                               (native.W.LPCWSTR, ptr, integer, integer, integer, C.c_float,
                                native.W.LPCWSTR, C.POINTER(ptr)),
                               family, fonts, weight, 0, 5, pixels, "", C.byref(text_format)))
            if family.startswith(_TYPE["family"]):
                _set_variable_weight(text_format, weight)
            if center and not tabular:
                native._check(_com(text_format, 3, integer, (integer,), 2))  # Center horizontally
            native._check(_com(text_format, 4, integer, (integer,), 2))  # Center vertically
            native._check(_com(text_format, 5, integer, (integer,), 1))  # No wrap
            runs, advance = _text_runs(dwrite, text_format, value, width, height, tabular)
            if advance <= width or pixels == 1:
                break
            native._release_com(text_format)
            text_format = ptr()
            pixels = max(1, min(pixels - 1, int(pixels * width / advance)))
        if center and tabular:
            runs = [(text, offset + (width - advance) / 2) for text, offset in runs]
        return _rasterize_text(width, height, text_format, runs, color, alpha)
    finally:
        native._release_com(text_format)


_cached_widget_pixels = lru_cache(maxsize=384)(_widget_pixels)


def _draw_text_bitmap(canvas, left, top, width, height, pixels):
    ptr, status = native.P, native.I
    image = ptr()
    make_image = native.bind(native.gdiplus, "GdipCreateBitmapFromScan0", status,
                             status, status, status, status, ptr, C.POINTER(ptr))
    if make_image(width, height, width * 4, 0xE200B, pixels, C.byref(image)):
        raise OSError("Unable to composite widget text")
    try:
        if native.gdip_draw_image(canvas.graphics, image, left, top, width, height):
            raise OSError("Unable to draw widget text bitmap")
        # The GDI+ bitmap borrows pixels until the draw is flushed.
        native.bind(native.gdiplus, "GdipFlush", status, ptr, status)(canvas.graphics, 1)
    finally:
        native.gdip_delete_image(image)


def _widget_text(canvas, bounds, value, size, weight, role, *, tabular=False, icon=False,
                 center=False, ink=None, cache=False):
    """Draw weighted, alpha-blended text on either of the native widget canvases."""
    x, y, w, h = bounds
    if not value or w <= 0 or h <= 0:
        return
    color, alpha = ink if ink is not None else _ink(role)
    if not isinstance(canvas, native.Canvas) and not isinstance(canvas.graphics, native.P):
        return canvas.text(*bounds, value, size, color, weight, center, icon)
    left, top = canvas.px(x), canvas.px(y)
    # Cached text keeps the same pixel dimensions as it translates between cells.
    width, height = ((canvas.px(w), canvas.px(h)) if cache else
                     (canvas.px(x + w) - left, canvas.px(y + h) - top))
    if width <= 0 or height <= 0:
        return
    if canvas.graphics:
        try:
            font_size = max(1, size * canvas.scale if icon and center else canvas.px(size))
            if icon:
                # A fraction of a pixel too wide would swap the glyph for an ellipsis.
                font_size = max(1, min(font_size, width))
            rasterize = _cached_widget_pixels if cache else _widget_pixels
            pixels = rasterize(width, height, value, font_size, weight, color, alpha, tabular, icon, center)
            _draw_text_bitmap(canvas, left, top, width, height, pixels)
            return
        except (OSError, AttributeError):
            return canvas.text(*bounds, value, size, color, weight, center, icon)

    families = (_TYPE["icon_family"], _TYPE["icon_fallback"]) if icon else (_TYPE["family"], _TYPE["fallback"])
    _gdi_widget_text(canvas, bounds, value, size, weight, color, families[-1], tabular, icon, center)




def _gdi_widget_text(canvas, bounds, value, size, weight, color, family, tabular, icon, center):
    x, y, w, h = bounds
    rect = canvas.rect(x, y, w, h)
    get_extent = native.bind(native.gdi, "GetTextExtentPoint32W", native.BOOL, native.P,
                             native.W.LPCWSTR, native.I, C.POINTER(native.W.SIZE))
    old = native.select(canvas.dc, native.font(canvas.px(size), weight, family))
    try:
        native.set_text(canvas.dc, native.rgb(color))

        def measure(char):
            extent = native.W.SIZE()
            get_extent(canvas.dc, char, len(char), C.byref(extent))
            return extent.cx

        if tabular:
            pixels = canvas.px(size)
            runs, advance = _tabular_runs(value, measure)
            width = rect.right - rect.left
            while advance > width and pixels > 1:
                pixels = max(1, min(pixels - 1, int(pixels * width / advance)))
                native.select(canvas.dc, native.font(pixels, weight, family))
                runs, advance = _tabular_runs(value, measure)
            if center:
                runs = [(text, offset + (width - advance) / 2) for text, offset in runs]
        else:
            runs = [(value, 0)]
        for part, offset in runs:
            part_rect = native.W.RECT(rect.left + round(offset), rect.top, rect.right, rect.bottom)
            flags = 0x0824 | (0 if tabular or icon else 0x8000) | int(center and not tabular)
            native.draw_text(canvas.dc, part, -1, C.byref(part_rect), flags)
    finally:
        native.select(canvas.dc, old)


def widget_header(canvas, text, glyph, y=None, *, title=False, control_inset=0):
    """Draw a padded widget heading with a Fluent icon."""
    x, top, width, _ = widget_content_rect(canvas)
    y = top if y is None else y
    width -= control_inset
    icon_size, gap = _SPACE["icon_small"], _SPACE["grid"]
    typography = _TYPE["title" if title else "caption"]
    if glyph:
        _widget_text(canvas, (x, y, icon_size, icon_size), glyph, icon_size, _TYPE["body"]["weight"],
                     "icon", icon=True)
        x += icon_size + gap
        width -= icon_size + gap
    _widget_text(canvas, (x, y, width, icon_size), text.upper() if typography.get("uppercase") else text,
                 typography["size"], typography["weight"], "text_primary" if title else "text_secondary")


def _battery_glyph(percent, charging):
    if percent is None:
        return "\ue996"
    level = percent // 10
    if level == 10:
        return "\uea93" if charging else "\ue83f"
    if charging and level == 9:
        return "\ue83e"
    return chr((0xE85A if charging else 0xE850) + level)


def _battery_reading():
    power = shell.PowerStatus()
    read = native.bind(C.windll.kernel32, "GetSystemPowerStatus", native.BOOL, C.POINTER(shell.PowerStatus))
    if not read(C.byref(power)) or power.flags == 255:
        return None, False, "Battery unavailable"
    if power.flags & 128:
        return None, False, "No battery"
    if power.percentage > 100:
        return None, False, "Battery unavailable"

    if power.flags & 8:
        return power.percentage, True, "Charging"
    if power.ac == 1:
        return power.percentage, False, "Fully charged" if power.percentage == 100 else "Plugged in"
    if power.ac != 0:
        return power.percentage, False, "Status unavailable"
    detail = "Discharging"
    if power.remaining != 0xFFFFFFFF:
        hours, minutes = divmod((power.remaining + 59) // 60, 60)
        duration = f"{hours}h {minutes:02}m" if hours else f"{minutes}m"
        detail += f" · {duration}"
    return power.percentage, False, detail


def calendar_grid(year, month, sunday):
    """Return six complete weeks of (year, month, day) cells."""
    weeks = calendar.Calendar(firstweekday=calendar.SUNDAY if sunday else calendar.MONDAY)
    cells = list(weeks.itermonthdays3(year, month))
    if len(cells) < 42:
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        last_year, last_month, last_day = cells[-1]
        start = last_day + 1 if (last_year, last_month) == (next_year, next_month) else 1
        cells.extend((next_year, next_month, day) for day in range(start, start + 42 - len(cells)))
    return cells


def month_progress(start, now, speed):
    elapsed_ms = (now - start) * 1000
    return ease(elapsed_ms / _MOTION["open_close_ms"] * (speed / 100)) if speed else 1


@contextmanager
def _calendar_clip(canvas, bounds):
    """Clip the sliding grids to the padded viewport, including partially visible cells."""
    rect = canvas.rect(*bounds)
    if canvas.graphics:
        set_clip = native.bind(native.gdiplus, "GdipSetClipRectI", native.I, native.P,
                               native.I, native.I, native.I, native.I, native.I)
        state = native.U()
        saved = native.gdip_save(canvas.graphics, C.byref(state)) == 0
        try:
            if saved:
                set_clip(canvas.graphics, rect.left, rect.top,
                         rect.right - rect.left, rect.bottom - rect.top, 1)
            yield
        finally:
            if saved:
                native.gdip_restore(canvas.graphics, state)
    else:
        save = native.bind(native.gdi, "SaveDC", native.I, native.P)
        restore = native.bind(native.gdi, "RestoreDC", native.BOOL, native.P, native.I)
        intersect = native.bind(native.gdi, "IntersectClipRect", native.I, native.P,
                                native.I, native.I, native.I, native.I)
        state = save(canvas.dc)
        try:
            if state:
                intersect(canvas.dc, rect.left, rect.top, rect.right, rect.bottom)
            yield
        finally:
            if state:
                restore(canvas.dc, state)


DIMENSIONS = {
    "Clock": (218, 112), "Date": (212, 104), "Calendar": (268, 218),
    "Performance": (228, 152), "Network": (204, 106), "Battery": (204, 106),
    "Music": (278, 146), "Weather": (208, 106), "Timer": (208, 106),
}
_WIDTH_LIMITS = (156, 480)
_HEIGHT_LIMITS = (100, 420)

_DRAG_THRESHOLD = 4  # DIP
_SNAP_THRESHOLD = 12  # DIP
_RESIZE_CORNER = 22  # DIP
_key_state = native.bind(native.user, "GetAsyncKeyState", C.c_short, native.I)


@dataclass(frozen=True)
class _Display:
    device: str
    screen: tuple
    work: tuple
    scale: float


def _displays():
    displays = []
    for device, handle in native.display_handles().items():
        info = native.Monitor(C.sizeof(native.Monitor))
        if native.get_monitor(handle, C.byref(info)):
            left, top, right, bottom = screen = tuple(
                getattr(info.monitor, edge) for edge in ("left", "top", "right", "bottom"))
            work, scale = native.desktop(point=((left + right) // 2, (top + bottom) // 2))
            displays.append(_Display(device, screen, work, scale))
    return displays


def _nearest_display(displays, x, y):
    def distance(display):
        left, top, right, bottom = display.screen
        return max(left - x, 0, x - right + 1) ** 2 + max(top - y, 0, y - bottom + 1) ** 2

    return min(displays, key=distance)


@dataclass
class _Drag:
    name: str
    start: tuple
    offset: tuple
    origin: tuple
    display: _Display
    resizing: bool
    active: bool = False
    pending: bool = False
    sample: tuple = ()


def _snap_position(x, y, width, height, display, neighbors, *, bypass=False):
    """Snap a pixel rectangle and return the sides to highlight on the card."""
    if bypass:
        return x, y, ()
    tolerance = _SNAP_THRESHOLD * display.scale

    def align(start, size, axis, other_start, other_size):
        end = start + size
        candidates = [
            (target - edge, side)
            for bounds in (display.work, display.screen)
            for target, edge, side in ((bounds[axis], start, 0), (bounds[axis + 2], end, 1))
        ]
        other_axis = 1 - axis
        for bounds in neighbors:
            gap = max(bounds[other_axis] - (other_start + other_size),
                      other_start - bounds[other_axis + 2], 0)
            if gap <= tolerance:
                candidates.extend((target - edge, side)
                                  for target in (bounds[axis], bounds[axis + 2])
                                  for edge, side in ((start, 0), (end, 1)))
        delta, side = min(candidates, key=lambda item: abs(item[0]))
        return (start + delta, (axis, side)) if abs(delta) <= tolerance else (start, None)

    new_x, vertical = align(x, width, 0, y, height)
    new_y, horizontal = align(y, height, 1, x, width)
    return new_x, new_y, tuple(guide for guide in (vertical, horizontal) if guide is not None)


def _paint_snap_guides(canvas, guides, accent):
    width = _TOKENS["glass"]["border"]["width"]
    inset = _TOKENS["radius"]["widget"]
    opacity = _ink("label")[1]
    for axis, end in guides:
        if axis == 0:
            x = canvas.width - 2 * width if end else width
            canvas.plate(x, inset, width, canvas.height - 2 * inset, accent, width / 2, opacity)
        else:
            y = canvas.height - 2 * width if end else width
            canvas.plate(inset, y, canvas.width - 2 * inset, width, accent, width / 2, opacity)


def constrain(box, width, height):
    x, y, w, h = box
    w = min(width, max(_WIDTH_LIMITS[0], min(_WIDTH_LIMITS[1], round(w))))
    h = min(height, max(_HEIGHT_LIMITS[0], min(_HEIGHT_LIMITS[1], round(h))))
    return {
        "x": min(width - w, max(0, round(x))),
        "y": min(height - h, max(0, round(y))),
        "w": w, "h": h,
    }


@dataclass
class _WidgetHover:
    visible: bool = False
    transition: Transition | None = None
    timer: str | None = None

    def opacity(self, now, speed):
        return self.transition.sample(now, speed)[0] if self.transition else float(self.visible)

    def set_visible(self, visible, now, speed):
        if self.visible == visible:
            return False
        start = self.opacity(now, speed), 0
        self.visible = visible
        self.transition = Transition(start, (float(visible), 0), now)
        return True


class Widgets:
    def __init__(self, desktop):
        self.desktop = desktop
        self.surfaces = {
            name: native.Surface(f"GlassDesk {name}",
                                 lambda surface, canvas, name=name: self.paint_surface(name, surface, canvas),
                                 lambda event, surface, x, y, name=name: self.event(name, event, surface, x, y))
            for name in settings.WIDGETS
        }
        self.drag = None
        self.displays = []
        self.widget_displays = {}
        self.guide = None
        self.calendar_month = None
        self.month_slide = None
        self.month_timer = None
        self.chevrons = {}
        self.selected_day = 0
        self.history = deque(maxlen=36)
        self._performance_sample = None
        self._network_previous = None
        self._network_display = _NETWORK_LOADING
        self._network_pending = False
        self._network_due = 0
        self._network_motion = None
        self._network_timer = None
        self._battery_state = None
        self.scrub = Scrubber(lambda: self.desktop.island_controller.media)
        self.focus_timer = FocusTimer(monotonic)
        self.transport = {}
        self.transport_timer = None

    def visible(self, name):
        return self.surfaces[name].visible

    def telemetry_visible(self):
        return any(self.visible(name) for name in ("Performance", "Battery", "Network"))

    def shown(self, name):
        return self.desktop.cfg["widget_layout"].get(name, {}).get("show", name == "Clock")

    def locked(self, name):
        return self.desktop.cfg["widget_layout"].get(name, {}).get("locked", False)

    def limits(self):
        d = self.desktop
        left, top, right, bottom = d.area
        return round((right - left) / d.scale), round((bottom - top) / d.scale)

    def geometry(self, name):
        d = self.desktop
        width, height = self.limits()
        w, h = DIMENSIONS[name]
        near_right = d.cfg["clock_side"] == "right"
        y, column_width, inset = 88, 0, 20
        for other in settings.WIDGETS:
            if other == name or self.shown(other):
                entry = d.cfg["widget_layout"].get(other, {})
                ww, hh = entry.get("w", DIMENSIONS[other][0]), entry.get("h", DIMENSIONS[other][1])
                if y > 88 and y + hh > height - 72:
                    inset += column_width + 12
                    y, column_width = 88, 0
                if other == name:
                    x = width - ww - inset if near_right else inset
                    break
                y += hh + 12
                column_width = max(column_width, ww)
        saved = d.cfg["widget_layout"].get(name, {})
        return constrain((saved.get("x", x), saved.get("y", y),
                          saved.get("w", w), saved.get("h", h)), width, height)

    def layout(self):
        d = self.desktop
        # Desktop's queued theme.on_change handler styles the surfaces (and
        # invalidates their content) before calling this layout.
        menu = getattr(getattr(d, "dock_controller", None), "open_menu", None)
        if isinstance(menu, _WidgetMenu):
            menu.apply_theme()
            for submenu in menu.winfo_children():
                if isinstance(submenu, _WidgetMenu):
                    submenu.apply_theme()
        self.displays = _displays() or [_Display("", d.area, d.area, d.scale)]
        for name, surface in self.surfaces.items():
            dragging = self.drag is not None and self.drag.name == name
            if d.cfg["widget"] and d.summoned and self.shown(name) and not d.island_controller.fullscreen:
                if dragging and not self.locked(name):
                    continue
                if dragging:
                    self.drag = None
                self.place_saved(name)
            else:
                if dragging:
                    self.drag = None
                hover = getattr(surface, "widget_hover", None)
                if hover is not None:
                    if hover.timer is not None:
                        d.root.after_cancel(hover.timer)
                    surface.widget_hover = None
                surface.hide()
                if name == "Network":
                    self._network_previous = None
                    self._network_display = _NETWORK_LOADING
                    self._network_due = 0
                    self._network_motion = None
        if self.guide and self.drag is None:
            self.set_guide(None)

    def place_saved(self, name):
        d = self.desktop
        saved = d.cfg["widget_layout"].get(name, {})
        if "screen_x" in saved and "screen_y" in saved:
            x, y = saved["screen_x"], saved["screen_y"]
            w, h = saved.get("w", DIMENSIONS[name][0]), saved.get("h", DIMENSIONS[name][1])
            display = next((item for item in self.displays if item.device == saved.get("display")), None)
            if display is None:
                display = _nearest_display(self.displays, x, y)
                x, y, w, h = self.clamp_to_work_area(x, y, w, h, display)
            else:
                x, y, w, h = self.keep_visible(x, y, w, h, display)
            self.place(name, x, y, w, h, display)
        elif spot := self.beside_saved(name, saved):
            self.place(name, *spot)
        else:
            box = self.geometry(name)
            left, top = d.area[:2]
            display = next((item for item in self.displays if item.work == d.area),
                           _Display("", d.area, d.area, d.scale))
            self.place(name, left + round(box["x"] * d.scale), top + round(box["y"] * d.scale),
                       box["w"], box["h"], display)

    def beside_saved(self, name, saved):
        """Line up a new card under (or over) the column the user already arranged."""
        layout = self.desktop.cfg["widget_layout"]
        waiting = [new for new in ("Weather", "Timer") if self.shown(new)
                   and not {"x", "y", "screen_x"} & set(layout.get(new, {}))]
        if name not in waiting:
            return None
        cards = []
        for other in settings.WIDGETS:
            entry = layout.get(other, {})
            display = next((item for item in self.displays if item.device == entry.get("display")), None)
            if other in waiting or not self.shown(other) or display is None or "screen_x" not in entry:
                continue
            w, h = entry.get("w", DIMENSIONS[other][0]), entry.get("h", DIMENSIONS[other][1])
            cards.append((entry["screen_y"] + round(h * display.scale), entry["screen_y"], entry["screen_x"], w, h,
                          display))
        if not cards:
            return None
        bottom, _, x, w, h, display = max(cards, key=lambda card: card[0])
        w = w if DIMENSIONS[name][0] - 20 <= w <= 300 else DIMENSIONS[name][0]
        h = h if 100 <= h <= 130 else DIMENSIONS[name][1]
        step = round((h + 12) * display.scale)
        order = waiting.index(name)
        y = bottom + round(12 * display.scale) + order * step
        if bottom + len(waiting) * step > display.work[3]:
            column = [card for card in cards if card[5] is display and abs(card[2] - x) < round(w * display.scale)]
            y = min(card[1] for card in column) - (order + 1) * step
        if y < display.work[1]:
            return None
        return x, y, w, h, display

    @staticmethod
    def clamp_to_work_area(x, y, w, h, display):
        left, top, right, bottom = display.work
        w = min(w, (right - left) / display.scale)
        h = min(h, (bottom - top) / display.scale)
        return (min(right - round(w * display.scale), max(x, left)),
                min(bottom - round(h * display.scale), max(y, top)), w, h)

    def keep_visible(self, x, y, w, h, display):
        width, height = round(w * display.scale), round(h * display.scale)
        visible_area = sum(
            max(0, min(x + width, right) - max(x, left)) * max(0, min(y + height, bottom) - max(y, top))
            for left, top, right, bottom in (item.screen for item in self.displays)
        )
        if visible_area >= width * height / 2:
            return x, y, w, h
        return self.clamp_to_work_area(x, y, w, h, display)

    def place(self, name, x, y, w, h, display):
        self.widget_displays[name] = display
        self.surfaces[name].place(x, y, w, h, display.scale, self.desktop.cfg["clock_topmost"])

    def refresh_data(self):
        if self.visible("Battery"):
            reading = _battery_reading()
            if reading != self._battery_state:
                self._battery_state = reading
                self.surfaces["Battery"].redraw()
        if self.visible("Performance") and self.history:
            # Island assigns a fresh tuple per telemetry result, even for equal readings.
            sample = self.desktop.island_controller.samples
            if sample is not self._performance_sample:
                self._performance_sample = sample
                self.surfaces["Performance"].redraw()
        if self.visible("Network") and not self._network_pending and monotonic() >= self._network_due:
            self._network_pending = True
            self._network_due = monotonic() + 1
            self.desktop.island_controller.worker.submit(_network_sample, self._network_loaded)
        if self.visible("Music"):
            self.surfaces["Music"].redraw()

    def _network_loaded(self, sample):
        self._network_pending = False
        if not self.visible("Network"):
            return
        display = _network_display(sample, self._network_previous)
        self._network_previous = sample if isinstance(sample, _NetworkSample) else None
        if display != self._network_display:
            self._network_display = display
            self.surfaces["Network"].redraw()

    def update_timer(self):
        """Advance the focus timer once a second, including while its card is hidden."""
        timer = getattr(self, "focus_timer", None)
        if timer is None or not timer.running:
            return
        minutes = timer.minutes
        if timer.expired():
            self.desktop.status = f"Focus timer finished · {minutes} minutes"
            native.bind(native.user, "MessageBeep", native.BOOL, native.U)(0x40)
        if self.visible("Timer"):
            self.surfaces["Timer"].redraw()

    def timer_action(self, action, *arguments):
        action(*arguments)
        self.surfaces["Timer"].redraw()

    def tick(self, minute_changed):
        self.update_timer()
        for name in ("Clock", "Date", "Calendar"):
            if self.visible(name) and (minute_changed or (name == "Clock" and self.desktop.cfg["clock_seconds"])):
                self.surfaces[name].redraw()

    def change_widget(self, name, **values):
        d = self.desktop
        profile = d.edition.load(d.path)
        profile["widget_layout"].setdefault(name, {}).update(values)
        d.apply_settings(profile, save=True)
        d.sync_widget_controls()

    def toggle_lock(self, name):
        self.change_widget(name, locked=not self.locked(name))

    def hide(self, name):
        self.change_widget(name, show=False)

    def hidden_widget_items(self):
        """Return (label, restore callback) pairs in widget gallery order."""
        return [(name, lambda name=name: self.change_widget(name, show=True))
                for name in settings.WIDGETS if not self.shown(name)]

    def update_hover(self, surface, event, x, y):
        hover = getattr(surface, "widget_hover", None)
        if hover is None or event not in ("move", "leave") or not surface.position:
            return
        _, _, width, height = surface.position
        inside = event == "move" and 0 <= x < width / surface.scale and 0 <= y < height / surface.scale
        if hover.set_visible(inside, monotonic(), surface.animation_speed) and hover.timer is None:
            self.animate_hover(surface, hover)

    def animate_hover(self, surface, hover):
        hover.timer = None
        if not surface.visible:
            return
        opacity = hover.opacity(monotonic(), surface.animation_speed)
        if opacity == float(hover.visible):
            hover.transition = None
        else:
            hover.timer = self.desktop.root.after(FRAME_MS, self.animate_hover, surface, hover)
        surface.redraw()

    def event(self, name, event, surface, x, y):
        d = self.desktop
        d.surface_event(event, surface, x, y)
        self.update_hover(surface, event, x, y)
        if name == "Calendar" and event in ("move", "down", "up", "leave", "cancel"):
            self.calendar_pointer(event, surface, x, y)
        if event == "context":
            d.defer(self.menu, name)
            return True
        if name == "Music" and event in ("move", "down", "up", "leave", "cancel"):
            if self.music_pointer(event, surface, x, y):
                return True
        if name == "Network" and event in ("move", "down", "up", "leave", "cancel"):
            if self._network_pointer(event, surface, x, y, schedule=d.defer):
                return True
        drag = self.drag
        if event == "cancel":
            if drag and drag.name == name:
                self.drag = None
                if drag.active:
                    d.defer(self.layout)
            return
        if event not in ("down", "move", "up") or not surface.position:
            return
        left, top, w, h = surface.position
        scale = surface.scale
        px, py = left + round(x * scale), top + round(y * scale)
        if event == "down":
            width, height = round(w / scale), round(h / scale)
            if (self.locked(name) or not (0 <= x < width and 0 <= y < height)
                    or any(hit[0] <= x < hit[2] and hit[1] <= y < hit[3] for hit in surface.hits)):
                return False
            resizing = x >= width - _RESIZE_CORNER and y >= height - _RESIZE_CORNER
            display = self.widget_displays[name]
            self.drag = _Drag(name, (px, py), (x, y), (left, top, width, height), display, resizing)
            return True
        if drag and drag.name == name:
            dx, dy = px - drag.start[0], py - drag.start[1]
            drag.active |= dx * dx + dy * dy >= (_DRAG_THRESHOLD * drag.display.scale) ** 2
            drag.sample = px, py, bool(_key_state(0x12) & 0x8000)  # VK_MENU (Alt)
            if event == "up":
                self.drag = None
                if drag.active:
                    d.defer(self.finish_drag, drag)
            elif drag.active and not drag.pending:
                drag.pending = True
                d.defer(self.paint_frame, drag)
            return drag.active

    def drag_geometry(self, drag):
        px, py, alt = drag.sample
        x, y, w, h = drag.origin
        if drag.resizing:
            display = drag.display
            dx, dy = (px - drag.start[0]) / display.scale, (py - drag.start[1]) / display.scale
            max_w = max(w, (display.screen[2] - x) / display.scale)
            max_h = max(h, (display.screen[3] - y) / display.scale)
            size = constrain((0, 0, w + dx, h + dy), int(max_w), int(max_h))
            return x, y, size["w"], size["h"], display, ()

        display = _nearest_display(self.displays, px, py)
        x, y = px - round(drag.offset[0] * display.scale), py - round(drag.offset[1] * display.scale)
        neighbors = []
        for name, surface in self.surfaces.items():
            if name != drag.name and surface.visible and surface.position:
                left, top, width, height = surface.position
                neighbors.append((left, top, left + width, top + height))
        x, y, guides = _snap_position(x, y, round(w * display.scale), round(h * display.scale),
                                      display, neighbors, bypass=alt or not self.desktop.cfg["widget_snap"])
        return x, y, w, h, display, guides

    def set_guide(self, guide):
        if guide != self.guide:
            previous, self.guide = self.guide, guide
            for name in {entry[0] for entry in (previous, guide) if entry}:
                self.surfaces[name].redraw()

    def paint_frame(self, drag):
        drag.pending = False
        if self.drag is drag and not self.locked(drag.name):
            x, y, w, h, display, guides = self.drag_geometry(drag)
            self.set_guide((drag.name, guides) if guides else None)
            self.place(drag.name, x, y, w, h, display)

    def finish_drag(self, drag):
        self.set_guide(None)
        if not self.surfaces[drag.name].visible or self.locked(drag.name):
            return
        x, y, w, h, display, _ = self.drag_geometry(drag)
        x, y, w, h = self.keep_visible(x, y, w, h, display)
        self.change_widget(drag.name, screen_x=x, screen_y=y, display=display.device, w=round(w), h=round(h))

    def build_menu(self, name):
        d = self.desktop
        menu = _WidgetMenu(d.root)
        menu.add_command(label="Hide", command=lambda: self.hide(name))
        locked = tk.BooleanVar(menu, value=self.locked(name))
        menu.add_checkbutton(label="Lock position", variable=locked,
                             command=lambda: self.change_widget(name, locked=locked.get()))
        size = _WidgetMenu(menu)
        for label, dimensions in (("Compact", (_WIDTH_LIMITS[0], _HEIGHT_LIMITS[0])),
                                  ("Default", DIMENSIONS[name]),
                                  ("Large", (_WIDTH_LIMITS[1], _HEIGHT_LIMITS[1]))):
            w, h = dimensions
            size.add_command(label=label, command=lambda w=w, h=h: self.change_widget(name, w=w, h=h))
        menu.add_cascade(label="Size", menu=size, state="disabled" if locked.get() else "normal")
        menu.add_separator()
        menu.add_command(label="Settings", command=lambda: d.open_settings(page="widgets"))
        return menu

    def menu(self, name):
        self.desktop.dock_controller.popup(self.build_menu(name))

    def paint_surface(self, name, surface, canvas):
        if getattr(surface, "widget_hover", None) is None:
            surface.widget_hover = _WidgetHover()
        hover = surface.widget_hover
        opacity = hover.opacity(monotonic(), surface.animation_speed)
        controls_present = hover.visible or opacity > 0
        self.paint(name, surface, canvas, control_inset=_WIDGET_CONTROL_INSET)
        if controls_present and not self.locked(name):
            end_x, end_y = canvas.width - 7, canvas.height - 7
            grip, _ = _ink("icon")
            for length in (4, 8, 12):
                canvas.line(end_x - length, end_y, end_x, end_y - length, grip)
        if self.guide and self.guide[0] == name:
            _paint_snap_guides(canvas, self.guide[1], _ink("accent")[0])
        if controls_present:
            self.paint_controls(name, surface, canvas, opacity, hover.visible)

    def paint_controls(self, name, surface, canvas, opacity, interactive):
        pad, gap, icon = (_SPACE[key] for key in ("widget_padding", "grid", "icon_small"))
        size = _WIDGET_CONTROL_SIZE
        lock_icon = "lock" if self.locked(name) else "unlock"
        d = self.desktop
        actions = (
            ("widget-hide", "hide", lambda: d.defer(self.hide, name)),
            ("widget-lock", lock_icon, lambda: d.defer(self.toggle_lock, name)),
        )
        color, alpha = _ink("icon")
        fill, fill_alpha = _ink("control_fill_hover")
        if opacity and name in ("Battery", "Date", "Weather", "Timer"):
            # These cards use their full width, so the buttons get a plate of their own.
            width = 2 * size + gap + 8
            canvas.plate(canvas.width - pad - width + 4, pad - 4, width, size + 8,
                         "#eef2f8" if theme.mode() == "light" else "#18212e", (size + 8) / 2,
                         round(225 * opacity))
        for i, (key, icon_name, action) in enumerate(actions):
            x = canvas.width - pad - size - i * (size + gap)
            if interactive:
                canvas.hit(x, pad, size, size, action, key=key)
            hover = surface.motion.hover(key)
            scale = 1 + (_MOTION["press_scale"] - 1) * surface.motion.press(key)
            inset = size * (1 - scale) / 2
            bounds = x + inset, pad + inset + _MOTION["hover_lift"] * hover, size * scale, size * scale
            if hover and opacity:
                canvas.plate(*bounds, fill, _TOKENS["radius"]["control"] * scale,
                             round(fill_alpha * hover * opacity))
            if opacity:
                _widget_text(canvas, bounds, _WIDGET_CONTROL_GLYPHS[icon_name], icon * scale,
                             _TYPE["body"]["weight"], "icon", center=True, icon=True,
                             ink=(color, round(alpha * opacity)), cache=True)

    def paint(self, name, surface, canvas, *, control_inset=0):
        d = self.desktop
        d.background(surface, canvas)
        now = datetime.now()
        if name == "Clock":
            self.clock(canvas, now)
        elif name == "Date":
            fmt = d.cfg["date_format"]
            if fmt == "iso":
                detail = clock_model.date_text(now, fmt)
            else:
                # A long month still fits beside the day number on a narrow card.
                long_name = fmt != "short" and (len(now.strftime("%B")) < 9 or canvas.width > 220)
                detail = now.strftime("%B %Y" if long_name else "%b %Y")
            widget_cards.date(_widget_text, canvas, widget_content_rect(canvas), now, detail)
        elif name == "Calendar":
            self.calendar(surface, canvas, now, control_inset=control_inset)
        elif name == "Music":
            self.music(surface, canvas, control_inset=control_inset)
        elif name == "Weather":
            panels = getattr(d.island_controller, "_panels", {})
            panel = panels.get("weather") if isinstance(panels, dict) else None
            reading = getattr(panel, "reading", None)
            bounds = widget_content_rect(canvas)
            widget_cards.weather(_widget_text, canvas, bounds, reading, getattr(panel, "summary", ""))
            open_city = ((lambda: d.defer(d.open_settings)) if reading is None else
                         (lambda: d.defer(d.island_controller.show, "weather")))
            canvas.hit(bounds[0], bounds[1], min(bounds[3], bounds[2] * .42), bounds[3], open_city, key="weather-open")
        elif name == "Timer":
            widget_cards.timer(_widget_text, canvas, widget_content_rect(canvas), self.focus_timer,
                               getattr(surface, "motion", None), lambda *action: d.defer(self.timer_action, *action))
        else:
            self.system(name, surface, canvas, control_inset=control_inset)

    def clock(self, canvas, now):
        cfg = self.desktop.cfg
        seconds = cfg["clock_seconds"]
        x, y, width, height = widget_content_rect(canvas)
        if cfg["clock_mode"] == "expanded":
            caption_height = _SPACE["icon_small"]
            widget_header(canvas, clock_model.date_text(now, cfg["date_format"]), _CALENDAR_GLYPH,
                          y + height - caption_height)
            height -= caption_height + _SPACE["grid"]

        if cfg["clock_face"] == "analog":
            self.analog_clock(canvas, (x, y, width, height), now, seconds)
            return

        typography = _TYPE["clock"]
        value = clock_model.time_text(now, cfg["clock_format"], seconds)
        _widget_text(canvas, (x, y, width, height), value, typography["size"], typography["weight"],
                     "text_primary", tabular=typography["tabular"])

    @staticmethod
    def analog_clock(canvas, bounds, now, seconds):
        left, top, width, height = bounds
        radius = min(width, height) / 2
        if radius <= 0:
            return
        x, y = left + width / 2, top + height / 2
        grid = _SPACE["grid"]
        diameter = min(grid / 2, radius)
        secondary, alpha = _ink("text_secondary")
        distance = radius - diameter
        for hour in range(12):
            angle = hour * 2 * pi / 12
            canvas.plate(x + sin(angle) * distance - diameter / 2,
                         y - cos(angle) * distance - diameter / 2,
                         diameter, diameter, secondary, diameter / 2, alpha)

        second = now.second if seconds else 0
        minute = now.minute + second / 60
        hands = [(now.hour / 12 + minute / (12 * 60), radius / 2, grid),
                 (minute / 60, distance - grid, grid / 2)]
        if seconds:
            hands.append((second / 60, distance - diameter, grid / 4))
        primary, alpha = _ink("text_primary")
        brush = native.P()
        try:
            draw_line = None
            if canvas.graphics and not native.gdip_create_brush(native.argb(primary, alpha), C.byref(brush)):
                draw_line = native.bind(native.gdiplus, "GdipDrawLine", native.I, native.P, native.P,
                                        C.c_float, C.c_float, C.c_float, C.c_float)
            for turn, length, thickness in hands:
                angle = turn * 2 * pi
                end_x, end_y = x + sin(angle) * max(0, length), y - cos(angle) * max(0, length)
                if draw_line is None:
                    canvas.line(x, y, end_x, end_y, primary, thickness)
                    continue
                pen = native.P()
                if not native.gdip_pen(brush, canvas.scale * thickness, 2, C.byref(pen)):
                    try:
                        draw_line(canvas.graphics, pen, x * canvas.scale, y * canvas.scale,
                                  end_x * canvas.scale, end_y * canvas.scale)
                    finally:
                        native.gdip_delete_pen(pen)
        finally:
            if brush:
                native.gdip_delete_brush(brush)

    def calendar(self, surface, canvas, now, *, control_inset=0):
        cfg = self.desktop.cfg
        today = now.year, now.month, now.day
        year, month = display_month = self.calendar_month or today[:2]
        frame_time = monotonic()
        x, y, width, height = widget_content_rect(canvas)
        if not width or not height:
            return
        grid, icon = _SPACE["grid"], _SPACE["icon_small"]
        button_width = icon + 2 * grid
        header_height = min(button_width, height / 4)
        title = _TYPE["title"]
        header_width = width - control_inset
        title_width = header_width - 2 * button_width - grid
        heading = f"{calendar.month_name[month]} {year}"
        if control_inset and title_width < len(heading) * title["size"] / 2:
            heading = calendar.month_abbr[month]
        _widget_text(canvas, (x, y, title_width, header_height),
                     heading, title["size"], title["weight"], "text_primary", cache=True)
        if surface is not None:
            for i, (delta, glyph) in enumerate(_MONTH_CHEVRONS.items()):
                button_x = x + header_width - (2 - i) * button_width
                transition = self.chevrons.get(delta)
                scale, lift = transition.sample(frame_time, cfg["animation_speed"]) if transition else _CHEVRON_IDLE
                _widget_text(canvas, (button_x, y + lift, button_width, header_height), glyph,
                             min(icon, header_height) * scale, _TYPE["body"]["weight"],
                             "icon", center=True, icon=True, cache=True)
                canvas.hit(button_x, y, button_width, header_height,
                           lambda delta=delta: self.desktop.defer(self.shift, delta), key=delta)

        caption = _TYPE["caption"]
        caption_height = min(caption["size"] + grid, height / 6)
        caption_y = y + header_height + grid
        column = width / 7
        sunday = cfg["week_sunday"]
        weekdays = "SMTWTFS" if sunday else "MTWTFSS"
        for i, weekday in enumerate(weekdays):
            _widget_text(canvas, (x + i * column, caption_y, column, caption_height), weekday,
                         caption["size"], caption["weight"], "text_secondary", center=True, cache=True)

        days_y = caption_y + caption_height
        bounds = x, days_y, width, max(0, y + height - days_y)
        if surface is not None and self.month_slide:
            outgoing, delta, start = self.month_slide
            progress = month_progress(start, frame_time, cfg["animation_speed"])
            if progress < 1:
                with _calendar_clip(canvas, bounds):
                    self.calendar_days(canvas, bounds, outgoing, today, sunday, -delta * width * progress)
                    self.calendar_days(canvas, bounds, display_month, today, sunday, delta * width * (1 - progress))
                return
        self.calendar_days(canvas, bounds, display_month, today, sunday, interactive=True)

    def calendar_days(self, canvas, bounds, month, today, sunday, offset=0, *, interactive=False):
        x, y, width, height = bounds
        column, row = width / 7, height / 6
        diameter = min(column, row, _SPACE["icon_small"] + _SPACE["grid"])
        accent, accent_alpha = _ink("accent")
        selection_alpha = _ink("control_fill_hover")[1]
        opposite = "dark" if theme.mode() == "light" else "light"
        today_ink = _ink("text_primary", opposite)
        body = _TYPE["body"]
        size = min(body["size"], row * body["size"] / (body["size"] + _SPACE["grid"]))
        cells = list(enumerate(calendar_grid(*month, sunday)))
        # Draw the dates of the displayed month before the surrounding dates.
        for i, date in sorted(cells, key=lambda cell: cell[1][:2] != month):
            yy, xx = divmod(i, 7)
            left, top = x + xx * column + offset, y + yy * row
            if left + column <= x or left >= x + width:
                continue
            current = date[:2] == month
            is_today = current and date == today
            if is_today or (current and interactive and self.selected_day == date[2]):
                alpha = accent_alpha if is_today else selection_alpha
                canvas.plate(left + (column - diameter) / 2, top + (row - diameter) / 2,
                             diameter, diameter, accent, diameter / 2, alpha)
            role = "text_primary" if current else "label"
            ink = today_ink if is_today else None
            _widget_text(canvas, (left, top, column, row), str(date[2]), size,
                         (_TYPE["label"] if role == "label" else body)["weight"], role,
                         tabular=True, center=True, ink=ink, cache=True)
            if current and interactive:
                canvas.hit(left, top, column, row,
                           lambda day=date[2]: self.desktop.defer(self.select, day), key=date)

    def calendar_pointer(self, event, surface, x, y):
        hover = None
        if event not in ("leave", "cancel"):
            hover = next((key for left, top, right, bottom, _, _, key in surface.hits
                          if key in _MONTH_CHEVRONS and left <= x < right and top <= y < bottom), None)
        press = surface.pressed[-1] if surface.pressed and event in ("move", "down") else None
        now = monotonic()
        speed = self.desktop.cfg["animation_speed"]
        changed = False
        for key in _MONTH_CHEVRONS:
            previous = self.chevrons.get(key)
            target = (_MOTION["press_scale"] if key == hover == press else 1,
                      _MOTION["hover_lift"] if key == hover else 0)
            if target != (previous.end if previous else _CHEVRON_IDLE):
                start = previous.sample(now, speed) if previous else _CHEVRON_IDLE
                self.chevrons[key] = Transition(start, target, now)
                changed = True
        if changed and self.month_timer is None:
            self.desktop.defer(self.start_month_animation)

    def start_month_animation(self):
        if self.month_timer is None:
            self.animate_month()

    def shift(self, delta):
        now = datetime.now()
        outgoing = self.calendar_month or (now.year, now.month)
        incoming = clock_model.month_shift(*outgoing, delta)
        if incoming == outgoing:
            return
        self.calendar_month = incoming
        self.selected_day = 0
        self.month_slide = outgoing, delta, monotonic()
        if self.month_timer is None:
            self.animate_month()

    def animate_month(self):
        self.month_timer = None
        surface = self.surfaces["Calendar"]
        if not surface.visible:
            self.month_slide = None
            self.chevrons.clear()
            return
        now = monotonic()
        speed = self.desktop.cfg["animation_speed"]
        if self.month_slide and month_progress(self.month_slide[2], now, speed) >= 1:
            self.month_slide = None
        moving = self.month_slide is not None
        for key, transition in list(self.chevrons.items()):
            current = transition.sample(now, speed)
            moving |= current != transition.end
            if current == transition.end == _CHEVRON_IDLE:
                del self.chevrons[key]
        surface.redraw()
        if moving:
            self.month_timer = self.desktop.root.after(FRAME_MS, self.animate_month)

    def select(self, day):
        self.selected_day = day
        self.surfaces["Calendar"].redraw()

    def music(self, surface, canvas, *, control_inset=0):
        d = self.desktop
        media = d.island_controller.media
        data = media.playback
        has_track = d.cfg["media_enabled"] and data.session
        (x, y, size), title, artist, track, buttons = _music_layout(canvas)
        title = title[0], title[1], title[2] - control_inset, title[3]
        artist = artist[0], artist[1], artist[2] - control_inset, artist[3]
        icon, grid = _SPACE["icon_small"], _SPACE["grid"]
        radius = _TOKENS["radius"]["control"]
        body, label = _TYPE["body"], _TYPE["label"]
        detail = _ink("control_fill")
        if size and not (has_track and _music_artwork(canvas, x, y, size, media.art, radius)):
            canvas.plate(x, y, size, size, detail[0], radius, detail[1])
            _widget_text(canvas, (x, y, size, size), _MUSIC_GLYPHS["art"], min(icon, size),
                         body["weight"], "icon", icon=True, center=True, cache=True)
        if not has_track or not data.artist:
            left, _, width, height = title
            title = left, y + (size - height) / 2, width, height
        _widget_text(canvas, title, (data.title or "Untitled track") if has_track else "No media playing",
                     body["size"], body["weight"], "text_primary", cache=True)
        if not has_track:
            return
        _widget_text(canvas, artist, data.artist, label["size"], label["weight"], "label", cache=True)

        left, top, width, height = track
        self.scrub.track = None
        if width and height:
            def plate(bounds, color, radius):
                canvas.plate(*bounds, color[0], radius, color[1])

            if data.duration > 0:
                paint_track(plate, self.scrub, left, top + height / 2, width, detail, _ink("text_primary"),
                            thickness=min(grid, height))
                if data.seek:
                    canvas.hit(*track, None, key=_MUSIC_TRACK)
            else:
                plate((left, top + (height - grid) / 2, width, grid), detail, grid / 2)
            self.scrub.place(*track)

        now, speed = monotonic(), d.cfg["animation_speed"]
        for action, bounds in zip(_TRANSPORT, buttons):
            x, y, w, h = bounds
            if not (getattr(data, action) and w and h):
                continue
            transition = self.transport.get(action)
            scale, lift = transition.sample(now, speed) if transition else _CONTROL_IDLE
            solid = action == "toggle"
            if solid or lift:
                fill, alpha = _ink("text_primary" if solid else "control_fill_hover")
                canvas.plate(x + (w - h * scale) / 2, y + (h - h * scale) / 2 + lift,
                             h * scale, h * scale, fill, h * scale / 2, alpha)
            glyph = ("pause" if data.playing else "play") if action == "toggle" else action
            _widget_text(canvas, (x, y + lift, w, h), _MUSIC_GLYPHS[glyph], min(icon, w, h) * scale,
                         body["weight"], "icon", icon=True, center=True, cache=True,
                         ink=(theme.glass_tint(), 255) if solid else None)
            canvas.hit(*bounds, lambda action=action: d.defer(media.action, action), key=action)

    def music_pointer(self, event, surface, x, y):
        d = self.desktop
        media = d.island_controller.media
        data = media.playback
        active = d.cfg["media_enabled"] and data.session
        hit = None
        if active and event not in ("leave", "cancel"):
            hit = next((item for item in surface.hits if item[0] <= x < item[2] and item[1] <= y < item[3]), None)
        hover = hit[-1] if hit else None
        press = surface.pressed[-1] if surface.pressed and event in ("move", "down") else None
        now, speed = monotonic(), d.cfg["animation_speed"]
        changed = False
        for action in _TRANSPORT:
            previous = self.transport.get(action)
            target = (_MOTION["press_scale"] if action == hover == press else 1,
                      _MOTION["hover_lift"] if action == hover else 0)
            if target != (previous.end if previous else _CONTROL_IDLE):
                start = previous.sample(now, speed) if previous else _CONTROL_IDLE
                self.transport[action] = Transition(start, target, now)
                changed = True
        if changed and self.transport_timer is None:
            d.defer(self.start_transport_animation)

        if event == "down" and not active:
            return False
        handled, repaint = self.scrub.event(event, x, y)
        if repaint:
            surface.redraw()
        return handled

    def start_transport_animation(self):
        if self.transport_timer is None:
            self.animate_transport()

    def animate_transport(self):
        self.transport_timer = None
        surface = self.surfaces["Music"]
        if not surface.visible:
            self.transport.clear()
            return
        now, speed = monotonic(), self.desktop.cfg["animation_speed"]
        moving = False
        for key, transition in list(self.transport.items()):
            current = transition.sample(now, speed)
            moving |= current != transition.end
            if current == transition.end == _CONTROL_IDLE:
                del self.transport[key]
        surface.redraw()
        if moving:
            self.transport_timer = self.desktop.root.after(FRAME_MS, self.animate_transport)

    def _network_pointer(self, event, surface, x, y, *, schedule=None):
        hovered = event not in ("leave", "cancel") and any(
            key == _NETWORK_SETTINGS and left <= x < right and top <= y < bottom
            for left, top, right, bottom, _, _, key in surface.hits
        )
        pressed = hovered and event in ("down", "move") and (
            surface.pressed and surface.pressed[-1] == _NETWORK_SETTINGS
        )
        target = (_MOTION["press_scale"] if pressed else 1, _MOTION["hover_lift"] if hovered else 0)
        previous = self._network_motion
        if target != (previous.end if previous else _CONTROL_IDLE):
            now, speed = monotonic(), self.desktop.cfg["animation_speed"]
            start = previous.sample(now, speed) if previous else _CONTROL_IDLE
            self._network_motion = Transition(start, target, now)
            if self._network_timer is None:
                if schedule is None:
                    self._start_network_animation()
                else:
                    schedule(self._start_network_animation)
        return event == "down" and hovered

    def _start_network_animation(self):
        if self._network_timer is None:
            self._animate_network_action()

    def _animate_network_action(self):
        self._network_timer = None
        transition = self._network_motion
        surface = self.surfaces["Network"]
        if not surface.visible or transition is None:
            return
        speed = self.desktop.cfg["animation_speed"]
        surface.redraw()
        if transition.sample(monotonic(), speed) != transition.end:
            self._network_timer = self.desktop.root.after(FRAME_MS, self._animate_network_action)

    def system(self, name, surface, canvas, *, control_inset=0):
        d = self.desktop
        if name == "Battery":
            if self._battery_state is None or not surface.visible:
                self._battery_state = _battery_reading()
            percent, charging, detail = self._battery_state
            x, y, width, height = widget_content_rect(canvas)
            if percent is not None:
                square = widget_cards.battery(_widget_text, canvas, (x, y, width, height), percent, charging, detail,
                                              _battery_glyph(percent, charging), _LOW_BATTERY_PERCENT)
                canvas.hit(*square, lambda: d.defer(shell.open_setting, "batterysaver"), key=_BATTERY_SETTINGS)
                return
            icon = _SPACE["icon_small"]
            widget_header(canvas, name, _battery_glyph(percent, charging), control_inset=control_inset + icon)

            settings_bounds = (x + width - icon - control_inset, y, icon, icon)
            settings_ink = "text_primary" if surface.hover == _BATTERY_SETTINGS else "icon"
            _widget_text(canvas, settings_bounds, "\ue713", icon, _TYPE["body"]["weight"],
                         settings_ink, icon=True, center=True, cache=True)
            canvas.hit(*settings_bounds, lambda: d.defer(shell.open_setting, "batterysaver"), key=_BATTERY_SETTINGS)

            body = _TYPE["body"]
            _widget_text(canvas, (x, y + icon, width, height - icon), detail,
                         body["size"], body["weight"], "text_primary")
            return

        if name == "Performance":
            widget_header(canvas, name, "\ue9d9", control_inset=control_inset)
            x, y, width, height = widget_content_rect(canvas)
            icon, gap = _SPACE["icon_small"], _SPACE["grid"]
            label, body = _TYPE["label"], _TYPE["body"]
            label_x, label_width = x + icon + gap, 2 * icon
            value_x, value_width = label_x + label_width, _SPACE["dock_icon"]
            chart_x = value_x + value_width + gap
            sample = d.island_controller.samples
            self._performance_sample = sample
            row_top = y + icon + gap
            row_height = (y + height - row_top) / len(_PERFORMANCE_ROWS)
            for i, (metric, glyph, channel) in enumerate(_PERFORMANCE_ROWS):
                top = row_top + i * row_height
                _widget_text(canvas, (x, top, icon, row_height), glyph, icon,
                             body["weight"], "icon", icon=True, center=True, cache=True)
                _widget_text(canvas, (label_x, top, label_width, row_height), metric,
                             label["size"], label["weight"], "label", cache=True)
                _widget_text(canvas, (value_x, top, value_width, row_height), _percent_text(sample[channel]),
                             body["size"], body["weight"], "text_primary", tabular=True, center=True, cache=True)
                inset = gap / 2
                chart = (chart_x, top + inset, x + width - chart_x - inset, row_height - 2 * inset)
                _sparkline(canvas, chart, [reading[channel] for reading in self.history],
                           _ink(f"chart.{metric.lower()}")[0])
        elif name == "Network":
            display = self._network_display
            x, y, width, height = widget_content_rect(canvas)
            icon, grid = _SPACE["icon_small"], _SPACE["grid"]
            body, caption = _TYPE["body"], _TYPE["caption"]
            status_height, action_height = icon - grid, icon + grid
            if width <= 0 or height < 2 * icon + status_height + action_height:
                return
            gap = (height - 2 * icon - status_height - action_height) / 3
            widget_header(canvas, display.name, display.glyph, title=True, control_inset=control_inset)
            rate_top = y + icon + gap
            column = (width - grid) / 2
            for i, (direction, rate) in enumerate(zip(("down", "up"), display.rates)):
                left = x + i * (column + grid)
                _widget_text(canvas, (left, rate_top, icon, icon), _NETWORK_GLYPHS[direction], icon - grid,
                             body["weight"], "icon", icon=True, center=True, cache=True)
                _widget_text(canvas, (left + icon + grid, rate_top, column - icon - grid, icon), rate,
                             body["size"], body["weight"], "text_primary", tabular=True, cache=True)
            status_y = rate_top + icon + gap
            _widget_text(canvas, (x, status_y, width, status_height), display.status.upper(),
                         caption["size"], caption["weight"], "text_secondary")

            action_y = y + height - action_height
            transition = self._network_motion
            speed = d.cfg["animation_speed"]
            scale, lift = transition.sample(monotonic(), speed) if transition else _CONTROL_IDLE
            action = (x + width * (1 - scale) / 2, action_y + action_height * (1 - scale) / 2 + lift,
                      width * scale, action_height * scale)
            color, opacity = _ink("control_fill_hover" if getattr(surface, "hover", None) == _NETWORK_SETTINGS
                                  else "control_fill")
            with _pixel_centered_plates(canvas):
                canvas.plate(*action, color, _TOKENS["radius"]["control"] * scale, opacity)
            _widget_text(canvas, action, "Network settings", body["size"] * scale, body["weight"],
                         "text_primary", center=True, cache=True)
            canvas.hit(x, action_y, width, action_height, lambda: d.defer(shell.open_setting, "network-status"),
                       key=_NETWORK_SETTINGS)
