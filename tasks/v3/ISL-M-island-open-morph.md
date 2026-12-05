# ISL-M: island open morph <= 170 ms with the panel content visible from the first frame (C5 final)

**Time box:** 1h. **Branch:** `agent/v3-isl-m`. Read `tasks/v3/README.md` and `contracts/island_panels.md` (the morph is 120-180 ms with token easing) first.

## Findings (QA-D on 8cd5c30, `docs/final/v3-8cd5c30/` on branch `agent/v3-qa-d`, merged into integration)
- C5 primary matrix PASS 30/30 (max 147.8 ms, a thin margin), but the **required size-aware same-direction early follow-up FAILS 1/3: 65.2, 185.2, 179.3 ms**. The press arrives early in a morph already heading toward the levels geometry. I1-P3 noted: repeated keys on an already-selected Levels panel only poke the hide timer, and morph frames wait synchronously for DWM after placement. So the popup becomes "visible" only as fast as the morph progresses.
- **The island geometry open morph is ~200.7 ms** (2/4 opens and 1/4 closes > 196.7 ms), above the contract's 120-180 ms. The Clock v2 row passes.

## Owns
`src/island_host.py` (morph timing, the first-frame content, the frame pacing), `src/island_panels/levels.py` (only the paint during a morph), `tests/test_island_host.py`, `tests/test_levels_onset.py`. Evidence: `docs/evidence/ISL-M/**`. No other builder is running.

## Do
1. Trace the open morph on a private desktop: request -> first placed frame -> each frame -> settle. Find why it runs ~200 ms (an extra tick before the first frame, the synchronous DWM wait per frame adding to the duration, or a duration token mismatch).
2. Retime: open/close morphs target **150 ms** (within the token easing), and the first frame is placed on the same UI tick as the request. Don't block the UI thread on a DWM flush per frame if it stretches the duration.
3. Make the target panel's content (the levels glyph + bar) paint from the **first** morph frame (it may fade or scale in, but must be visibly present), so onset doesn't depend on the morph progress. That covers the same-direction early press.
4. Keep: I1-P2/I1-P3 behaviour (input-anchored 1.5 s hide; retarget from interpolated geometry), C6 pill/notch (same HWND, geometry), media panel, stack fan, Clock motion.

## Done when
- [ ] Private trace: 10 open + 10 close morphs, all <= 170 ms estimated full duration; 40 same-direction early presses (10 each at 0/10/20/30% of a levels open morph) + 40 opposite-direction mid-morph presses, all onsets <= 110 ms; hides 1500 ms +- one frame. Tables in `docs/evidence/ISL-M/`
- [ ] Regression tests: first morph frame on the same tick with panel content painted; the morph duration constant/timing respected without the per-frame DWM wait stretching it
- [ ] Merge `agent/integration`, the full suite passes, `python tools/premerge_scope.py <branch> tasks/v3/ISL-M-island-open-morph.md --base agent/integration`. Local commits only
