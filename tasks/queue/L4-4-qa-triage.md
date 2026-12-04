# L4-4: Triage the failing rows into product defects vs harness thresholds (QA, display owner)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l4-triage`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do
Using `docs/qa/run-9a920e2/` and a fresh run on the current `agent/integration` head:
1. **C11 hotkey open 1,420 ms** (it was 301.9 ms on ede7986; L1-3 measured 222 ms off-screen). Did the harness change what it measures when it switched to following the startup entry point (cold start versus a warm hotkey toggle of already-running surfaces)? Measure the **warm** path exactly as the criterion says: the app is running and idle, then `WM_HOTKEY` → all surfaces frame-stable. Give the median of 10 and the cold-start time separately.
2. **C10 RAM 298 MiB** versus PERF-1's 162 MiB: is the Qt Settings process (or a leftover) included? Report the per-process breakdown.
3. **C4 padding (first ink 4–8 DIP, needs ≥ 16):** what is the first ink? The rim/sheen/shadow, a header glyph, or real content? Crop and report per surface. Exclude the glass rim and sheen from "ink".
4. **C5 radii (7/22, max error 6.47 DIP):** which surface/scale groups fail? Is the error from shadow/rim blending in the fit or a real radius mismatch? Verify the fitter on a synthetic AA rounded rect of radius 18/20/22 at 1× and 2×.
5. **C2/C6 (23/44 details, 167/451 draws):** list the failing surface + element + metric, and verify each detector on a native Windows reference at the same size. Flag any threshold stricter than native Windows text/icons.
6. **C7/C8:** list which gaps are stutter (>2× refresh) versus capture jitter. Is the 2–3 px raster box drift on content or on the shadow?

Produce `docs/qa/triage-<sha>.md`: for each failing row, **product defects** (surface, element, measured vs target, likely file) and **harness corrections** (with proof on synthetic or native references). Commit the harness fixes you prove.

## Done when
- [ ] The triage file is committed and summarised in the done report (the product-defect list is what the orchestrator turns into tasks)
- [ ] The harness changes have unit tests. The display is restored (100% + the Spotlight wallpaper)
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, and run `python tools/premerge_scope.py agent/l4-triage tasks/queue/L4-4-qa-triage.md`
