# GlassDesk QA

Commit `f33c6e4cd29566712269b713a06b2e447a133e9f`.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 26/44 required sets pass all three detail checks. 52/52 dock/Search icons pass fringe, 52 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | **FAIL** | 43/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | **FAIL** | 0/4 pairs with type 2 and ≥2 RGB shift. 100 [2, 2], 0.00 RGB; 150 [2, 2], 0.00 RGB; 175 [2, 2], 0.00 RGB; app2x-win100 [2, 2], 0.00 RGB. |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 5/11, typography 11/11. [Readings](summary.json) |
| 5 | Design corner radii | **FAIL** | 7/22 surface/scale groups within 1 DIP, 51 fitted arcs, max error 6.47 DIP. |
| 6 | Real, crisp icons | **FAIL** | 48/48 runtime inventories, 20/20 additional Settings pages, 0 stand-ins, 209/478 draws pass fringe and sharpness. |
| 7 | 120–180 ms motion without stutter | **FAIL** | 1/4 checks pass. hover 111.1 ms measured, 152.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps; press 104.1 ms measured, 142.8 ms estimated full duration, 0 stutter gaps, 1 unverified gaps; open 138.8 ms measured, 190.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps; close 131.9 ms measured, 180.8 ms estimated full duration, 0 stutter gaps, 1 unverified gaps. [Readings](summary.json) |
| 8 | Widget drag and resize without drift | **FAIL** | 1/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 1 px raster max error; resize 36 frames, 13 raster boxes, 0.0 px scene / 2 px raster max error. [Readings](summary.json) |
| 9 | Modern Settings across scales | **PASS** | Qt Settings switch saved keyboard and pointer changes and showed a solid focus ring. The styled dropdown saved a keyboard selection at Windows 100/150/175% and the verified 2? Qt substitute. [Settings interaction evidence](settings/README.md). |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.195% of 16 logical CPUs, 153.9 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **FAIL** | 346.6 ms median of 10 warm WM_HOTKEY opens. 1771.2 ms cold startup. [Readings](summary.json) |
| 12 | Passing unit tests and 30-minute stable soak | **PASS** | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib +0.317/min, gdi +0.139/min, user +0.012/min, threads -0.186/min, windows +0.003/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | **PASS** | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 12/12 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. [Readings](summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | Clock positions before drag [840, 460], after release [957, 526], after restart [957, 526]. Saved drag position True. Snap enabled True, observed True. [Frames](widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **FAIL** | Clock hover hide True, lock True. Context menu Hide, Lock position, Size, Settings. Hide True, tray restore True, dock restore False. [Hover frame](widgets/clock-hover.png) |

Display restored and verified: **True**.

[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)

### C4 flat-fixture depth

| Surface | Border alpha top / bottom | Sheen alpha start / end | Shadow luma 2 / 24 DIP | First ink DIP | Type |
|---|---|---|---|---:|---|
| dock | 0.183 / 0.038 | 0.057 / 0.001 | 49.00 / 4.00 | 8.0 | PASS |
| island-compact | 0.182 / 0.038 | 0.059 / -0.004 | 49.00 / 4.00 | 4.0 | PASS |
| island-expanded | 0.182 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 15.0 | PASS |
| clock | 0.180 / 0.038 | 0.057 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| date | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 17.0 | PASS |
| calendar | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 3.00 | 17.0 | PASS |
| battery | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 15.0 | PASS |
| performance | 0.179 / 0.038 | 0.058 / -0.001 | 49.00 / 3.00 | 16.0 | PASS |
| network | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 15.0 | PASS |
| music | 0.179 / 0.038 | 0.058 / -0.000 | 49.00 / 4.00 | 16.0 | PASS |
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
| settings | 8 | 8.14–8.16 (8/40 arcs) | 7.19–14.47 (23/30 arcs) |

### Compact island at Windows 100%

Fixture artwork recorded in 2/2 captures. See [light](captures/100-light-island-compact.png) and [dark](captures/100-dark-island-compact.png) captures.

| Fixture | Stripe tiles | Stripe gain |
|---|---:|---:|
| light | 3 | +0.0017 |
| dark | 3 | -0.0001 |

Broad wallpaper transmission 43.9%.

[Visible soak report and raw evidence](soak/README.md) ? [Settings interaction evidence](settings/README.md)
