# L2-1: Dock content on tokens (lane L2, dock + island)

**Model:** gpt-6.2-sol, Medium. **Time box:** 2h. **Branch:** `agent/l2-dock`.

## Goal
The dock's *content* meets DESIGN.md: spacing, icons, type, hover and press motion, and a running-app dot. The glass, border, shadow and corners come from lane L1 (L1-1), so don't draw rims or corners yourself.

## Owns
`src/v08_dock.py`, `tests/test_dock.py` (new)

## Do
1. Load `contracts/tokens.json`. Replace every hardcoded visual value in `src/v08_dock.py` (T0-B table, `docs/reports/T0-codex-b.md`, section `v08_dock.py`) with tokens: dock icon 40, padding 8, icon gap 6.
2. Hover: lift −2px plus scale 1.08 (`motion.dock_hover_scale`) over 120ms with the token easing. Press: scale 0.98. All motion is scaled by Animation speed, and speed 0 means no motion.
3. Running-app dot in `accent`, centred under the icon.
4. Replace every letter or Unicode glyph in the dock, previews and menus with Segoe Fluent Icons code points (falling back to Segoe MDL2 Assets).
5. Request icons at destination pixel size: call `get_icon(path, px)` with `px = round(icon DIP × scale)` (hover size included). L1-2 implements the size-aware `get_icon` in `src/v08_shell.py`. Until it lands, keep calling the current API through a one-line adapter in `v08_dock.py`.
6. Keep pins, reorder, the pin library, previews, autohide and the context menus working.

## Done when
- [ ] No hardcoded visual literals left in `v08_dock.py` (a grep for colour hex / bare px numbers in paint code shows only token lookups)
- [ ] Off-screen PNGs of the dock content at scale 1.0/1.5/2.0, idle, hover and press, in `docs/evidence/L2-1/`
- [ ] Unit tests: layout math (gap/padding/icon at 3 scales), hover/press easing endpoints, speed 0
- [ ] `python -m unittest discover -s tests` passes
