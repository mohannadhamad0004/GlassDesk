# I1-P4: a repeated level key updates the visible bar within 150 ms (C5 last case)

**Time box:** 1h. **Branch:** `agent/v3-i1-p4`. Read `tasks/v3/README.md` first.

## Finding (QA-D on a720d35, `docs/final/v3-a720d35/levels/README.md` + `levels-events/result.json`, `levels-mid/result.json` on branch `agent/v3-qa-d`)
The primary C5 matrix passes 30/30 (mid-morph 96.5-133.4 ms); the hide, the bar accuracy and WMI pass. The **size-aware same-direction follow-up fails**: two quick volume-up presses (78 -> 80 -> 82%), with the **second** press's visible response at **83.3 / 170.8 / 173.0 ms**. The callback diagnostic, late trial: the 2nd key reached the UI at **2.1 ms**, the 82% endpoint update at **3.9 ms**, but the **first paint with >= 81% fill came at 130.5 ms**. Another trial: the 2nd key reached the UI only at **117.0 ms** (the UI thread was busy), then painted at 117.9 ms. So the lag is (a) the bar repaint/animation after a level change while the panel is already visible at full size (unchanged bounds -> invalidate only -> WM_PAINT delivery; or a bar easing that reaches the new value late), and (b) the UI thread being blocked around morph/settle work.

## Owns
`src/island_panels/levels.py`, `src/system_levels.py`, `src/island_host.py` (only the content-paint submission and the UI-thread work during a morph/settle), `tests/test_levels_onset.py`, `tests/test_island_host.py`. Evidence: `docs/evidence/I1-P4/**`. No other builder is running.

## Do
1. Reproduce the two-press same-direction case on a private desktop and trace key -> UI -> level update -> paint submitted -> composed frame.
2. On a level key while the levels panel is visible: set the bar to the predicted level (current +- the Windows step) and **submit the paint on the same tick** (as ISL-M did for the morph's first frame), then correct to the endpoint value when the callback arrives. Any bar easing <= 50 ms, and the first frame already shows >= 50% of the change.
3. Make sure key handling is not queued behind morph/settle work (no synchronous waits on the UI thread; process input before the next frame's work).
4. Keep: the 30-press onsets, the last-key 1.5 s hide, bar accuracy (final value = endpoint), ISL-M morph timing (120-180 ms), C6 pill/notch, the media panel.

## Done when
- [ ] Private trace: 30 two-press same-direction trials (at 0/20/40% of an open morph and at full size), the second press's bar at the new level <= 60 ms; key-to-UI <= 20 ms; the 30-press primary matrix and hides unchanged. Tables in `docs/evidence/I1-P4/`
- [ ] Regression tests: a repeated key at full size submits a paint on the same tick with the predicted level; the callback corrects it without resetting the hide deadline
- [ ] Merge `agent/integration`, the full suite passes, `python tools/premerge_scope.py <branch> tasks/v3/I1-P4-bar-repaint.md --base agent/integration`. Local commits only
