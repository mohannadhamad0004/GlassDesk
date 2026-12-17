"""Colour mode and semantic tokens for GlassDesk overlay surfaces."""

from copy import deepcopy
from functools import lru_cache
from math import prod
import winreg

from v08_settings import TOKENS


_GLASS = TOKENS["glass"]
_MODES = TOKENS["modes"]
_CONTRAST = _MODES["contrast"]
_ROLE_DEFAULT = {"search": "widget", "menu": "widget", "recovery": "dock"}
_DOCK_CONTRAST_FLOOR = 5.2
_DOCK_TINT_LIMIT = .65
DOCK_HOVER_ALPHA = .08
_SHADOW_TRANSMISSION = prod(1 - layer["color"][3] for layer in _GLASS["shadow"])
_DOCK_BRIGHT_TRANSMISSION = 1 - min(layer["color"][3] for layer in _GLASS["shadow"])
_appearance = "System"
_override = None
_accent_override = None
_tint_override = None
_system_mode = None
_actions = None
_callbacks = []


def _read_system_mode():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
    except OSError:
        return "dark"


def mode() -> str:
    if _appearance != "System":
        return _appearance.lower()
    return _override or _system_mode or _read_system_mode()


def _notify():
    if _actions is not None:
        for callback in tuple(_callbacks):
            _actions.put((callback, ()))


def _use_ui_queue(actions):
    global _actions, _system_mode
    _actions = actions
    _system_mode = _read_system_mode()


def _set_appearance(appearance):
    global _appearance
    previous = mode()
    _appearance = appearance
    if mode() != previous:
        _notify()


def _refresh_system_mode():
    global _system_mode
    previous = mode()
    _system_mode = _read_system_mode()
    if mode() != previous:
        _notify()


def set_override(mode: str | None) -> None:
    global _override
    if mode not in (None, "dark", "light"):
        raise ValueError(f"Unsupported theme override: {mode!r}")
    if _override != mode:
        _override = mode
        _notify()


def set_accent_override(hex_color: str | None) -> None:
    """Set the wallpaper accent. The matcher clears it for a manual accent."""
    global _accent_override
    rgb = _wallpaper_rgb(hex_color) if hex_color is not None else None
    if _accent_override != rgb:
        _accent_override = rgb
        _notify()


def set_tint_override(hex_color: str | None) -> None:
    """Set the wallpaper tint. The matcher clears it for a manual tint."""
    global _tint_override
    tint = "#" + _wallpaper_rgb(hex_color).hex() if hex_color is not None else None
    if _tint_override != tint:
        _tint_override = tint
        _notify()


def _wallpaper_rgb(hex_color):
    if len(hex_color) != 7 or not hex_color.startswith("#"):
        raise ValueError(f"Expected a wallpaper color in #RRGGBB form: {hex_color!r}")
    rgb = bytes.fromhex(hex_color[1:])
    if len(rgb) != 3:
        raise ValueError(f"Expected a wallpaper color in #RRGGBB form: {hex_color!r}")
    return rgb


def on_change(callback) -> None:
    """Register a callback to run through the desktop's Tk action queue."""
    if callback not in _callbacks:
        _callbacks.append(callback)


def _remove_callback(callback):
    _callbacks.remove(callback)


def _selected_mode(selected):
    return selected if selected is not None else mode()


def _tokens(selected):
    return _MODES[_selected_mode(selected)]


def color(name: str, mode: str | None = None) -> tuple[int, int, int, float]:
    if name == "accent" and _accent_override is not None:
        selected = _selected_mode(mode)
        return (*_wallpaper_accent(_accent_override, glass_tint(selected), selected), 1.0)
    token = _tokens(mode)
    for part in name.split("."):
        token = token[part]
    if isinstance(token, str):
        r, g, b = bytes.fromhex(token[1:])
        return r, g, b, 1.0
    r, g, b, alpha = token
    return r, g, b, alpha


def glass_tint(mode: str | None = None) -> str:
    return _tint_override or _tokens(mode)["glass_tint"]


def border(mode=None) -> dict:
    return deepcopy(_tokens(mode)["border"])


def sheen(mode=None) -> dict:
    return deepcopy(_tokens(mode)["sheen"])


def _linear_channel(value):
    value /= 255
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


_LINEAR = tuple(_linear_channel(value) for value in range(256))


def _luminance(rgb):
    r, g, b = rgb
    return .2126 * _LINEAR[r] + .7152 * _LINEAR[g] + .0722 * _LINEAR[b]


def _over(rgb, under, opacity):
    return tuple(round(b + (c - b) * opacity) for c, b in zip(rgb, under))


def _encoded_gray(luma):
    level = 12.92 * luma if luma <= .0031308 else 1.055 * luma ** (1 / 2.4) - .055
    return round(255 * level)


def _ink_ratio(ink, background):
    foreground = _over(ink[:3], background, round(255 * ink[3]) / 255)
    low, high = sorted((_luminance(foreground), _luminance(background)))
    return (high + .05) / (low + .05)


