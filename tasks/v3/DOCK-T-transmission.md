# DOCK-T: Dock glass transmission back within 7–80% (v2 criterion 3 regression) with text ≥ 4.5:1

**Time box:** 45m. **Branch:** `agent/v3-dock-t`.

## Evidence (`docs/qa/v3-v2-classify/summary.md` V2-DOCK-GLASS)
At 100%, Dock transmission is **6.73–6.94%** in v3 runs vs **36.91%** on the a2748dc baseline. The v2 gate requires 7–80%, and blur passes. Cause: the V2/FIX-1b contrast-driven tint raises the dock role's opacity to near the 0.85 ceiling over light wallpapers.

## Owns
`src/theme.py` (`tint_opacity` + the role-aware `glass_brush` per `contracts/theme.md`, dock-only behaviour change), `tests/test_theme.py`, `tests/test_live_contrast.py`; added 22:16: `src/v08_native.py` (**only** forwarding the surface role into `theme.glass_brush` in `Surface.update_tint`, and the dock clock/glyph local plate if it lives there) **only after LEAK-2 merges**. The orchestrator says go; added 22:18: `src/v08_dock.py` (**only** plates behind the clock, fallback glyphs and preview titles; app icons untouched) **now**, and `src/dock_stacks.py` (only the stack fallback glyph/tile label plates) **after LEAK-2 merges**, together with the native role forwarding

## Do
The dock is mostly full-colour app icons (V10-excluded) + small glyphs/clock. Cap the dock role's opacity so transmission stays ≥ 15% (target ~30%), and meet the dock's text/glyph 4.5:1 through the **text colour side** (`text_primary`/`icon` for the dock already at max contrast per mode) or a **local plate behind the dock clock/glyphs** in the token `control_fill`. Don't raise the whole-dock opacity. Keep widgets/island unchanged.

## Done when
- [ ] A private DWM readback over the QA light/dark fixtures: dock transmission 7–80% (target ≥ 15%) in both modes. Dock text/glyph V16 ≥ 4.5:1
- [ ] Tests for both constraints. Other roles' `tint_opacity` is unchanged (regression)
- [ ] `tasks/v3/README.md` §6


