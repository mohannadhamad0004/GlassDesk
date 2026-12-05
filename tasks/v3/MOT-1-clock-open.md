# MOT-1: Clock open motion back inside 120-180 ms (C11 / v2 criterion 7 fix)

**Time box:** 1h. **Branch:** `agent/v3-mot-1`. Read `tasks/v3/README.md` first.

## Finding (QA-F2b, `docs/final/v3-865ce8e/v2/README.md` row 7, `focused-retest.json`)
The v2 motion gate: Clock open estimated **196.9 ms** against a limit of 196.7 ms (180 ms + 1 refresh, D20/D23). Three focused opens: **199.29, 206.46, 201.87 ms**. No stutter. In v2 it measured 190 ms, so this is a v3 regression. **No tolerance reinterpretation (V15)**: like D1b for the fan, retime the product.

## Owns
The file that drives the Clock open animation. **Find it first and report the file name in a checkpoint before editing** (it must not be `v08_dock.py`, `theme.py`, `dock_stacks.py`, `settings_qt/*` or the island levels files, which other builders own). Plus `tests/test_clock_open_motion.py` (new). Identified file (added on request): `src/v08_native.py` (only `Surface.place`/`Surface.fade` timing; it's shared by every overlay, so if a change isn't limited to the Clock open path, the evidence must show the island morph, the stack fan (C9, ~150 ms) and the hover/press timings unchanged). `contracts/tokens.json` is orchestrator-owned: if the motion token itself is wrong, report it. Evidence: `docs/evidence/MOT-1/**`.

## Do
1. Find why the v3 open takes ~200 ms (an extra first-frame delay from the v3 theme/glass brush work, a duration token change, or a start one tick after the commit).
2. Retime to a **150 ms target**, starting on the same commit as the first frame (as D1b did for the fan). Keep the easing token.
3. Check that the island morph, the fan and the hover/press motion are unchanged.

## Done when
- [ ] 5 private-desktop open measurements, all <= 170 ms estimated full duration, in `docs/evidence/MOT-1/`
- [ ] A regression test on the duration and the same-tick start
- [ ] Merge `agent/integration`, the full suite passes, the README §6 scope check. Local commits only
