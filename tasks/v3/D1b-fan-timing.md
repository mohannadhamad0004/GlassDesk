# D1b: Stack fan-out duration within 120–180 ms measured (criterion 9)

**Time box:** 30m. **Branch:** `agent/v3-d1b-fan-timing`.

## Evidence
QA-B2 (`docs/qa/v3-b2-1e839b3/`): the live fan-out measured **189.0 / 192.5 ms** against the 120–180 ms criterion (the 180 ms token + the first-frame/commit overhead).

## Owns
`src/dock_stacks.py`, `tests/test_dock_stacks.py`

## Do
Target a **150 ms** fan open/close (speed-scaled), start the animation on the same commit as the window show (no extra frame), and keep the token easing. The measured live duration must land in 120–180 ms.

## Done when
- [ ] The test asserts the 150 ms target and the same-commit start. Off-screen frame timing evidence
- [ ] `tasks/v3/README.md` §6
