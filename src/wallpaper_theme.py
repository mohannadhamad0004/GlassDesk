"""Derive overlay colors from the current Windows wallpaper."""

from collections import Counter
from colorsys import rgb_to_hsv, hsv_to_rgb
from contextlib import ExitStack
from dataclasses import dataclass
from functools import lru_cache
import logging
from math import prod
import os
from pathlib import Path
from threading import Lock, Thread
import winreg

from desktop_common import TINTS
import theme
import v08_native as native
from v08_settings import surface_style


DESKTOP_KEY = r"Control Panel\Desktop"
SETTINGS = {"tint": "tint", "accent": "theme", "mode": "appearance"}
MIN_RATIO = theme._CONTRAST["min_ratio"]
MATCH_TEXT_RATIO = 5.2
C, W = native.C, native.W
KERNEL = C.windll.kernel32
INVALID_HANDLE = C.c_void_p(-1).value
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class WallpaperColors:
    tint: str
    accent: str
    mode: str
    background: tuple[int, int, int]


def _hex(rgb):
    return "#" + bytes(rgb).hex()


def _blend(color, background, amount):
    return tuple(round(a * amount + b * (1 - amount)) for a, b in zip(color, background))


def contrast_ratio(first, second):
    dark, light = sorted((theme._luminance(first), theme._luminance(second)))
    return (light + .05) / (dark + .05)


def _match_text_tint(dominant, backdrops, mode, opacity):
    """Calibrate the derived tint against the interior of the glass."""
    light = mode == "light"
    edge = min if light else max
    channel = edge(edge(pixel) for pixel in backdrops)
    endpoint = (255 if light else 0,) * 3
    # At the wallpaper preset's 62% glass opacity, this contributes
    # about one third wallpaper pigment to the composited surface.
    candidate = _blend(endpoint, dominant, .46)
    transmission = prod(1 - layer["color"][3] for layer in theme._GLASS["shadow"])
    *hover, hover_alpha = theme.color("control_fill_hover", mode)
    *sheen, sheen_alpha = theme.sheen(mode)["top"]
    roles = []
    for role in ("text_primary", "icon", "label", "text_secondary"):
        *ink, alpha = theme.color(role, mode)
        roles.append((ink, round(alpha * 255) / 255))

    def legible(tint, alpha, level):
        plate = (round(level * transmission),) * 3
        glass = theme._over(tint, plate, alpha / 255)
        # Match the FIX-1b rounding allowance, sheen and stronger control fill.
        if light:
            glass = tuple(max(0, value - 2) for value in glass)
        else:
            glass = tuple(min(255, value + 2) for value in glass)
            glass = theme._over(sheen, glass, sheen_alpha)
        control = theme._over(hover, glass, hover_alpha)
        return all(contrast_ratio(theme._over(ink, bg, amount), bg) >= MATCH_TEXT_RATIO
                   for (ink, amount), bg in zip(roles, (control, control, glass, glass)))

    def passes(tint):
        if legible(tint, round(opacity * 255), channel):
            return True
        if light:
            # The native brush may increase opacity just enough to reach 4.5.
            # Use the configured opacity to guarantee the extra margin.
            return False
        # A bright region can get a stronger native tint than a dim one.
        # Check the full range since the least legible region can be in between.
        return all(legible(*theme._glass_brush(_hex(tint), opacity, theme._LINEAR[level], mode, False), level)
                   for level in range(channel + 1))

    if passes(candidate):
        return candidate, True
    if not passes(endpoint):
        return candidate, False
    amount = theme._first_passing_byte(1, 255, lambda value: passes(theme._over(endpoint, candidate, value / 255)))
    return theme._over(endpoint, candidate, amount / 255), True


