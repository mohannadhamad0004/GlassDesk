# L4-2: QA gate covers icon edges and criteria 14–15 (lane L4)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l4-gate-icons`. **Start after:** L4-1 done (the harness exists).

## Owns
`tools/qa/**`, `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. **Icon-edge fringe detector** (pixel gate, criteria 1–2): for every dock app icon and search result icon, take a 400% crop and flag dark halos (on a light wallpaper) or light halos (on a dark one). An edge pixel that is darker or lighter than both its interior neighbour and the background by more than a calibrated threshold fails. Calibrate on the current dock (Mohannad reports dark dots, so it should FAIL) and on a synthetic premultiplied-correct icon (PASS).
2. **Criterion 14 check:** drag a widget with synthetic mouse input (no Settings unlock), restart the app, verify the position is restored, and verify snapping near a screen edge if enabled.
3. **Criterion 15 check:** hover shows the close/hide and lock controls. Right-click shows the menu with Hide, Lock position, Size and Settings. Hide, then restore from the tray and from the dock menu.
4. Add rows 14 and 15 to `summary.md` / `summary.json`.

## Done when
- [ ] Detector unit tests on synthetic good/bad icons pass, and the calibration is recorded in `tools/qa/README.md`
- [ ] A run on the current `agent/integration` head produces rows 1–15 (14/15 may be FAIL until L3-8/L3-9 land)
- [ ] The display is restored (100% + the Spotlight wallpaper)
