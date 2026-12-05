# GlassDesk QA

Commit `a2748dc9b689140edc97f33fadfc6f185250c91d`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 12/44 required sets pass all three detail checks. 51/52 dock/Search icons pass fringe, 51 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | **PASS** | 4/4 pairs with type 2 and ≥2 RGB shift. 100 [2, 2], 5.70 RGB; 150 [2, 2], 6.77 RGB; 175 [2, 2], 6.23 RGB; app2x-win100 [2, 2], 5.90 RGB. |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 9/11, typography 11/11. [Readings](summary.json) |
| 5 | Design corner radii | **PASS** | 24/24 surface/scale groups within 1 DIP, 101 fitted arcs, max error 0.0 DIP. |
| 6 | Real, crisp icons | **FAIL** | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 241/1004 draws pass fringe and sharpness. |
| 7 | 120–180 ms motion without stutter | **FAIL** | 0/4 checks pass. hover 0 samples; press 0 samples; open 0 samples; close 0 samples. [Readings](summary.json) |
| 8 | Widget drag and resize without drift | **PASS** | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 36 frames, 11 raster boxes, 0.0 px scene / 1 px raster max error. [Readings](summary.json) |
| 9 | Modern Settings across scales | **PASS** | 4/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. [Captures](settings/) |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.219% of 16 logical CPUs, 145.1 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **PASS** | 284.9 ms median of 10 warm WM_HOTKEY opens. 1349.7 ms cold startup. [Readings](summary.json) |
| 12 | Passing unit tests and 30-minute stable soak | **PASS** | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib -0.098/min, gdi +0.246/min, user +0.053/min, threads -0.181/min, windows +0.003/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | **FAIL** | 2/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 0 samples; reset 12/12 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. [Readings](summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. [Frames](widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **PASS** | 7/7 widgets pass hover controls, hide, tray and dock restore. Passes: clock, date, calendar, battery, performance, network, music. [Frames](widgets/) |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

### C4 flat-fixture depth

| Surface | Border alpha top / bottom | Sheen alpha start / end | Shadow luma 2 / 24 DIP | First ink DIP | Type |
|---|---|---|---|---:|---|
| dock | 0.183 / 0.038 | 0.057 / 0.001 | 49.00 / 4.00 | 3.0 | PASS |
| island-compact | 0.182 / 0.038 | 0.058 / -0.002 | 49.00 / 4.00 | 16.0 | PASS |
| island-expanded | 0.182 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 16.0 | PASS |
| clock | 0.180 / 0.038 | 0.057 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| date | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| calendar | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 3.00 | 17.0 | PASS |
| battery | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
| performance | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 16.0 | PASS |
| network | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
| music | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 15.0 | PASS |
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
| settings | 8 | 8.00–8.00 / 8 (51/51 arcs) | 8.00–8.00 / 8 (28/28 arcs) |
| search | 20 | 20.00 / 20 | 20.00 / 20 |

### Compact island at Windows 100%

Fixture artwork recorded in 2/2 captures. See [light](captures/100-light-island-compact.png) and [dark](captures/100-dark-island-compact.png) captures.

| Fixture | Stripe tiles | Stripe gain |
|---|---:|---:|
| light | 7 | -0.0044 |
| dark | 7 | +0.0001 |

Broad wallpaper transmission 43.9%.

## Capture and runtime issues

- Motion probe: Ctrl+Alt+G is already registered
- taskbar probe: An existing GlassDesk taskbar lease is active on the host
