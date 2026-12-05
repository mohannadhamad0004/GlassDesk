# Q1: Quick setup page (B-Dock+Settings lane, criterion 3)

**Time box:** 1h. **Branch:** `agent/v3-q1-quick`. **Start after:** FIX-2 merged.

## Owns
`src/settings_qt/**`, `tests/test_quick_setup.py` (new); added 14:15 (narrow): `src/v08_settings.py` (**only** make `surface_style` honour the saved radius), `src/v09_settings.py` (**only** add/normalise `match_wallpaper` bool default False and `match_wallpaper_overrides` = {`tint`: False, `accent`: False, `mode`: False}, so W1 doesn't touch the schema), `tests/test_settings_qt.py` (only the navigation needed now that Quick setup is the first page), `tests/test_v08_settings.py` / `tests/test_v09*.py` (only the new-key/radius assertions)

## Do
The new first page, "Quick setup": 5 large clickable preview cards (Clear glass, Frosted, Minimal, Vibrant, Match wallpaper), each a mini live preview and a preset of existing keys (backdrop, tint opacity, tint strength, radius, colour mode, animation). 3 simple sliders: Transparency, Roundness, Size (mapping to the existing keys). A small "Advanced settings" link at the bottom opens the existing pages. **Every setting on every page gets a one-line description** (one table). Clicking a card applies through the existing save + SettingsChanged path. Target: every surface updated within 300 ms. "Match wallpaper" sets `match_wallpaper=True` (W1 implements the behaviour).

## Done when
- [ ] Tests: each card writes the exact preset keys; the sliders map; "Advanced" reaches all 6 existing pages; every control has a non-empty description
- [ ] Off-screen grabs of the page light and dark at 1×/2× in `docs/evidence/Q1/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).

