# L4-6: FINAL acceptance run and `docs/final/` (QA, display owner)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h; it **must finish by 11:45**. **Branch:** `agent/l4-final`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`

## Do (on the newest `agent/integration` head at start; pin it)
1. Full matrix rows 1–15 with the corrected harness. Commit it to `docs/qa/run-<sha>/`.
2. Assemble `docs/final/` per GOAL.md "Evidence to deliver": every surface (dock, island compact/expanded, 7 widgets, search, Settings) at 100/150/175% + app-2× on the light and dark fixtures; the 400% crops (corner, icon edge, text line) at 100% and 2× for the dock, island, one widget and Settings; perf numbers (idle CPU, RAM per process, warm hotkey open median of 10, cold start); a link to the 30-min soak (`docs/qa/run-f33c6e4/soak`, or rerun it if time allows); and a short screen recording (GIF/MP4) of hotkey open/close + widget drag if possible.
3. `docs/final/criteria.md`: every GOAL.md criterion 1–15 with PASS/FAIL, the measured value, and a link to the evidence.
4. Restore 100% + the original Spotlight wallpaper.

## Done when
- [ ] `docs/final/criteria.md` and the evidence are committed, and the done report includes the criteria table
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/l4-final tasks/queue/L4-6-final.md`

## Scoring rules for the final run (orchestrator decisions D23–D25, run-log)
- **C7 (D23):** judge the **estimated full duration** with the D20 ±1-refresh tolerance (120–180 ms → 103.3–196.7 ms). A gap that contains a missing capture is "unverified", not stutter. Stutter = a confirmed gap > 2× refresh between captured frames.
- **C5 (D24):** fit radii on the composition clip geometry or the flat fixture **with the shadow casters excluded** (the triage proved that the rim/shadow bias the contour). Cross-check against the requested radius in the app's render log. Report both numbers.
- **C2/C6 (D25):** "text as sharp as native Windows text": score each element **relative to a native Windows reference** (Notepad text, an Explorer icon) rendered at the same size and scale. PASS if it is ≥ the native reference on the same detector (within detector noise). Report the absolute numbers as well.
- **C3b:** capture Settings as the **foreground, active** window (Mica falls back to a flat colour when inactive). Report both the active and inactive readings.
- **C8:** after DRIFT-1, resize must be ≤ 1 px raster. Exclude the shadow casters from the outline detector, as DRIFT-1 showed.
