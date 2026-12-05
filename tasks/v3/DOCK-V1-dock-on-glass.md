# DOCK-V1: dock items directly on the glass: no plates, plain clock, even spacing, divider

**Source:** Mohannad's acceptance notes 1, 3, 4 and his contrast resolution (decisions V18, V19). **Time box:** 1h. **Branch:** `agent/v3-dock-v1`. **Start after:** QA-F2b is merged.
Read `tasks/v3/README.md` first (scope, contracts, local git only, private-desktop readbacks, before-done steps).

## References
There are no mockup files or videos. **Don't search for them.** Go by the notes below, the **Depth recipe** and the **Pixel gate** in `DESIGN.md`, and the amended `contracts/theme.md` (`glass_brush` dock note + `ink_mode`).

## Owns
`src/v08_dock.py`, `src/theme.py` (add `ink_mode` per the contract; the dock branch of `glass_brush` only if step 3 is needed), `tests/test_dock_on_glass.py` (new), `tests/test_live_contrast.py` (added on request: **only** the dock-bar `paint_control_plate` assertion near line 241, changed to expect zero plates; no other edits there), `tests/test_theme.py` (added V21: **only** `test_dock_keeps_its_tint_across_backdrops_and_caps_custom_opacity`: keep the no-sample behaviour, assert a uniform sampled dock brush <= 70% with the 4.5:1 V16 floor). `contracts/` and `tokens.json` are orchestrator-owned: if you need a new token, put it in your report and use a module constant meanwhile. Do **not** edit `src/dock_stacks.py` (DOCK-V2 owns it). Don't delete `paint_control_plate` (the stack fan tiles still use it). Evidence: `docs/evidence/DOCK-V1/**`.

## Do
1. **No per-item plates in the dock bar** (note 1). Remove the `paint_control_plate` calls behind the clock (`action == "setup"`) and behind fallback glyphs (search, dock_page, glyph pins). Keep: the glass, the hover highlight, the running dot, badges.
2. **Contrast >= 4.5:1 without plates, in this order of preference. Stop at the first step that passes:**
   1. **Adaptive ink:** implement `theme.ink_mode(role, backdrop_luma, mode)` (contract). The dock reads `text_primary`, `text_secondary` and `icon` from `color(name, ink_mode("dock", luma))`, using the dock's existing wallpaper-luma sample (no screen capture, no polling). Use W1d's rule: a modeled floor of 5.2:1.
   2. Only if step 1 doesn't reach it: a **soft text shadow** behind the clock text and icon glyphs: blurred, radius <= 2 DIP, alpha <= 0.35, the ink-inverse colour. Never a bright ring or a hard edge (the pixel gate fails fringe halos).
   3. Only if still short: a **slightly stronger glass tint across the whole dock** (uniform). Stay within the depth recipe's 55-65% effective tint if possible, with transmission >= 10%. Report which steps you needed and why.
3. **Clock** (note 3): plain text on the glass. Time in Segoe UI Variable (fallback Segoe UI) **weight 300** (depth recipe), body size; date as a small caption under it, **UPPERCASE 11 px** (depth recipe), secondary ink. Respect the 12/24 h setting. Width = text width + the standard gap.
4. **Spacing + divider** (note 4): equal visual gaps between all items (apps, controls, clock), horizontal and vertical dock (DESIGN.md: the 6 px icon gap). One divider between the app group (builtins/pins/stacks/page) and the system group (search, clock/setup): a 1 DIP hairline, about 50% of the dock thickness, border ink, clearly visible in both ink modes. Exactly one divider; none if one group is empty.
5. Depth recipe items stay true: the gradient border, the sheen, the 2-layer shadow, a hover lift of 2 px / scale 1.08, a press scale of 0.98 over 120-180 ms, real Fluent icons.
6. No regressions: drag reorder, hit rects, the vertical dock, autohide, previews, badges, the running dot, the transmission check.

## Done when
- [ ] `tests/test_dock_on_glass.py`: (a) a recording canvas shows **no plate call** for the clock/search/glyph items in the dock bar; (b) `ink_mode` returns "dark" over a bright backdrop and "light" over a dark one, and the chosen ink models >= 5.2:1; (c) the clock font weight is 300 and the date is an uppercase 11 px caption; (d) the gaps between consecutive item rects are equal (+-1 px) in horizontal and vertical layouts; (e) exactly one divider between the groups
- [ ] Evidence in `docs/evidence/DOCK-V1/`: private readback screenshots at 100/150/200% on a light and a dark wallpaper (horizontal + vertical); 400% pixel-gate crops of the clock text and a glyph edge; a table of V16 contrast for time/date/search glyph per wallpaper, plus which contrast steps (1/2/3) were used; the dock transmission % (>= 10%) and the effective tint %
- [ ] Merge `agent/integration`, the full suite passes, `tasks/v3/README.md` §6 scope check. Local commits only