@lru_cache(maxsize=8)
def derive(pixels, mode=None, tint=None, opacity=.55):
    """Use a population histogram for the tint and a saturated cluster for accent."""
    bins = {}
    counts = Counter()
    total_luma = 0
    for pixel in pixels:
        key = tuple(channel // 32 for channel in pixel)
        counts[key] += 1
        channels = bins.setdefault(key, [0, 0, 0])
        for index, channel in enumerate(pixel):
            channels[index] += channel
        total_luma += theme._luminance(pixel)
    centers = {key: tuple(round(channel / counts[key]) for channel in channels)
               for key, channels in bins.items()}
    # Sand, clouds and deep shadows often outnumber any individual colour.
    # Rank only chromatic clusters, retaining a neutral fallback for grayscale photos.
    chromatic = [key for key, rgb in centers.items()
                 if max(rgb) >= 40 and min(rgb) <= 222 and max(rgb) - min(rgb) >= max(26, .30 * max(rgb))]
    dominant = centers[max(chromatic or counts, key=counts.get)]
    if chromatic:
        hue, saturation, value = rgb_to_hsv(*(channel / 255 for channel in dominant))
        dominant = tuple(round(channel * 255) for channel in
                         hsv_to_rgb(hue, max(.68, saturation), value))
    automatic_mode = mode is None
    mode = mode or ("light" if total_luma / len(pixels) >= .35 else "dark")
    backdrops = set(pixels)
    if not tint or automatic_mode:
        derived_tint, meets_margin = _match_text_tint(dominant, backdrops, mode, opacity)
        if automatic_mode and mode == "light" and not meets_margin:
            mode = "dark"
            derived_tint, _ = _match_text_tint(dominant, backdrops, mode, opacity)
    light = mode == "light"
    extreme = (255, 255, 255) if light else (0, 0, 0)
    tint_rgb = tuple(bytes.fromhex(tint[1:])) if tint else derived_tint

    # Score representative clusters by chroma, filtering isolated pixels.
    supported = (key for key, count in counts.items() if count >= len(pixels) * .01)
    accent_key = max(supported, key=lambda key: (max(centers[key]) - min(centers[key]), counts[key]),
                     default=counts.most_common(1)[0][0])
    accent = centers[accent_key]
    # Use the closest backdrop to the foreground, so bright/dark patches are
    # included in the contrast calculation even on a mixed wallpaper.
    worst = min if light else max
    endpoint = (0, 0, 0) if light else (255, 255, 255)

    def composite_extreme(rgb, select):
        return select((_blend(rgb, pixel, opacity) for pixel in backdrops), key=theme._luminance)

    background = composite_extreme(tint_rgb, worst)
    if not tint and max(accent) - min(accent) > 100:
        # Keep a distinguishable accent on bright highlights without whitening it away.
        pastel = _blend(endpoint, accent, .81)
        if contrast_ratio(pastel, background) < MIN_RATIO:
            for amount in (.10, .20, .30, .40, .50, .60):
                stronger = _blend(extreme, tint_rgb, amount)
                candidate = composite_extreme(stronger, worst)
                if contrast_ratio(pastel, candidate) >= MIN_RATIO:
                    tint_rgb, background = stronger, candidate
                    break
    if not tint and contrast_ratio(endpoint, background) < MIN_RATIO:
        # Strengthen the automatic tint on mixed images before giving up on
        # an accent with the foreground polarity of the selected mode.
        for amount in (.25, .5, .75, 1.0):
            stronger = _blend(extreme, tint_rgb, amount)
            candidate = composite_extreme(stronger, worst)
            if contrast_ratio(endpoint, candidate) >= MIN_RATIO:
                tint_rgb, background = stronger, candidate
                break
    if contrast_ratio(endpoint, background) < MIN_RATIO:
        other_background = composite_extreme(tint_rgb, max if light else min)
        if contrast_ratio(extreme, other_background) >= MIN_RATIO:
            endpoint, background = extreme, other_background
    # An accent on the wrong side of the closest backdrop might be
    # unreadable elsewhere in the same image.
    appropriate_side = theme._luminance(accent) < theme._luminance(background)
    dark_accent = endpoint == (0, 0, 0)
    if appropriate_side != dark_accent or contrast_ratio(accent, background) < MIN_RATIO:
        for step in range(1, 101):
            adjusted = _blend(endpoint, accent, step / 100)
            on_dark_side = theme._luminance(adjusted) < theme._luminance(background)
            if on_dark_side == dark_accent and contrast_ratio(adjusted, background) >= MIN_RATIO:
                accent = adjusted
                break
        else:
            accent = endpoint
    return WallpaperColors(_hex(tint_rgb), _hex(accent), mode, background)


def manual_overrides(previous, values):
    """Compare saved inputs, since wallpaper-derived colors live in the overlay."""
    overrides = values.get("match_wallpaper_overrides", {})
    if not (previous.get("match_wallpaper") and values.get("match_wallpaper")):
        return overrides
    # Re-selecting the wallpaper preset resets the controls and all override flags.
    if any(previous["match_wallpaper_overrides"].values()) and not any(overrides.values()):
        return overrides
    return {kind: overrides[kind] or previous.get(key) != values.get(key)
            for kind, key in SETTINGS.items()}


def _themes_dir():
    appdata = os.environ.get("APPDATA")
    return Path(appdata, "Microsoft", "Windows", "Themes") if appdata else None


def _sources(screen=None):
    monitor_source = None
    current = native.monitor_wallpaper(screen)
    if current:
        path = Path(current)
        try:
            stat = path.stat()
            monitor_source = (path, stat.st_mtime_ns, stat.st_size)
        except OSError:
            pass
    system_parameters = native.bind(native.user, "SystemParametersInfoW", W.BOOL, W.UINT, W.UINT, native.P, W.UINT)
    buffer = C.create_unicode_buffer(260)
    original = buffer.value if system_parameters(0x73, len(buffer), buffer, 0) else ""
    if not original:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, DESKTOP_KEY) as key:
                original = winreg.QueryValueEx(key, "WallPaper")[0]
        except OSError:
            pass
    directory = _themes_dir()
    transcoded = directory / "TranscodedWallpaper" if directory else None
    paths = (transcoded, Path(original) if original else None)
    if monitor_source:
        paths = (monitor_source[0], *paths)
    result = {}
    for path in paths:
        if path is None:
            continue
        try:
            stat = path.stat()
            result[path] = path, stat.st_mtime_ns, stat.st_size
        except OSError:
            continue
    return tuple(result.values())


