# A1b: Widget text/icon/chart colours follow the colour mode (FIX-1)

**Time box:** 1h. **Branch:** `agent/v3-a1b-widgets`. **Start after:** A1a merged. Runs in parallel with A1c (disjoint files).

## Owns
`src/v08_widgets.py`, `tests/test_theme_widgets.py` (new), `tests/test_widget_*.py` (**only** legacy colour/alpha-value assertions → assert the theme contract instead; added 13:31)

## Do
Every colour in all 7 widgets (clock, date, calendar, music, battery, performance, network) and the hover controls/menus comes from `theme.color(...)` (`contracts/theme.md`), never from `TOKENS['color']` directly. That covers text, icons, chart lines and fills, accent, warning, control fills, and the today circle. Repaint on `theme.on_change`.

## Done when
- [ ] Test: render every widget off-screen in light and dark mode. Measure the text-ink vs local-glass contrast (composited over white and black backdrops using `theme.tint_opacity`) ≥ 4.5:1 for primary text and icons
- [ ] A grep shows no `TOKENS["color"]` / `TOKENS['color']` reads left in `v08_widgets.py`
- [ ] Off-screen PNGs of all 7 widgets, light and dark, at 1×/1.5×/2× in `docs/evidence/A1b/`
- [ ] `tasks/v3/README.md` §6



