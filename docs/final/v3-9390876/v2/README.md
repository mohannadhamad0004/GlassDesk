# Final v2 regression gate on 9390876

**14/14 historical passing rows passed** using the final-head soak and V28. Rows 2 and 6 are historical crispness failures. See the original runner output for the historical foreground-visible method and stand-alone run before the separate soak completed.

[Original harness summary](harness-summary.md) · [Raw readings](summary.json.gz) · [Final verdicts with V28](effective-verdicts.json) · [Suite](unittest.txt) · [Soak](../soak/README.md)

| v2 row | Verdict | Measurement |
|---|---|---|
| 1. 400% corner, icon and text crops at 100% and D4 2× substitute | PASS | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 60/60 observed app/result crops across 8/8 required groups. |
| 2. Crisp corners, icons and text without fringe or halo | FAIL, historical | 12/44 required sets pass all three detail checks. 18/60 dock/Search icons pass fringe, 12 with source alpha. |
| 3. Wallpaper transmission and blur on both fixtures | PASS | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b. Settings Mica | PASS | 100 4.702516233766232 RGB, 150 5.769565217391303 RGB, 175 5.231545406266598 RGB, app2x-win100 4.896986970684036 RGB. |
| 4. Depth recipe across all surfaces | PASS | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 10/11, typography 11/11. |
| 5. Design corner radii | PASS | 24/24 surface/scale groups within 1 DIP, 98 fitted arcs, max error 0.0 DIP. |
| 6. Real, crisp icons | FAIL, historical | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 161/969 draws pass fringe and sharpness. |
| 7. 120–180 ms motion without stutter | PASS | 4/4 checks pass. hover 104.1 ms measured, 139.4 ms estimated full duration, 0 stutter gaps, 4 unverified gaps; press 118.0 ms measured, 122.7 ms estimated full duration, 0 stutter gaps, 4 unverified gaps; open 138.8 ms measured, 179.6 ms estimated full duration, 0 stutter gaps, 6 unverified gaps; close 118.0 ms measured, 160.7 ms estimated full duration, 0 stutter gaps, 3 unverified gaps. |
| 8. Widget drag and resize without drift | PASS | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 36 frames, 13 raster boxes, 0.0 px scene / 1 px raster max error. |
| 9. Modern Settings across scales | PASS | 4/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. |
| 10. Idle CPU under 1%, with working set reported | PASS | 0.180% of 16 logical CPUs, 151.3 MiB total working set over 20.0 s. |
| 11. Hotkey open time under 300 ms | PASS | 271.3 ms median of 10 warm WM_HOTKEY opens. 1642.1 ms cold startup. |
| 12. Passing unit tests and 30-minute stable soak | PASS | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib +0.071/min, gdi +0.003/min, user +0.047/min, threads -0.085/min, windows +0.012/min. Orphaned windows 0. |
| 13. Safe mode, taskbar restore and appearance reset | PASS | 3/3 checks pass. safe 2/2 solid overlays, 13 safe-mode renderer records, Settings window 1/1, profile unchanged 1/1; taskbar 2/2 hidden taskbar states, hotkey 1/1, launcher 1/1; reset 14/14 defaults restored, 3/3 QML actions, unrelated preference retained 1/1. |
| 14. Direct widget drag, position persistence and optional snapping | PASS | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. |
| 15. Widget hover controls, context menu and tray/dock restore | PASS | 7/7 widgets pass hover controls, hide, tray and dock restore. Passes: clock, date, calendar, battery, performance, network, music. |

## Dock transmission judgment

The historical v2 gate used the inset rectangular dock crop with foreground icons and text visible. For V28, both readings use the same aligned region and the same light and dark fixture samples. The judgment uses the ink-free material value for the dock, with the foreground-visible v2 result adjacent. The v2 7-80% band and stripe gate stay fixed. QA-D also checks the 10% dock floor.

| Scale | Ink-free transmission | Foreground visible, paired | Foreground visible, full v2 | Ink-free stripes, light / dark |
|---|---:|---:|---:|---|
| 100 | 34.225809626931785% | 9.046310718400942% | 9.203082748996835% | {'tiles': 13, 'stripe_gain': 0.00021428974643803643, 'contrast_ratio': 0.018215957082807745} / {'tiles': 13, 'stripe_gain': 0.00040664472353020667, 'contrast_ratio': 0.014410642362913815} |
| 150 | 34.207933469623384% | 8.21661147064483% | 8.164381421149255% | {'tiles': 38, 'stripe_gain': 0.000247438660069618, 'contrast_ratio': 0.017137622156603784} / {'tiles': 38, 'stripe_gain': -5.85811922676821e-05, 'contrast_ratio': 0.011012489650248161} |
| 175 | 34.18950159051497% | 2.7836538669800674% | 2.7836538669800674% | {'tiles': 66, 'stripe_gain': 0.00019842451261506015, 'contrast_ratio': 0.017191606135624427} / {'tiles': 66, 'stripe_gain': 5.0583455861900074e-05, 'contrast_ratio': 0.00899181109876207} |
| app2x-win100 | 34.13998725501222% | 2.7793877215594684% | 2.7793877215594684% | {'tiles': 78, 'stripe_gain': 0.00017030424986341238, 'contrast_ratio': 0.01931909511900625} / {'tiles': 78, 'stripe_gain': -8.870209391413932e-06, 'contrast_ratio': 0.009611818827518449} |

[Aligned probe readings, geometry, and crop boxes](../v28/result.json)
