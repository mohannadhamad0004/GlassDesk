# TEST-1: Stabilise the remaining flaky tests (criterion 12: "all automated tests pass")

**Model:** gpt-6.2-sol, Medium. **Time box:** 45m (done by 11:15). **Branch:** `agent/test-stable`.

## Evidence
Under load (QA driving the display, workers on private desktops), the full suite intermittently fails in:
1. `tests/test_v07.py::IndependentPanelTests::test_panel_hide_and_restore` (legacy v0.7 Tk panel; failed 1 of 2 runs on 0c4f0dd)
2. Three Qt tests that assert empty stderr and fail on `QObject::disconnect` / `PinManager.qml` incubation warnings (BUG-7 saw this 0/3 green on 0c4f0dd–43c4311)

## Owns
`tests/test_v07.py`, `tests/test_v06.py` (`test_on_demand_layout` only; added 10:45), `tests/test_settings_qt*.py` (the stderr assertions only), `src/settings_qt/qml/PinManager.qml` and `src/settings_qt/**` **only** if a real warning source needs fixing (SET-7 is concurrently in `src/settings_qt/windows.py`/`__main__.py`: do not touch those two files)

## Do
1. `test_panel_hide_and_restore`: remove the wall-clock/focus dependency (step Tk callbacks explicitly, as BUG-3 did for `test_v04`).
2. Qt stderr: find out which test triggers the `QObject::disconnect` and incubation warnings. Fix the QML (asynchronous `Loader`/`incubateObject` lifetime, or disconnect only connected signals). If a warning is benign and comes from Qt itself, filter that exact message in the assertion, with a comment. Never blanket-ignore stderr.
3. Run the full suite **5×** while loading the machine (a parallel `python -m unittest` run).

## Done when
- [ ] Root cause per test in the report. 5/5 full suites green under load
- [ ] Before done: merge the latest `agent/integration`, commit, `python tools/premerge_scope.py agent/test-stable tasks/queue/TEST-1-stable-suite.md`

