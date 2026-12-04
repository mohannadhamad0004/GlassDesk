# GlassDesk QA

Commit `ede79868a06e6beac3765d5a42447d60cf51837c`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 21/44 required sets pass all three detail checks. 48/52 dock/Search icons pass fringe, 51 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | **FAIL** | 0/4 pairs with type 2 and ≥2 RGB shift. 100 [2, 2], 0.00 RGB; 150 [2, 2], 0.00 RGB; 175 [2, 2], 0.00 RGB; app2x-win100 [2, 2], 0.00 RGB. |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 0/11, typography 11/11. [Readings](summary.json) |
| 5 | Design corner radii | **FAIL** | 7/22 surface/scale groups within 1 DIP, 50 fitted arcs, max error 6.47 DIP. |
| 6 | Real, crisp icons | **FAIL** | 48/48 runtime inventories, 20/20 additional Settings pages, 0 stand-ins, 167/443 draws pass fringe and sharpness. |
| 7 | 120–180 ms motion without stutter | **FAIL** | 2/4 checks pass. hover 97.3 ms, 13.9 ms max gap, 0 stutter gaps; press 104.1 ms, 20.6 ms max gap, 1 stutter gaps; open 138.7 ms, 13.9 ms max gap, 0 stutter gaps; close 139.0 ms, 14.0 ms max gap, 0 stutter gaps. [Readings](summary.json) |
| 8 | Widget drag and resize without drift | **FAIL** | 0/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 2 px raster max error; resize 36 frames, 11 raster boxes, 0.0 px scene / 3 px raster max error. [Readings](summary.json) |
| 9 | Modern Settings across scales | **FAIL** | Settings interaction and toolkit review required. |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.146% of 16 logical CPUs, 151.3 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **FAIL** | 301.9 ms to a compositor-flushed, stable frame. |
| 12 | Passing unit tests and 30-minute stable soak | **FAIL** | Unit test exit 0. Soak samples 0, clean 30-minute soak no. |
| 13 | Safe mode, taskbar restore and appearance reset | **PASS** | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 12/12 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. [Readings](summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | Clock positions before drag [840, 460], after release [957, 526], after restart [957, 526]. Saved drag position True. Snap enabled True, observed True. [Frames](widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **FAIL** | Clock hover hide False, lock False. Context menu Hide Clock, Lock position, GlassDesk Settings. Hide True, tray restore False, dock restore False. [Hover frame](widgets/clock-hover.png) |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

### C4 flat-fixture depth

| Surface | Border alpha top / bottom | Sheen alpha start / end | Shadow luma 2 / 24 DIP | First ink DIP | Type |
|---|---|---|---|---:|---|
| dock | 0.183 / 0.038 | 0.057 / 0.001 | 49.00 / 4.00 | 8.0 | PASS |
| island-compact | 0.182 / 0.038 | 0.059 / -0.004 | 49.00 / 4.00 | 4.0 | PASS |
| island-expanded | 0.182 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 15.0 | PASS |
| clock | 0.180 / 0.038 | 0.057 / -0.001 | 49.00 / 3.00 | 6.0 | PASS |
| date | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 6.0 | PASS |
| calendar | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 3.00 | 6.0 | PASS |
| battery | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 6.0 | PASS |
| performance | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 6.0 | PASS |
| network | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 6.0 | PASS |
| music | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 6.0 | PASS |
| search | 0.175 / 0.038 | 0.056 / 0.000 | 49.00 / 4.00 | 15.0 | PASS |

### C5 fitted radii

| Surface | Expected DIP | 100% DIP | 2× DIP |
|---|---:|---:|---:|
| dock | 22 | 24.14 | 24.42 |
| island-compact | 18 | 20.03 | 20.35 |
| island-expanded | 18 | 20.52 | 20.61 |
| clock | 20 | 22.22 | 19.68 |
| date | 20 | 22.19 | 19.65 |
| calendar | 20 | 22.29 | 19.79 |
| battery | 20 | 22.19 | 19.65 |
| performance | 20 | 22.23 | 19.72 |
| network | 20 | 22.19 | 19.65 |
| music | 20 | 22.23 | 19.72 |
| settings | 8 | 8.14–8.16 (8/46 arcs) | 7.19–14.47 (22/28 arcs) |

### Compact island at Windows 100%

Fixture artwork recorded in 2/2 captures. See [light](captures/100-light-island-compact.png) and [dark](captures/100-dark-island-compact.png) captures.

| Fixture | Stripe tiles | Stripe gain |
|---|---:|---:|
| light | 3 | +0.0017 |
| dark | 3 | -0.0001 |

Broad wallpaper transmission 43.9%.

## Related stability evidence

The visible 30-minute attempt on `6ffe739` ended after its 60.0-second sample. [Crash and samples](../run-6ffe739/summary.md). The intermediate `dbe7a12` performance process also recorded a fatal Python thread-state error. [Benchmark trace](logs/dbe7a12-benchmark-crash.txt)
