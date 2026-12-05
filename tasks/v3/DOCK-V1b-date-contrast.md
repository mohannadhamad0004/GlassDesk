# DOCK-V1b: dock date caption >= 4.5:1 live (incl. Match wallpaper)

**Time box:** 1h. **Branch:** `agent/v3-dock-v1b`. Read `tasks/v3/README.md` first. Contract: `contracts/theme.md` (`glass_brush` dock note V18/V19 + `ink_mode`), run-log V19/V21.

## Finding (QA-D, `docs/evidence/QA-D/README.md` + `dock/result.json` on branch `agent/v3-qa-d`, commit 0aeee8e)
Live V16 on the real display: time **5.88:1 PASS**, search glyph **5.87:1 PASS**, but the **date caption 4.09:1 FAIL** (other samples 3.78 and 3.15). The worst case is Windows 100%, the light fixture, the horizontal dock, **Match wallpaper on**. Also, live dock transmission is **29.2-29.6%**, while DOCK-V1 measured 14.8-16.0% at its 69.8% uniform tint on the private desktop. So the live dock is probably **not getting the sampled V19 brush**: e.g. the Match-wallpaper tint override (`set_tint_override`) or a missing/unsampled `backdrop_luma` on the live path falls back to the no-sample 55% tint and to `mode()` ink.

### Added V26: QA-D v2 gate finding (same root cause)
v2 overlay transmission: **43/44 pairs pass. The dock fails at Windows 175%: 2.68%** (v2 needs >= 7%, V18/V19 needs >= 10%). At Windows 100% it's 9.15% (meets v2, misses the 10% floor). So the contrast-driven dock opacity overshoots at some scale/luma combinations. **The fix must cap the dock brush so transmission is >= 10% at 100/150/175% and app-2x**, and reach the date contrast through ink (step 1: `text_primary` for the date) rather than more tint.

## Owns
`src/v08_dock.py`, `src/theme.py` (dock branch / `ink_mode` only), `src/wallpaper_theme.py` (only if the Match path must pass the dock's sample through), `tests/test_dock_on_glass.py`. Evidence: `docs/evidence/DOCK-V1b/**`. No other builder is running. The QA lane (QA-D) is using the real display: **don't touch it**.

## Do
1. Confirm the cause: log or read back the dock's live brush (tint, opacity), `backdrop_luma` and `ink_mode` per condition (Light, Dark, Match on; light, dark and busy fixtures) on a private desktop that reproduces QA-D's setup, including Match wallpaper and a Spotlight-style wallpaper path.
2. Fix it in V19 order: make the live path use the sampled dock brush and adaptive ink in every mode, including Match wallpaper (manual settings still win per W1). If the date still misses, use the stronger ink for the date (the `text_primary` role at caption size; the DESIGN.md recipe allows that: only *labels* are at 60%). No plates (V18/V19). Keep transmission >= 10%.
3. Every dock text draw (time, date, search glyph) >= 4.5:1 by V16 in all of QA-D's conditions (100/150/app-2x; light/dark/busy; Light/Dark/Match), with a margin: modeled >= 5.0:1.

## Rules for this run (V24)
QA-D is measuring timing-sensitive criteria at the same time. Run every heavy job (the full suite, readback loops) at **below-normal priority**, e.g. `start "" /belownormal /wait python -m unittest discover -s tests -q`. Never use the real display.

## Done when
- [ ] A per-condition table (brush opacity, luma, ink mode, V16 for time/date/glyph) before and after, in `docs/evidence/DOCK-V1b/`
- [ ] A regression test: with a tint override active (Match wallpaper), the dock still uses the sampled brush/ink and the date meets the floor
- [ ] A regression test + private readback: dock transmission >= 10% at 100/150/175% and app-2x on light and dark fixtures
- [ ] Merge `agent/integration`, the full suite passes, the README §6 scope check. Local commits only
