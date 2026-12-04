# GlassDesk QA

Commit `12d9d5482985a21ccb01a3e328486046dfb52160`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 10/44 required sets pass all three detail checks. 52/52 dock/Search icons pass fringe, 52 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | **FAIL** | 0/4 pairs with type 2 and ≥2 RGB shift. 100 [2, 2], 0.00 RGB; 150 [2, 2], 0.00 RGB; 175 [2, 2], 0.00 RGB; app2x-win100 [2, 2], 0.00 RGB. |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 10/11, typography 11/11. [Readings](summary.json) |
| 5 | Design corner radii | **FAIL** | 23/24 surface/scale groups within 1 DIP, 102 fitted arcs, max error 4.0 DIP. |
| 6 | Real, crisp icons | **FAIL** | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 247/983 draws pass fringe and sharpness. |
| 7 | 120–180 ms motion without stutter | **PASS** | 4/4 checks pass. hover 111.1 ms measured, 152.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps; press 104.1 ms measured, 142.7 ms estimated full duration, 0 stutter gaps, 1 unverified gaps; open 138.8 ms measured, 190.3 ms estimated full duration, 0 stutter gaps, 3 unverified gaps; close 124.9 ms measured, 171.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps. [Readings](summary.json) |
| 8 | Widget drag and resize without drift | **PASS** | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 34 frames, 13 raster boxes, 0.0 px scene / 1 px raster max error. [Readings](summary.json) |
| 9 | Modern Settings across scales | **PASS** | 4/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. [Captures](settings/) |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.200% of 16 logical CPUs, 150.7 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **FAIL** | 411.8 ms median of 10 warm WM_HOTKEY opens. 1393.7 ms cold startup. [Readings](summary.json) |
| 12 | Passing unit tests and 30-minute stable soak | **PASS** | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib +0.294/min, gdi +0.134/min, user +0.021/min, threads -0.195/min, windows +0.003/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | **PASS** | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 12/12 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. [Readings](summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. [Frames](widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **PASS** | 7/7 widgets pass hover controls, hide, tray and dock restore. Passes: clock, date, calendar, battery, performance, network, music. [Frames](widgets/) |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

### C4 flat-fixture depth

| Surface | Border alpha top / bottom | Sheen alpha start / end | Shadow luma 2 / 24 DIP | First ink DIP | Type |
|---|---|---|---|---:|---|
| dock | 0.183 / 0.038 | 0.057 / 0.001 | 49.00 / 4.00 | 8.0 | PASS |
| island-compact | 0.182 / 0.038 | 0.058 / -0.002 | 49.00 / 4.00 | 16.0 | PASS |
| island-expanded | 0.182 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 16.0 | PASS |
| clock | 0.180 / 0.038 | 0.057 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| date | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| calendar | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 3.00 | 17.0 | PASS |
| battery | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
| performance | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 16.0 | PASS |
| network | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
| music | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
| search | 0.175 / 0.038 | 0.056 / 0.000 | 49.00 / 4.00 | 16.0 | PASS |

### C5 fitted radii

| Surface | Expected DIP | 100% fit / requested DIP | 2× fit / requested DIP |
|---|---:|---:|---:|
| dock | 22 | 22.00 / 22 | 22.00 / 22 |
| island-compact | 18 | 18.00 / 18 | 18.00 / 18 |
| island-expanded | 18 | 18.00 / 18 | 18.00 / 18 |
| clock | 20 | 20.00 / 20 | 20.00 / 20 |
| date | 20 | 20.00 / 20 | 20.00 / 20 |
| calendar | 20 | 20.00 / 20 | 20.00 / 20 |
| battery | 20 | 20.00 / 20 | 20.00 / 20 |
| performance | 20 | 20.00 / 20 | 20.00 / 20 |
| network | 20 | 20.00 / 20 | 20.00 / 20 |
| music | 20 | 20.00 / 20 | 20.00 / 20 |
| settings | 8 | 8.00–8.00 / 8 (45/45 arcs) | 4.00–8.00 / 8 (35/35 arcs) |
| search | 20 | 20.00 / 20 | 20.00 / 20 |

### Compact island at Windows 100%

Fixture artwork recorded in 2/2 captures. See [light](captures/100-light-island-compact.png) and [dark](captures/100-dark-island-compact.png) captures.

| Fixture | Stripe tiles | Stripe gain |
|---|---:|---:|
| light | 7 | -0.0044 |
| dark | 7 | +0.0001 |

Broad wallpaper transmission 43.9%.
