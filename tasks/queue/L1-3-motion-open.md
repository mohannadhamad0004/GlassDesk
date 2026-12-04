# L1-3: Surface motion, drag/resize and open time (lane L1)

**Model:** gpt-6.2-astra, High. **Time box:** 2h. **Branch:** `agent/l1-motion`. **Start after:** L1-2 merged.

## Goal
Criteria 7, 8, 11: open and close in 180ms without stutter, glass and content moving as one, and under 300ms from the `Ctrl+Alt+G` hotkey to fully drawn.

## Owns
`src/v08_native.py`, `src/v08.py`, `src/hotkeys.py`, `tests/test_motion.py` (new)

## Do
1. Replace `AnimateWindow` with composition-driven open/close: opacity 0→1 and scale 0.98→1 over `motion.open_close_ms` with the token easing, scaled by Animation speed (speed 0 = instant). Close runs in reverse, then hides.
2. A shared `Motion` helper (one timer per active animation, stopped when idle, never a free-running tick) exposing `hover(key)` / `press(key)` progress for content lanes: lift −2px, press 0.98, 120ms.
3. Drag/resize: glass, shadow and content update in the same composition commit. No intermediate frame shows them apart.
4. Open time: surfaces stay created and pre-rendered while hidden. The hotkey only shows them and commits. Measure from `WM_HOTKEY` to the first frame-stable commit.

## Done when
- [ ] Unit tests: easing endpoints, speed scaling/speed 0, the timer stops when idle
- [ ] A logged timing harness shows hotkey→drawn under 300ms (median of 10) on your machine without display changes
- [ ] Idle CPU still under 1% with no animation running
- [ ] `python -m unittest discover -s tests` passes. Report what QA must verify visually (drag a widget, toggle the hotkey 10×)
