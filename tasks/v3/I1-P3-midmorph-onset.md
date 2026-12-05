# I1-P3: volume popup within 150 ms when pressed mid-morph (C5 final fix)

**Time box:** 1h. **Branch:** `agent/v3-i1-p3b`. Read `tasks/v3/README.md` first.

## Finding (QA-D final, product 9390876, `docs/final/criteria.md` row 5 + the C5 evidence it links)
**27/30** onsets <= 150 ms. The 3 misses are all **mid-morph** presses: **171.6, 174.8, 168.9 ms**. A size-aware follow-up had two early-morph misses: 210.2 and 199.9 ms. First-after-start and after-hide pass. The hide now passes (1499-1515 ms). **This is a regression:** on 09e4bf4, before I1-P2, QA-D measured mid-morph at 134.5-140.7 ms. Suspects: I1-P2's change to `poke`/show handling (`levels.py`, `system_levels.py`), or the host waiting for a running morph to finish before retargeting to the levels panel.

## Owns
`src/island_panels/levels.py`, `src/system_levels.py`, `src/island_host.py` (only the show/retarget-during-morph path), `tests/test_levels_onset.py`. Evidence: `docs/evidence/I1-P3/**`. No other builder is running.

## Do
1. Reproduce on a private desktop: start a morph (e.g. media -> toggles, or a levels hide collapse), press volume at 0, 30, 60 and 90% of the morph, and trace key -> show request -> host retarget -> first levels frame.
2. Fix it so a level key **retargets the running morph immediately** (start the levels morph from the current interpolated geometry on the same UI-queue tick) instead of waiting for the morph to end. Keep I1-P2's rule: only user input resets the hide deadline.
3. Target on the private desktop: **every onset <= 110 ms** across 40 presses (10 each at 0/30/60/90% of a morph), plus first-after-start and after-hide unchanged; the hide is still 1500 ms +- one frame after the last key.
4. No regressions: C6 pill/notch round trips (same HWND, geometry), the media panel, the stack fan, and the hide.

## Done when
- [ ] A trace table (the four morph phases + first-after-start + after-hide; onset and hide) in `docs/evidence/I1-P3/`
- [ ] A regression test: a show request during a running morph retargets on the same tick (no wait for the morph's end)
- [ ] Merge `agent/integration`, the full suite passes, `python tools/premerge_scope.py <branch> tasks/v3/I1-P3-midmorph-onset.md --base agent/integration`. Local commits only
