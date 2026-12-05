# I1-P2: the level popup hides 1.5 s after the last key, including the first press

**Time box:** 45 min. **Branch:** `agent/v3-i1-p2b`. Read `tasks/v3/README.md` first.

## Finding (QA-D C5, reported 02:43)
Onset passes (30/30 <= 150 ms), but the **visual hide fails on the first press after startup**: collapse starts **1683.0 ms** and **1694.9 ms** after onset (reproduced twice). Other presses collapse at 1480-1536 ms. GOAL C5: "It hides after 1.5 s of inactivity". Likely cause, introduced by I1-P: the popup now shows on the key press, and the later Core Audio endpoint callback for the **same** press (about 180 ms later on a cold endpoint) `poke()`s the panel, which restarts the 1.5 s timer.

## Owns
`src/island_panels/levels.py`, `src/system_levels.py`, `tests/test_levels_onset.py`. Evidence: `docs/evidence/I1-P2/**`. Don't touch other files.

## Do
1. Confirm with a private-desktop trace (key time, endpoint callback time, poke/timer resets, collapse start).
2. Measure inactivity from the last **user input** (key press or slider drag), not from the level callback: a callback that only reports the level of an already-shown press updates the bar without resetting the hide timer. A real new key press still resets it.
3. Keep onset (<= 110 ms private) and bar tracking unchanged.

## Done when
- [ ] Private trace: collapse starts at 1500 ms +- one frame after the last key, for first-after-start, after-hide and repeated presses (10 each), in `docs/evidence/I1-P2/`
- [ ] A regression test: an endpoint callback after the key press doesn't extend the hide deadline; a new key press does
- [ ] Merge `agent/integration`, the full suite passes, `python tools/premerge_scope.py <branch> tasks/v3/I1-P2-hide-timer.md --base agent/integration`. Local commits only
