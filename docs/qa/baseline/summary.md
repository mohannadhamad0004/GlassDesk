# GlassDesk QA

Commit `0cf10e7aafd9875a47fe10d86f641934db806207`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **FAIL** | 14/16 mandatory verified crop sets, 8/8 physical 175% companions. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 16/44 required sets pass all three detail checks. |
| 3 | Wallpaper transmission and blur on both fixtures | **FAIL** | 39/44 required surface/scale pairs show blur and transmission. |
| 4 | Depth recipe across all surfaces | **FAIL** | Gradient, sheen, shadow, contrast and padding require visual review. |
| 5 | Design corner radii | **FAIL** | 29 measurable smooth arcs. Radius and renderer review required. |
| 6 | Real, crisp icons | **FAIL** | Native sharpness probe available in criterion 2. Icon inventory requires visual review. |
| 7 | 120–180 ms motion without stutter | **FAIL** | Hover, press, open and close durations require a motion trace. |
| 8 | Widget drag and resize without drift | **FAIL** | Drag and resize require an interaction review. |
| 9 | Modern Settings across scales | **FAIL** | This build opens Settings with Tk and ttk. Its painted bounds did not double during the 2× app-rendering pass. |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.200% of 16 logical CPUs, 243.1 MiB total working set over 20.1 s. |
| 11 | Hotkey open time under 300 ms | **FAIL** | 715.6 ms to a compositor-flushed, stable frame. |
| 12 | Passing unit tests and 30-minute stable soak | **FAIL** | Unit test exit 0. Soak samples 132, clean 30-minute soak no. Slopes rss_mib +0.081/min, gdi +1.813/min, user +0.014/min, threads -0.376/min, windows +0.114/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | **FAIL** | Safe mode, taskbar shortcut and reset require a dedicated recovery review. |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

## Capture and runtime issues

- The app exited during the soak with 0xC0000409. The Python runtime reports PyEval_RestoreThread called without the GIL. [Full crash log](crash/0cf10e7-stderr.txt)

## Run notes

- The overlay matrix and Settings recapture use the same integration revision. The Tk window was pinned above the reference fixture during its recapture.
- The 243.1 MiB working set covers the app process tree with the dock, island and seven widgets visible. CPU was measured using Windows job accounting.
- The soak recorded 132 samples through 21 minutes and 50 seconds. No sustained resource trend crossed the configured thresholds before the crash, and there were zero orphaned top-level windows. [Ten-second samples](logs/soak-samples.jsonl)
- The earlier pre-core integration commit `34b8280` hit the same Python 3.14.7 GIL error within its first minute. [Full crash log](crash/34b8280-stderr.txt)
