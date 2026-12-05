# I1-P: the level popup shows within 150 ms on every press (C5 fix)

**Time box:** 1h. **Branch:** `agent/v3-i1-p`. Read `tasks/v3/README.md` first.

## Finding (QA-F2b, `docs/final/criteria.md` row 5, `docs/final/v3-865ce8e/levels/result.json`)
Volume-key popup onset: median **50.3 ms**, but **9/10** within 150 ms, with a maximum of **217.3 ms**. GOAL C5: "show the popup within 150 ms". One slow press = a fail. Everything else in C5 passes (bar tracking, 1.5 s hide, brightness 75.5 ms, flyout documented). **No tolerance reinterpretation (V15).**

## Owns
`src/island_panels/levels.py` (or the levels panel module), `src/system_levels.py`, `tests/test_levels_onset.py` (new). Do **not** edit `src/v08_island.py` / `src/island_host.py` unless the cause is proven to be there. Report it first, then it's yours. Don't edit `theme.py`/`v08_dock.py` (DOCK-V1), `dock_stacks.py` (DOCK-V2) or the settings files (Q1-P). Evidence: `docs/evidence/I1-P/**`. Added on request (I1-P fix): `src/v08_native.py`, limited to `invalidate_wallpaper` also clearing the decoded `_wallpaper_bitmap` cache (the stale (path, mtime) entry when a wallpaper is rewritten within one mtime tick), plus a deterministic regression in the owned test.

## Do
1. Find which press was slow in `result.json` (first press? after the panel hid? during a morph from another panel?) and reproduce it on the private desktop with synthetic volume-key input.
2. Fix the cold path: e.g. pre-create/pre-warm the panel and the Core Audio endpoint at startup, avoid a blocking COM/WMI call on the key path, show the panel immediately and fill the level when it arrives, and make sure the morph starts on the same UI-queue tick.
3. Target **max <= 110 ms over 30 presses**, including the first press after startup, the first after the hide, and a press during a running morph.

## Done when
- [ ] A 30-press onset table (first-after-start, after-hide, mid-morph cases) in `docs/evidence/I1-P/`
- [ ] A regression test covering the cold-path fix (e.g. no blocking call on the key path; the panel is pre-warmed)
- [ ] Merge `agent/integration`, the full suite passes, the README §6 scope check. Local commits only