def _dock_ink_ratios(rgb, alpha, luma, appearance, palette):
    level = _encoded_gray(luma)
    # Live host readback can be brighter than the thumbnail with both casters.
    # Budget for only the weaker caster where white ink needs a darker backdrop.
    transmission = _SHADOW_TRANSMISSION if palette == "light" else _DOCK_BRIGHT_TRANSMISSION
    under = _over(rgb, (round(level * transmission),) * 3, alpha / 255)
    if palette == "light":
        under = tuple(max(0, channel - 2) for channel in under)
    else:
        # Bound the sheen and reserve room for a brighter host backdrop.
        under = tuple(min(255, channel + 2) for channel in under)
        sheen_top = _tokens(appearance)["sheen"]["top"]
        under = _over(sheen_top[:3], under, sheen_top[3])
        under = _over((255,) * 3, under, DOCK_HOVER_ALPHA)
    return tuple(_ink_ratio(color(name, palette), under) for name in ("text_primary", "icon"))


@lru_cache(maxsize=512)
def _dock_glass(tint, start, appearance, backdrops=(0, 1)):
    def passes(rgb, alpha, palette):
        for luma in backdrops:
            if min(_dock_ink_ratios(rgb, alpha, luma, appearance, palette)) < _DOCK_CONTRAST_FLOOR:
                return False
        return True

    ceiling = round(_DOCK_TINT_LIMIT * 255)
    # Holding the tint steady across wallpaper changes preserves transmission.
    palettes = ("dark", "light")
    for alpha in range(start, ceiling + 1):
        if any(passes(tint, alpha, palette) for palette in palettes):
            return tint, alpha
    # A manual midtone can leave both palettes below the floor at the cap.
    # Preserve the hue by moving the tint as little as possible toward an endpoint.
    choices = []
    for palette, endpoint in zip(palettes, ((0,) * 3, (255,) * 3)):
        if passes(endpoint, ceiling, palette):
            amount = _first_passing_byte(0, 255,
                                         lambda a: passes(_over(endpoint, tint, a / 255), ceiling, palette))
            choices.append((amount, _over(endpoint, tint, amount / 255)))
    return min(choices)[1], ceiling


@lru_cache(maxsize=512)
def _modeled_ink_mode(role, backdrop_luma, selected, rgb, alpha):
    if role == "dock":
        def ratio(palette):
            return _dock_ink_ratios(rgb, alpha, backdrop_luma, selected, palette)[0]
    else:
        background = _over(rgb, (_encoded_gray(backdrop_luma),) * 3, alpha / 255)

        def ratio(palette):
            return _ink_ratio(color("text_primary", palette), background)
    opposite = "light" if selected == "dark" else "dark"
    return max((selected, opposite), key=ratio)


def ink_mode(role: str, backdrop_luma: float | None = None, mode: str | None = None,
             *, brush: tuple[tuple[int, int, int], int] | None = None) -> str:
    """Choose the token palette with stronger primary ink over the role's glass."""
    selected = _selected_mode(mode)
    if backdrop_luma is None:
        return selected
    rgb, alpha = brush if brush is not None else glass_brush(role, backdrop_luma, selected)
    return _modeled_ink_mode(role, backdrop_luma, selected, rgb, alpha)


def _first_passing_byte(low, high, passes):
    while low < high:
        mid = (low + high) // 2
        if passes(mid):
            high = mid
        else:
            low = mid + 1
    return low


@lru_cache(maxsize=32)
def _wallpaper_accent(rgb, tint, selected):
    background = _luminance(bytes.fromhex(tint[1:])) + .05
    minimum = _CONTRAST["min_ratio"]
    dark_ink = selected == "light"
    # A tint can have either polarity. Use the other endpoint if the
    # preferred ink cannot reach the minimum contrast against this tint.
    if dark_ink and background / .05 < minimum:
        dark_ink = False
    elif not dark_ink and 1.05 / background < minimum:
        dark_ink = True
    endpoint = (0, 0, 0) if dark_ink else (255, 255, 255)

    def passes(amount):
        foreground = _luminance(_over(endpoint, rgb, amount / 255)) + .05
        return background / foreground >= minimum if dark_ink else foreground / background >= minimum

    amount = _first_passing_byte(0, 255, passes)
    return _over(endpoint, rgb, amount / 255)


