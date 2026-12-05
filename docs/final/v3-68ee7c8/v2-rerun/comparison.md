# v2 regression comparison

Product `68ee7c8945a74df0ce3584b1ea2f1ae3d66ceac4`.

The historical v2 passing set includes D20 motion tolerance and the D26 dock depth exception. The first pass used the v2 observer's original Settings and menu assumptions. The targeted retest entered Advanced before probing Settings pages and reset, recognized the v3 Dock Settings hit key, and identified tray menus from their actual call path. Motion ran a second time under the same tolerance.

| v2 # | Criterion | Historic v2 | First run | Final reading | Evidence |
|---|---|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | PASS | PASS | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 60/60 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | FAIL | FAIL | **FAIL** | 11/44 required sets pass all three detail checks. 57/60 dock/Search icons pass fringe, 52 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | PASS | PASS | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | PASS | FAIL | **FAIL** | 0/4 tested windows met type-2 and ≥2 RGB shift. 100: 1.00 RGB, 150: 1.00 RGB, 175: 1.00 RGB, app2x-win100: 1.00 RGB. Targeted retest. |
| 4 | Depth recipe across all surfaces | PASS | FAIL | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 10/11, typography 7/11. D26 covers the dock padding exception. Typography still failed for compact Island, expanded Island, Calendar and Performance. |
| 5 | Design corner radii | PASS | FAIL | **PASS** | 24/24 surface/scale groups within 1 DIP, 98 fitted arcs, max error 0.0 DIP. Targeted retest. |
| 6 | Real, crisp icons | FAIL | FAIL | **FAIL** | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 253/974 draws pass fringe and sharpness. Targeted retest. |
| 7 | 120–180 ms motion without stutter | PASS | FAIL | **FAIL** | 3/4 checks pass. hover 118.0 ms measured, 161.8 ms estimated full duration, 0 stutter gaps, 1 unverified gaps; press 118.0 ms measured, 161.8 ms estimated full duration, 0 stutter gaps, 3 unverified gaps; open 152.7 ms measured, 209.3 ms estimated full duration, 0 stutter gaps, 6 unverified gaps; close 138.8 ms measured, 190.3 ms estimated full duration, 0 stutter gaps, 4 unverified gaps. Targeted retest. |
| 8 | Widget drag and resize without drift | PASS | PASS | **PASS** | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 36 frames, 13 raster boxes, 0.0 px scene / 1 px raster max error. |
| 9 | Modern Settings across scales | PASS | PASS | **FAIL** | 3/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. Targeted retest. |
| 10 | Idle CPU under 1%, with working set reported | PASS | PASS | **PASS** | 0.219% of 16 logical CPUs, 165.2 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | PASS | PASS | **PASS** | 297.2 ms median of 10 warm WM_HOTKEY opens. 1450.4 ms cold startup. |
| 12 | Passing unit tests and 30-minute stable soak | PASS | FAIL | **FAIL** | Unit test exit 0. Soak samples 181, clean 30-minute soak no. Slopes rss_mib +1.777/min, gdi +0.125/min, user +0.069/min, threads -0.190/min, windows +0.003/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | PASS | FAIL | **PASS** | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 14/14 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. The isolated alternate chord and the launcher both restored the taskbar. Targeted retest. |
| 14 | Direct widget drag, position persistence and optional snapping | PASS | PASS | **PASS** | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. Targeted retest. |
| 15 | Widget hover controls, context menu and tray/dock restore | PASS | FAIL | **FAIL** | 6/7 widgets pass hover controls, hide, tray and dock restore. Passes: date, calendar, battery, performance, network, music. Targeted retest. |

**8/14 historical passes retained.** Regressions: 3b, 4, 7, 9, 12, 15.

[First gate](summary.md) · [First raw readings](summary.json) · [Targeted raw readings](../v2-targeted-retest/summary.json) · [Pinned suite](logs/unittest.txt)
