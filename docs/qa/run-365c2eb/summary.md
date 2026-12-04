# GlassDesk QA

Commit `365c2eb7d75c16794861b41aa51bc845185f73fc`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 24/44 required sets pass all three detail checks. 31/52 dock/search icons pass the fringe probe. |
| 3 | Wallpaper transmission and blur on both fixtures | **FAIL** | 39/44 required surface/scale pairs show blur and transmission. |
| 4 | Depth recipe across all surfaces | **FAIL** | Gradient, sheen, shadow, contrast and padding require visual review. |
| 5 | Design corner radii | **FAIL** | 30 measurable smooth arcs. Radius and renderer review required. |
| 6 | Real, crisp icons | **FAIL** | Native sharpness probe available in criterion 2. Icon inventory requires visual review. |
| 7 | 120–180 ms motion without stutter | **FAIL** | Hover, press, open and close durations require a motion trace. |
| 8 | Widget drag and resize without drift | **FAIL** | Drag and resize require an interaction review. |
| 9 | Modern Settings across scales | **FAIL** | Settings interaction and toolkit review required. |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.219% of 16 logical CPUs, 247.0 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **FAIL** | 743.3 ms to a compositor-flushed, stable frame. |
| 12 | Passing unit tests and 30-minute stable soak | **FAIL** | Unit test exit 0. Soak samples 0, clean 30-minute soak no. |
| 13 | Safe mode, taskbar restore and appearance reset | **FAIL** | Safe mode, taskbar shortcut and reset require a dedicated recovery review. |
| 14 | Direct widget drag, position persistence and optional snapping | **FAIL** | Clock positions before drag [840, 460], after release [840, 460], after restart [840, 460]. Saved drag position False. Snap enabled None, observed None. [Frames](widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **FAIL** | Clock hover hide False, lock False. Context menu Hide Clock, Unlock widgets, GlassDesk Settings. Hide True, tray restore False, dock restore False. [Hover frame](widgets/clock-hover.png) |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

## Capture and runtime issues

- 100/light/island-expanded: [WinError 1400] Invalid window handle.
- 100/light/search: app exited with 3221226505 (see 100-light-dock.txt)
- 175/dark/island-expanded: [WinError 1400] Invalid window handle.
- 175/dark/search: app exited with 3221226505 (see 175-dark-dock.txt)
- Retry: 100/dark/search: [Errno 13] Permission denied: 'C:\\Users\\mohan\\AppData\\Local\\Temp\\glassdesk-l4-retries-74znuj8e\\100-dark-dock.geometry.json'