@lru_cache(maxsize=4)
def _sample(path, modified, size):
    """Decode a real image or the extensionless Windows cache through GDI+."""
    if not native.gdiplus_ready():
        raise OSError("GDI+ is unavailable")
    image = native.P()
    bind = native.bind
    gdiplus = native.gdiplus
    if bind(gdiplus, "GdipLoadImageFromFile", native.I, W.LPCWSTR, C.POINTER(native.P))(
            str(path), C.byref(image)):
        raise OSError("GDI+ could not open the wallpaper")
    try:
        dimensions = []
        for axis in ("Width", "Height"):
            dimension = native.U()
            get = bind(gdiplus, f"GdipGetImage{axis}", native.I, native.P, C.POINTER(native.U))
            if get(image, C.byref(dimension)) or not dimension.value:
                raise OSError("GDI+ could not read the wallpaper size")
            dimensions.append(dimension.value)
        scale = min(1, 96 / max(dimensions))
        width, height = (max(1, round(value * scale)) for value in dimensions)
        canvas = native.ContentCanvas(None, 1, width, height)
        try:
            bind(gdiplus, "GdipSetInterpolationMode", native.I, native.P, native.I)(canvas.graphics, 7)
            if native.gdip_draw_image(canvas.graphics, image, 0, 0, width, height):
                raise OSError("GDI+ could not draw the wallpaper")
            bind(gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
            return tuple(zip(canvas.pixels[2::4], canvas.pixels[1::4], canvas.pixels[::4]))
        finally:
            canvas.close()
    finally:
        native.gdip_delete_image(image)


class WallpaperWatch:
    """Block on Windows registry and file notifications off the Tk thread."""

    def __init__(self, notify):
        self.notify = notify
        self.lock = Lock()
        self.stop = native.bind(KERNEL, "CreateEventW", W.HANDLE, native.P, W.BOOL, W.BOOL, W.LPCWSTR)(
            None, True, False, None)
        if self.stop:
            Thread(target=self._watch, name="GlassDesk wallpaper watch", daemon=True).start()

    def close(self):
        with self.lock:
            if self.stop:
                native.bind(KERNEL, "SetEvent", W.BOOL, W.HANDLE)(self.stop)

    def _watch(self):
        close_handle = native.bind(KERNEL, "CloseHandle", W.BOOL, W.HANDLE)
        try:
            with ExitStack() as resources:
                handles = [self.stop]
                rearm = []
                directory = _themes_dir()
                if directory:
                    find = native.bind(KERNEL, "FindFirstChangeNotificationW", W.HANDLE,
                                       W.LPCWSTR, W.BOOL, W.DWORD)
                    files = find(str(directory), False, 0x19)  # name, size, last write
                    if files and files != INVALID_HANDLE:
                        close_find = native.bind(KERNEL, "FindCloseChangeNotification", W.BOOL, W.HANDLE)
                        resources.callback(close_find, files)
                        next_change = native.bind(KERNEL, "FindNextChangeNotification", W.BOOL, W.HANDLE)
                        handles.append(files)
                        rearm.append(lambda: next_change(files))
                try:
                    key = resources.enter_context(winreg.OpenKey(winreg.HKEY_CURRENT_USER, DESKTOP_KEY))
                except OSError:
                    key = None
                if key is not None:
                    create = native.bind(KERNEL, "CreateEventW", W.HANDLE, native.P, W.BOOL, W.BOOL, W.LPCWSTR)
                    registry = create(None, False, False, None)
                    if registry:
                        resources.callback(close_handle, registry)
                        reg_notify = native.bind(C.windll.advapi32, "RegNotifyChangeKeyValue", W.LONG,
                                                 W.HKEY, W.BOOL, W.DWORD, W.HANDLE, W.BOOL)

                        def register():
                            return reg_notify(int(key), False, 4, registry, True) == 0

                        if register():
                            handles.append(registry)
                            rearm.append(register)

                wait = native.bind(KERNEL, "WaitForMultipleObjects", W.DWORD, W.DWORD,
                                   C.POINTER(W.HANDLE), W.BOOL, W.DWORD)
                while handles:
                    index = wait(len(handles), (W.HANDLE * len(handles))(*handles), False, 750)
                    if index == 258:  # WAIT_TIMEOUT: slideshows may skip notifications.
                        self.notify()
                        continue
                    if not 0 < index < len(handles):
                        break
                    if not rearm[index - 1]():
                        handles.pop(index)
                        rearm.pop(index - 1)
                    self.notify()
        finally:
            with self.lock:
                close_handle(self.stop)
                self.stop = None


class WallpaperMatch:
    """Own the slideshow listener and apply derived values on the UI thread."""

    def __init__(self, desktop):
        self.desktop = desktop
        self.pending = False
        self.closed = False
        self.sources = ()
        self.preferred_source = None
        self.retry_source = False
        self.watch = WallpaperWatch(lambda: desktop.defer(self._changed))
        self._destroyed_id = desktop.root.bind("<Destroy>", self._destroyed, add="+")

    def _destroyed(self, event):
        if event.widget is self.desktop.root:
            self.close()

    def _changed(self):
        if not self.closed and self.desktop.running and not self.pending:
            self.pending = True
            self.desktop.root.after(125, self._refresh)

    def _refresh(self):
        self.pending = False
        if not self.closed and self.desktop.running and (self.retry_source or _sources(getattr(self.desktop, "dock_screen", None)) != self.sources):
            self.desktop.wallpaper_changed()

    def close(self):
        if not self.closed:
            self.closed = True
            self.watch.close()
            self.desktop.root.unbind("<Destroy>", self._destroyed_id)
            theme.set_override(None)
            _set_color("tint", None)
            _set_color("accent", None)

    def apply(self, values):
        overrides = values["match_wallpaper_overrides"]
        appearance = values["appearance"]
        mode = appearance.lower() if appearance != "System" else None
        if mode is None and overrides["mode"]:
            theme.set_override(None)
            mode = theme.mode()
        tint = values["tint"] if overrides["tint"] else None
        if overrides["tint"] and not tint:
            if mode is not None:
                tint = TINTS[values["theme"]][mode == "light"]
        opacity = min(surface_style(role, values)[1] for role in ("dock", "island", "widget")) / 100

        sources = _sources(getattr(self.desktop, "dock_screen", None))
        # The transcoded file comes first at launch. A changed SPI source wins
        # when Windows has reported a new path and has yet to replace the cache.
        prioritized = list(sources)
        if len(sources) > 1:
            # For global-cache fallback, SPI may update before the transcoded image.
            if sources[0][0].name == "TranscodedWallpaper":
                prioritized.sort(key=lambda item: (item in self.sources, item != self.preferred_source))
        self.sources = sources
        self.preferred_source = prioritized[0] if prioritized else None
        self.retry_source = False
        for signature in prioritized:
            try:
                pixels = _sample(*signature)
            except OSError:
                self.retry_source = True
                LOG.debug("Could not read wallpaper %s", signature[0], exc_info=True)
                continue
            colors = derive(pixels, mode, tint, opacity)
            if overrides["tint"] and not tint:
                colors = derive(pixels, colors.mode, TINTS[values["theme"]][colors.mode == "light"], opacity)
            break
        else:
            colors = None
        theme.set_override(colors.mode if colors and not overrides["mode"] else None)
        _set_color("tint", colors.tint if colors and not overrides["tint"] else None)
        _set_color("accent", colors.accent if colors and not overrides["accent"] else None)
        return colors


def _set_color(kind, color):
    setter = getattr(theme, f"set_{kind}_override", None)
    if setter is not None:
        setter(color)
