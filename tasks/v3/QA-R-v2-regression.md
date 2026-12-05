# QA-R: v2 regression gate on the v3 base (QA lane, sole display owner)

**Time box:** 1h. **Branch:** `agent/v3-qa-r`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. Run the **v2 gate** (`docs/archive/GOAL-v2.md` criteria; harness `tools/qa`) on `agent/integration` `a2748dc` (= v2 squash + the v3 plan, no product changes). This is the regression baseline for v3 criterion 11. Commit to `docs/qa/v3-baseline-a2748dc/`.
2. Add a **light colour mode** pass to the harness (lesson: v2 never tested Settings `appearance=Light`): the same surfaces in Light and Dark mode × light/dark wallpaper × 100/150/175/app-2×, plus a **contrast detector** for v3 criterion 1. Measure text/icon vs local glass background contrast per surface (the WCAG ratio from the composited pixels: text-ink pixels vs adjacent background pixels). Validate the detector on a native Windows window (e.g. Notepad light and dark) before trusting it (lesson B7).
3. Record a baseline contrast table (it's expected to FAIL in Light mode today, which is the FIX-1 bug).
4. Restore Windows 100% + the original Spotlight wallpaper, and verify it.

## Done when
- [ ] `docs/qa/v3-baseline-a2748dc/summary.md` with the v2 rows plus the new contrast table
- [ ] Detector unit tests on synthetic good/bad + the native validation numbers
- [ ] The scope check passes. Local commits only. Never push or open a PR
