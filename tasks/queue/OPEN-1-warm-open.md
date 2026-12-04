# OPEN-1: Warm hotkey open under 300 ms visible (criterion 11) - PRIORITY

**Model:** gpt-6.2-astra, High (compositor timing). **Time box:** 1h. **Branch:** `agent/open-warm`.

## Evidence (`docs/qa/triage-d51078f.md` C11)
The warm visible median is **392.4 ms** (range 280–585) over 10 opens. The app's own handler→commit median is **243.1 ms**, so about 150 ms is spent **after** the compositor commit (surface repaints, texture uploads, periodic updates, the first-frame fade start) before the frame is stable. The QA warm protocol: the app is running and idle for 6s, the surfaces are closed and settled, then `WM_HOTKEY` is posted to the Recovery window and the clock stops at the first frame of a stable 80 ms sequence.

## Owns
`src/desktop_hotkeys.py`, `src/v08_native.py` (show/commit/animation path only), `src/desktop_core.py` (tick/periodic update scheduling only), `tests/test_open_warm.py` (new)

## Do
Instrument handler → commit → first presented frame (`DwmGetCompositionTimingInfo` / a frame-stable probe on a private desktop). Remove the post-commit work from the open path: no repaint or texture re-upload of retained surfaces on show, start the fade on the same commit, and defer any periodic/telemetry updates by ≥ 200 ms after an open. Keep the 180 ms open animation: "fully drawn" = the first stable frame, which for a fade means the animation has started from retained content.

## Done when
- [ ] A private-desktop measurement of the median of 10 warm opens, handler → first presented frame, **< 250 ms** (gives margin for QA's visible probe), with numbers in the report
- [ ] A regression test: no surface repaint/upload is triggered by show() for retained surfaces
- [ ] Idle CPU < 1%. Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/open-warm tasks/queue/OPEN-1-warm-open.md`
