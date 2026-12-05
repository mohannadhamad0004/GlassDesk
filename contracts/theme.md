# Contract: theme / colour mode (v3 FIX-1). Orchestrator-owned, builders implement and may not change it

## Source of truth
`contracts/tokens.json` → `modes.dark`, `modes.light`, `modes.contrast`. The legacy `color.*` block stays (dark default) for old callers, but **new and migrated code reads only through `src/theme.py`**.

## `src/theme.py` API (A1a creates it)
```python
def mode() -> str
    # "light" | "dark": the effective colour mode for overlay surfaces.
    # Resolution: Settings "appearance" (Light/Dark/System) → System = Windows AppsUseLightTheme.
    # W1 (Match wallpaper) will later call set_override(...); manual settings win (GOAL W1).
def set_override(mode: str | None) -> None   # used by W1 only; None clears
def color(name: str, mode: str | None = None) -> tuple[int, int, int, float]
    # names: text_primary, text_secondary, label, icon, accent, warning, control_fill,
    #        control_fill_hover, chart.cpu, chart.gpu, chart.ram; returns RGBA (alpha 0..1)
def glass_tint(mode: str | None = None) -> str            # hex
def border(mode=None) -> dict ; def sheen(mode=None) -> dict
def tint_opacity(role: str, backdrop_luma: float | None = None, mode: str | None = None) -> float
    # role in dock|island|widget|search|menu. Default = tokens glass.tint_opacity[role].
    # If backdrop_luma (0..1, mean luminance of the wallpaper region under the surface) is given,
    # raise opacity just enough that text_primary vs the composited glass reaches
    # modes.contrast.min_ratio (4.5), capped at modes.contrast.tint_opacity_ceiling (0.85).
def on_change(callback) -> None   # called on the Tk thread (BUG-1 UI queue) when mode/override changes
def set_accent_override(hex_color: str | None) -> None   # W1 only; None clears. color("accent") returns it (per mode,
                                                          # lightened/darkened to keep >= 4.5:1 for accent-coloured glyphs)
def set_tint_override(hex_color: str | None) -> None     # W1 only; None clears. glass_tint() returns it
def glass_brush(role: str, backdrop_luma: float | None = None, mode: str | None = None)  # (added for DOCK-T)
    # The role-aware brush parameters the native Surface sends to DWM (tint colour + opacity). Callers MUST pass the role.
    # The dock role caps opacity so that transmission stays >= 15% (v2 criterion 3: 7–80%). The dock's text/glyph
    # contrast is met by a local plate (control_fill) behind the clock/glyphs, not by whole-dock opacity.
    # AMENDED (Mohannad, decisions V18 + V19): NO per-item plates/boxes behind any dock-bar item (clock, search,
    # glyphs, stacks). Dock text/glyph contrast >= 4.5:1 (V16 metric) is reached in this order of preference,
    # stopping at the first step that passes:
    #   1. adaptive ink: dock text/glyphs use the light- or dark-mode tokens chosen per backdrop brightness (see ink_mode)
    #   2. a soft text shadow behind the clock and icon glyphs: dark-ish, blurred, radius <= 2 DIP, alpha <= 0.35,
    #      never a bright ring or a hard edge (the DESIGN.md pixel gate fails fringe halos)
    #   3. a slightly stronger glass tint across the WHOLE dock (uniform, never per item). Stay in the DESIGN.md
    #      depth recipe's 55-65% effective tint if possible; transmission stays >= 10% (v2 range 7-80%).
def ink_mode(role: str, backdrop_luma: float | None = None, mode: str | None = None) -> str   # (added V19)
    # "light" | "dark": the token set whose text_primary has the higher modeled contrast against the role's
    # composited glass over this backdrop (W1d rule: modeled floor 5.2:1). Callers then read color(name, ink_mode(...)).
    # None backdrop -> mode().
# Precedence: a manual setting wins when match_wallpaper_overrides[setting] is True; otherwise a W1 override; otherwise tokens.
# (added by the orchestrator for W1; implemented by W1 in src/theme.py AFTER FIX-1b merges)
```

## Rules
- Every surface repaints within 300 ms of a mode change (Q1/W1 depend on it).
- Wallpaper luminance under a surface: sampled once per surface placement / wallpaper change from the wallpaper bitmap (no screen capture, no polling loop).
- Native callbacks never call Tk directly (BUG-1 rule): use the UI queue.
