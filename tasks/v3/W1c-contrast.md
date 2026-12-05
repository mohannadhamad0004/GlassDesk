# W1c: Match-wallpaper keeps text ≥ 4.5:1 (criterion 4)

**Time box:** 45m. **Branch:** `agent/v3-w1c-contrast`.

## Evidence
QA-F C4: with Match wallpaper on the **light fixture**, the island clock text is **4.18:1** (< 4.5). Palette updates in 49–106 ms are fine.

## Owns
`src/wallpaper_theme.py`, `tests/test_wallpaper_theme.py`

## Do
After deriving the tint/accent/mode, validate against every text role on the glass (`text_primary`, `label`, `icon`) using `theme.tint_opacity`/composited-background maths. If any role falls below 4.5:1, adjust the **derived** tint luminance (darken in dark mode / lighten in light mode) or pick the safer mode, until all roles pass. Never exceed the 0.85 opacity ceiling.

## Done when
- [ ] Tests on the QA light/dark fixtures + the 3 W1 fixtures: every text role ≥ 4.5:1 after derivation (computed with the same model FIX-1b calibrated), and the island clock case is covered explicitly
- [ ] `tasks/v3/README.md` §6
