# TEST-v3: Make the display-sensitive tests deterministic (criterion 11 "all tests pass")

**Time box:** 45m. **Branch:** `agent/v3-test-stable`.

## Evidence (`docs/run-log.md` v3 Conflicts & scope)
These fail intermittently **only while QA drives the real display** (foreground changes, DPI/scale switches) and pass in isolation:
1. `tests/test_settings_titlebar.py::test_native_caption_hit_rects_and_actions_at_each_scale` (all 4 scales, 2 merges at 16:06)
2. `tests/test_dock_items.py::test_decorator_badges_and_running_dots_are_painted` (pixel check)
3. `tests/test_settings_qt_labels.py::test_every_choice_caption_and_profile_value`

## Owns
`tests/test_settings_titlebar.py`, `tests/test_dock_items.py`, `tests/test_settings_qt_labels.py` (test code only; ask before touching product code)

## Do
Find the environmental dependency in each (foreground window, the system DPI read during the test, a real HWND on the interactive desktop, timing). Isolate them: create the HWNDs on a private desktop (as the BUG-1 harness does) or pass explicit DPI/scale, wait on events instead of time, and don't rely on foreground state. Keep every assertion.

## Done when
- [ ] Root cause per test in the report. Each test passes 50/50 while a parallel loop flips the foreground window and the process DPI awareness context
- [ ] The full suite passes 3/3 under that load
- [ ] `tasks/v3/README.md` §6