@lru_cache(maxsize=512)
def _glass_brush(tint, base, backdrop_luma, selected, charts):
    """Return the compositor's straight RGB and byte alpha for this material."""
    rgb = tuple(bytes.fromhex(tint[1:]))
    start = round(base * 255)
    if backdrop_luma is None:
        return rgb, start
    light = selected == "light"
    # DWM composites this BGRA8 tree in encoded channels. At the center of
    # the card the two black casters transmit (1-.35)*(1-.20) of the plate.
    # Use the darkest caster interior for Light and the unshadowed edge for Dark.
    level = (12.92 * backdrop_luma if backdrop_luma <= .0031308
             else 1.055 * backdrop_luma ** (1 / 2.4) - .055)
    transmission = _SHADOW_TRANSMISSION if light else 1
    plate = (round(255 * level * transmission),) * 3
    sheen_top = _tokens(selected)["sheen"]["top"]
    hover = color("control_fill_hover", selected)
    primary, secondary, label, icon = (color(name, selected) for name in
                                       ("text_primary", "text_secondary", "label", "icon"))
    lines = [color(f"chart.{name}", selected)[:3] for name in ("cpu", "gpu", "ram")] if charts else []

    def passes(ink, under, opacity, minimum):
        fg = _luminance(_over(ink, under, round(255 * opacity) / 255)) + .05
        bg = _luminance(under) + .05
        return bg / fg >= minimum if light else fg / bg >= minimum

    def legible(tint_rgb, alpha):
        glass = _over(tint_rgb, plate, alpha / 255)
        # The two shadow passes and the tint plane each round to BGRA8.
        # Allow two channel levels between the predicted and measured glass.
        glass = tuple(max(0, c - 2) if light else min(255, c + 2) for c in glass)
        if not light:
            glass = _over(sheen_top[:3], glass, sheen_top[3])
        under = _over(hover[:3], glass, hover[3])
        # The low-emphasis lines sit on glass. Active buttons use primary
        # ink or glyphs over the stronger of the two control fills.
        if not all(passes(ink[:3], bg, ink[3], _CONTRAST["min_ratio"])
                   for ink, bg in ((primary, under), (icon, under), (label, glass), (secondary, glass))):
            return False
        # The chart painter uses primary alpha for the pen, and a gradient
        # of the same hue up to hover alpha under the stroke.
        return all(passes(line, _over(line, glass, hover[3]), primary[3], 3) for line in lines)

    if legible(rgb, start):
        return rgb, start
    ceiling = max(start, int(255 * _CONTRAST["tint_opacity_ceiling"]))
    if legible(rgb, ceiling):
        return rgb, _first_passing_byte(start + 1, ceiling, lambda alpha: legible(rgb, alpha))
    # Even a user-selected tint of the wrong polarity must leave readable
    # ink. Preserve its hue as far as the opacity ceiling permits.
    endpoint = (255 if light else 0,) * 3
    amount = _first_passing_byte(0, 255, lambda a: legible(_over(endpoint, rgb, a / 255), ceiling))
    return _over(endpoint, rgb, amount / 255), ceiling


def glass_brush(role: str, backdrop_luma: float | None = None, mode: str | None = None,
                *, tint: str | None = None, base: float | None = None,
                charts: bool | None = None) -> tuple[tuple[int, int, int], int]:
    """Return the tint RGB and byte alpha sent to the compositor."""
    selected = _selected_mode(mode)
    if base is None:
        base = _GLASS["tint_opacity"][_ROLE_DEFAULT.get(role, role)]
    if tint is None:
        tint = glass_tint(selected)
    if role == "dock":
        rgb = tuple(bytes.fromhex(tint[1:]))
        alpha = round(min(base, _DOCK_TINT_LIMIT) * 255)
        if backdrop_luma is None:
            return rgb, alpha
        # Preserve the wallpaper pigment against the actual plate under the dock.
        # Manual colours retain their existing full-range contrast calibration.
        samples = (backdrop_luma,) if tint == _tint_override and max(rgb) - min(rgb) >= 20 else (0, 1)
        return _dock_glass(rgb, alpha, selected, samples)
    return _glass_brush(tint, base, backdrop_luma, selected, role == "widget" if charts is None else charts)


@lru_cache(maxsize=64)
def dock_control_fill(mode: str, tint: tuple[int, int, int], alpha: int) -> tuple[int, int, int, float]:
    """Use the opposite palette's control fill under Dock ink and preserve its polarity."""
    light = mode == "light"
    fill = color("control_fill", "dark" if light else "light")
    glass = _over(tint, (0 if light else 255,) * 3, alpha / 255)
    if not light:
        sheen_top = _tokens(mode)["sheen"]["top"]
        rim_top = _tokens(mode)["border"]["top"]
        glass = _over(sheen_top[:3], glass, sheen_top[3])
        # The Dock draws the rim colour as a tile fill on hover.
        glass = _over(rim_top[:3], glass, rim_top[3])
    # Cover BGRA8 rounding in the tint, hover and content passes.
    glass = tuple(max(0, c - 2) if light else min(255, c + 2) for c in glass)
    inks = tuple(color(name, mode) for name in ("text_primary", "text_secondary", "icon"))

    def legible(amount):
        under = _over(fill[:3], glass, amount / 255)
        bg = _luminance(under) + .05
        for r, g, b, opacity in inks:
            fg = _luminance(_over((r, g, b), under, round(255 * opacity) / 255)) + .05
            if (bg / fg if light else fg / bg) < _CONTRAST["min_ratio"]:
                return False
        return True

    amount = _first_passing_byte(round(255 * fill[3]), 255, legible)
    return (*fill[:3], amount / 255)


def tint_opacity(role: str, backdrop_luma: float | None = None, mode: str | None = None) -> float:
    base = _GLASS["tint_opacity"][_ROLE_DEFAULT.get(role, role)]
    if backdrop_luma is None:
        return base
    _, alpha = glass_brush(role, backdrop_luma, mode)
    return base if alpha == round(255 * base) else alpha / 255
