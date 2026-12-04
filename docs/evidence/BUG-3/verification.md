# BUG-3 dock animation verification

## Root cause

The legacy test polled Tk's event loop for 300 ms after hover and again after leave. The dock schedules one frame at a time with Tk's `after(16, ...)`, and each callback moves magnification 28% of the remaining distance. The hover assertion needs at least four callbacks to exceed `1.3`. The polling deadline can expire before Tk delivers those callbacks.

The unmodified test passed 50 of 50 runs in fresh Python processes on branch base `9e5092c`. To reproduce the timing failure, a harness replaced only `test_v04.time.sleep` with a 350 ms sleep, leaving its monotonic clock and the dock code in use. The test failed on the first hover assertion with `AssertionError: 1 not greater than 1.3`.

## Fix

The test calls the dock's hover and leave handlers directly. For each phase it checks that the handler schedules a callback, then cancels each pending Tk timer and executes its frame immediately. A 20-frame limit catches failure to settle. The test retains its original hover, leave, running-indicator, and window-dispatch assertions.

## Acceptance checks

- [x] Root cause documented above and reproduced with a controlled event-loop stall.
- [x] Focused regression passed 200 consecutive runs in fresh Python 3.14.7 processes, using `python -m unittest test_v04.DockTests.test_animation_indicators_and_window_dispatch` with `PYTHONPATH=tests`.
- [x] Full suite passed five consecutive runs of `python -m unittest discover -s tests`, with 142 tests passing in each run.

## Display QA

No display check is required for this test-only change. Tk's live pointer-event delivery and animation cadence are outside the focused test's coverage.
