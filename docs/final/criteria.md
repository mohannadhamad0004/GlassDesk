# GlassDesk acceptance criteria

Pinned capture target `12d9d5482985a21ccb01a3e328486046dfb52160`.
D4 uses physical 175% plus 2× app raster at Windows 100% for the requested 200% coverage.

| # | Criterion | Status | Measurement and evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. [Screenshots and 400% crops](README.md#400-crops) |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 10/44 required sets pass all three detail checks. 52/52 dock/Search icons pass fringe, 52 with source alpha. D25 native parity: 19/44 icon crops and 33/44 text crops. The corner gate passed 34/44. [Per-element readings](sharpness.csv) |
| 3 | Wallpaper transmission and blur on both fixtures | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. [Blur and transmission readings](../qa/run-12d9d54/summary.json) |
| 3b | Settings Mica | **PASS** | 4/4 pairs meet the active type-2 and at least 2 RGB wallpaper shift checks on `529922f`. Active/inactive max-channel shift (RGB levels) 100 5.70/0.00, 150 6.77/0.00, 175 6.23/0.00, app2x-win100 5.90/0.00. [Retest measurements and captures](../qa/run-529922f/mica/README.md) |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 10/11, typography 11/11. The Dock at Windows 100% was the padding miss at 8.0 DIP against the 16 DIP GOAL gate. The Dock-specific DESIGN token is 8 DIP. [Flat-fixture measurements](../qa/run-12d9d54/summary.md#c4-flat-fixture-depth) |
| 5 | Design corner radii | **PASS** | 24/24 required surface/scale groups within 1 DIP, combining 22 passing overlay groups from `12d9d54` and 2 passing Settings groups from `c6c0727`. The four-scale Settings retest passed 24/24 page/scale checks and 176/176 live fits at 8.00 DIP against the 8.00 DIP request and token (0.00 DIP max error). Dock & Island passed 9/9 at app-2×, including all four cards. [Settings retest](../qa/run-c6c0727/c5/README.md) · [Overlay measurements](../qa/run-12d9d54/summary.md#c5-fitted-radii) |
| 6 | Real, crisp icons | **FAIL** | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 247/983 draws pass fringe and sharpness. D25 native sharpness parity passed 272/983 individual draws. [Per-draw readings](sharpness.csv) |
| 7 | 120–180 ms motion without stutter | **PASS** | 4/4 checks pass. hover 111.1 ms measured, 152.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps; press 104.1 ms measured, 142.7 ms estimated full duration, 0 stutter gaps, 1 unverified gaps; open 138.8 ms measured, 190.3 ms estimated full duration, 0 stutter gaps, 3 unverified gaps; close 124.9 ms measured, 171.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps. [Frame captures and traces](../qa/run-12d9d54/review/) |
| 8 | Widget drag and resize without drift | **PASS** | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 34 frames, 13 raster boxes, 0.0 px scene / 1 px raster max error. [Drag and resize traces](../qa/run-12d9d54/review/) |
| 9 | Modern Settings across scales | **PASS** | 4/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. [Settings captures](../qa/run-12d9d54/settings/) |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.200% of 16 logical CPUs, 150.7 MiB total working set over 20.0 s. [Per-process working set](performance.md) |
| 11 | Hotkey open time under 300 ms | **PASS** | 274.7 ms median of ten warm opens on `529922f` after TEST-1 completed. 411.8 ms corrected and 286.4 ms initial medians on `12d9d548` during TEST-1 load. [All ten samples and cold start](performance.md) |
| 12 | Passing unit tests and 30-minute stable soak | **PASS** | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib +0.294/min, gdi +0.134/min, user +0.021/min, threads -0.195/min, windows +0.003/min. Orphaned windows 0. Merged integration `40aa46c` suite passed 247 tests in 81.934 s. [Merged suite log](../qa/run-12d9d54/logs/final-unittest-40aa46c.txt). [30-minute visible soak](../qa/run-12d9d54/soak/README.md) |
| 13 | Safe mode, taskbar restore and appearance reset | **PASS** | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 12/12 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. [Recovery probes](../qa/run-12d9d54/summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. [Before, after and restart captures](../qa/run-12d9d54/widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **PASS** | 7/7 widgets on `5b40f98`. The pointer entered the top-right Hide hit box and waited 350 ms. The probe verified the context menu, clicked the hover Hide button, and tested tray and Dock Show widget restore. [Per-widget reasons and captures](../qa/run-5b40f98/c15/README.md) |

## Baseline Settings Mica readings

The [529922f retest](../qa/run-529922f/mica/README.md) supersedes this baseline for C3b.

| Scale | Fixture | Active RGB | Inactive RGB | Active / inactive verified | Active / inactive capture |
|---|---|---|---|---|---|
| 100 | light | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/100-light-settings.png) ? [Inactive](../qa/run-12d9d54/settings/100-light-settings-inactive.png) |
| 100 | dark | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/100-dark-settings.png) ? [Inactive](../qa/run-12d9d54/settings/100-dark-settings-inactive.png) |
| 150 | light | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/150-light-settings.png) ? [Inactive](../qa/run-12d9d54/settings/150-light-settings-inactive.png) |
| 150 | dark | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/150-dark-settings.png) ? [Inactive](../qa/run-12d9d54/settings/150-dark-settings-inactive.png) |
| 175 | light | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/175-light-settings.png) ? [Inactive](../qa/run-12d9d54/settings/175-light-settings-inactive.png) |
| 175 | dark | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/175-dark-settings.png) ? [Inactive](../qa/run-12d9d54/settings/175-dark-settings-inactive.png) |
| app2x-win100 | light | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/app2x-win100-light-settings.png) ? [Inactive](../qa/run-12d9d54/settings/app2x-win100-light-settings-inactive.png) |
| app2x-win100 | dark | 32.00, 32.00, 32.00 | 32.00, 32.00, 32.00 | True / True | [Active](../qa/run-12d9d54/captures/app2x-win100-dark-settings.png) ? [Inactive](../qa/run-12d9d54/settings/app2x-win100-dark-settings-inactive.png) |

## Widget interaction readings

| Widget | Before | After drag | After restart | Snap | Hide / lock controls | Hide / tray / Dock restore |
|---|---|---|---|---|---|---|
| Clock | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Date | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Calendar | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Battery | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Performance | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Network | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |
| Music | 840, 460 | 957, 526 | 957, 526 | 0, 526 | True / True | True / True / True |

## Measurement notes

- D25 requires the sample to match or beat its native reference on the same detector at the same pixel size. The CSV records the sample and native edge counts, normalized edge gradients and rise widths, plus a separate native-parity verdict. The gradient may be at most 0.03 below the reference and the 10?90% rise width at most 0.15 px wider. The references are Windows Rich Edit for text, native system font glyphs, and Windows Shell artwork composited at the measured size.
- C5 fits the live rounded geometry and checks both the token and the radius requested by the renderer. Settings reads visible QML control geometry.
- C7 uses the estimated full duration against 103.3–196.7 ms. The measured display refresh determines confirmed stutter. A gap with a missing capture is recorded as unverified.
- C8 projects the Clock card, face, texture and both casters into screen coordinates. The raster outline uses the card tint to exclude neutral shadow pixels.
- C3 covers GlassDesk overlays. D17 assigns Settings its own active-Mica check.

Display restoration verified by the capture harness: **True**.
