# Q1-P: Quick setup presets apply to every surface within 300 ms (C3 fix)

**Time box:** 1h. **Branch:** `agent/v3-q1-p`. Read `tasks/v3/README.md` first.

## Finding (QA-F2b, `docs/final/criteria.md` row 3, `docs/final/v3-865ce8e/quick/result.json`)
All 5 cards update all 11 measured windows, but only **7/25** trials finish within 300 ms. Preset medians are **303.2-305.4 ms**, with a maximum of 328.3 ms. The timestamp = the click until the first of two matching compositor samples of the settled region. GOAL C3: "applies its look to every surface within 300 ms". **No tolerance reinterpretation (V15)**: fix the product.

## Owns
`src/settings_qt/quick_setup.py`, `src/settings_qt/controller.py`, `src/desktop_settings.py`, `tests/test_quick_setup_latency.py` (new). Do **not** edit `src/theme.py` or `src/v08_dock.py` (DOCK-V1 owns them), `src/dock_stacks.py` (DOCK-V2) or the island level files (I1-P). If the hot spot is in a file you don't own, report it before editing. Evidence: `docs/evidence/Q1-P/**`. Added on request: `src/settings_qt/__main__.py` and `src/settings_qt/windows.py` (only the Mica/caption sync on the preset path; FIX-2 caption/Snap and v2 Settings Mica must not regress).

## Do
1. Profile the click → last surface repaint path (Qt slot → settings write → apply → `theme.on_change` fan-out → per-surface repaint). Look for synchronous disk writes before applying, serial repaints that could be batched in one UI-queue pass, repeated wallpaper/luma sampling, or a debounce/animation delay.
2. Apply first, persist after (the settings write must not sit on the critical path, but it must still happen and survive a crash within ~1 s).
3. Target a **median <= 220 ms and max <= 270 ms** on the private desktop for all 5 cards (margin for the live compositor).

## Done when
- [ ] Before/after timing table per card (private-desktop readback, 5 trials each) in `docs/evidence/Q1-P/`
- [ ] A regression test asserting the settings write is off the apply critical path and the surfaces are repainted in one pass
- [ ] Merge `agent/integration`, the full suite passes, the README §6 scope check. Local commits only
