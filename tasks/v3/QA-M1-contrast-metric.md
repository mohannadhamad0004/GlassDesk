# QA-M1: Criterion 1 metric per V16 (WCAG colour contrast) + re-measure (QA lane)

**Time box:** 1h. **Branch:** `agent/v3-qa-m1`. **Start after:** QA-B3 done and FIX-1b merged.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. Change the C1 primary metric to V16: for each text/glyph draw, ratio = WCAG contrast between the **effective text colour** (the theme colour alpha-composited over the measured background) and the **measured live composited background luminance** in a ring 2–4 px around the glyph's bounding box (excluding other ink). Keep the ink-peak metric as a secondary column, and add a native Windows text reference at the same size per scale.
2. Keep V10 (exclude full-colour app/file icons) and V11 (charts 3:1).
3. Validate it on the 8 native calibration controls and synthetic cases (unit tests).
4. Re-run the full C1 matrix (all surfaces × Light/Dark × light/dark fixture × 100/150/175/app-2×) on the head with FIX-1b merged.
5. Restore the desktop (V9: never stop PID 26964).

## Done when
- [ ] `docs/qa/v3-c1-<sha>/summary.md`: PASS/FAIL per cell (V16 primary, ink-peak secondary, native reference), with the worst crops
- [ ] `tasks/v3/README.md` §6
