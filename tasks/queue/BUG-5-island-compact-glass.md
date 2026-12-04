# BUG-5: Compact island fails the glass check at 100%

**Lane:** L2. **Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/bug-island-glass`.

## Symptom
QA run `docs/qa/run-84a6a81/`: criterion 3 fails for `island-compact` at Windows 100% on the light and/or dark fixture. The wallpaper's stripe detail or contrast doesn't show through the compact pill the way it does on every other overlay (expanded island, all widgets and the dock pass). Look at that run's island-compact captures and `summary.json` glass entries first.

## Owns
`src/v08_island.py` (compact paint only), `tests/test_island.py`. If the cause is in the shared surface (pill radius 18 on a 40 DIP-high surface, the tint role, the content texture covering the backdrop), report it with `--needs-input` instead of editing `v08_native.py`.

## Do
Find out why: an opaque content fill, art/plate covering most of the pill, tint above 0.55 for this role, or the measurement window being mostly text/icons. Fix it in the content (translucent plates only, nothing opaque behind the text). If the cause is the QA measurement on a tiny surface, show it with numbers and propose the harness fix.

## Done when
- [ ] Root cause stated, with a measured content alpha map of the compact pill (off-screen) showing most of the pill transmits the backdrop
- [ ] `python -m unittest discover -s tests` passes
