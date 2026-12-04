# BUG-1 · Native callbacks and the Tk event loop

Branch `agent/bug-gil-crash`, implementation `f3b81e129750247a6cf25f67cad6de3413c573ea`. Tested on Windows build 26300, 64-bit CPython 3.14.7 and Tcl 9.0.4.

## Reproduction and cause

QA recorded a fatal `PyEval_RestoreThread` with a null Python thread state on `34b8280` and `0cf10e7`. Windows reported exit `0xC0000409`. The main thread was in Tk's mainloop and six shell workers were alive. The last QA samples were at 40 and 1,310 seconds respectively. The original logs are in `docs/qa/baseline/crash/` at QA commit `839e7fc`.

A minimal local reproducer used one withdrawn Tk root and a hidden GlassDesk surface, with zero shell workers. Posting a private window message caused the surface's Python WNDPROC to run on the main thread. It called `root.after(0, root.quit)` and returned. Tk then aborted while dispatching the timer. The full v11 harness reproduced the same fatal message on untouched application code from `91d1f09`, in under four seconds, with all six workers present. The local Python console process exited with code 3.

```text
Fatal Python error: PyEval_RestoreThread ... (the current Python thread state is NULL)
Python runtime state: initialized
Current thread:
  C:\Python314\Lib\tkinter\__init__.py, line 1625 in mainloop
  tests/test_threading.py, in exercise
```

Two application call paths were observed while processing posted native window messages.

```text
WM_MOUSEMOVE → Dock.event → set_motion → animate → Tk.after
WM_PAINT → Dock.paint → request_icon → Worker.submit → Tk.after
```

Tk was already dispatching a Windows message when the ctypes callback evaluated a second Tcl command. On CPython 3.14.7, leaving that nested command can clear the thread state that the next Tcl-to-Python callback restores. The zero-worker repro isolates that re-entry. Delivery timing explains why an otherwise identical hover can survive. [CPython 3.14.7 thread-state macros](https://github.com/python/cpython/blob/v3.14.7/Modules/_tkinter.c#L302-L326)

## Fix and regression coverage

The dock, calendar and music input handlers update their pointer state and queue the first animation frame on the existing UI action queue. Tk starts the frame timer, and the start checks prevent duplicate timers. All six workers submit jobs and publish completions using Python queues. The existing Tk event pump delivers each completion and reports callback errors without stranding later actions. The fix uses the original Python runtime.

- `ThreadingTests.test_posted_dock_hover_returns_safely_to_tk` runs a real v11 desktop in a child process, posts mouse messages to the dock and calendar, and checks for Tk access inside native dispatch or from a worker thread.
- The calendar and music unit tests verify that input queues frame startup and that two startup requests arm one timer. `test_callback_failure_allows_next_ui_action_to_run` covers the shared callback queue.
- `python -m unittest discover -s tests` passed all 108 tests in 15.397 seconds. The test process used a private desktop.

## Off-screen soak

`python -X faulthandler tests/test_threading.py --soak 430` ran the v11 desktop configuration using real Win32 surfaces, all seven widgets and a temporary profile. The GUI thread attached to a private desktop that was never switched to the screen. The test disabled tray integration, global shortcuts and the Win-key hook. It alternated posted hovers every 250 ms, reopened search and queried its native edit control every 30 seconds, and ran the media and index helpers. The process-level counters below cover GlassDesk. Helper-process RAM is outside these figures.

The process exited cleanly after 430.0 seconds, 1,673 dock hovers and 1,673 calendar hovers. Both tracked PowerShell helper processes had exited when checked by PID and creation time. Delivered jobs totaled 74 dock icons, 15 catalog reads, 15 index queries, 16 search icons, 388 media reads and 388 telemetry samples.

The five-minute measurement window began at 130.0 s after a two-minute warm-up. Observed ranges were 759–774 handles, 166.24–278 MiB working set and 131.03–245.01 MiB private bytes. Least-squares trends over all samples in that window were -1.96 handles/min, +5.09 MiB/min working set and +5.07 MiB/min private bytes.

| Elapsed (s) | Process handles | Working set (MiB) | Private bytes (MiB) |
| ---: | ---: | ---: | ---: |
| 10.0 | 778 | 188.98 | 159.49 |
| 40.0 | 779 | 229.07 | 204.51 |
| 70.0 | 770 | 154.05 | 119.14 |
| 100.0 | 779 | 241.29 | 207.73 |
| 130.0 | 774 | 168.98 | 134.03 |
| 160.0 | 768 | 202.96 | 168.41 |
| 190.0 | 766 | 203.45 | 168.54 |
| 220.0 | 767 | 177.46 | 142.39 |
| 250.0 | 763 | 166.24 | 131.03 |
| 280.1 | 763 | 170.85 | 135.36 |
| 310.1 | 763 | 174.32 | 138.69 |
| 340.1 | 759 | 167.76 | 131.94 |
| 370.1 | 759 | 171.39 | 135.50 |
| 400.1 | 769 | 278.00 | 245.01 |
| 430.0 | 759 | 186.41 | 150.96 |

## Independent repeat with one-second resource sampling

The first run's 400-second working-set spike had fallen by 91.59 MiB at 430 seconds. A second 430-second run used the same committed harness and a separate psutil observer. The observer sampled the GlassDesk PID once per second. The table groups process ages 130 through 430 seconds into consecutive one-minute intervals and shows the median of each resource. Both the window and the aggregation were selected before the repeat finished.

| Process age (s) | Median handles | Median working set (MiB) | Median private bytes (MiB) |
| ---: | ---: | ---: | ---: |
| 130–190 | 749 | 164.67 | 129.58 |
| 190–250 | 759 | 190.58 | 155.49 |
| 250–310 | 752 | 169.88 | 134.61 |
| 310–370 | 750 | 174.36 | 138.79 |
| 370–430 | 756 | 193.66 | 158.15 |

Across 300 measurements, least-squares trends were +0.14 handles/min, +8.73 MiB/min working set and +8.70 MiB/min private bytes. The repeat reached 430.0 seconds and exited cleanly.

The orchestrator confirmed that QA was switching the physical display between 100%, 150% and 175% during these runs. The private desktop received those Windows broadcasts. The repeat completed 170 dock-icon jobs, and its RAM spikes coincided with batches of new icon jobs. These samples establish stable handle counts and crash-free worker delivery. They leave flat RAM under a fixed DPI unverified. The orchestrator assigned RAM retention and the fixed-scale control to BUG-4. [One-second process samples](repeat-samples.csv)

## Visible QA handoff

Repeat the 30-minute acceptance soak with the dock, island, all widgets and helpers. Exercise dock hover and press while icons load, calendar month chevrons, music transport hover and seek with an active session, and opening and dismissing search from its global hotkey. Verify responsive animations, worker updates, clean exit and orphan-window counts. This off-screen run establishes the BUG-1 duration gate. The longer visible QA gate remains open.
