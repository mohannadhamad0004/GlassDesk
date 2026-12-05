# GlassDesk QA-R baseline

Product commit `a2748dc9b689140edc97f33fadfc6f185250c91d` on Windows DISPLAY1 at 1920 × 1080. The physical scale cases are 100%, 150% and 175%. D4 uses a 2× app render at Windows 100% for the 200% case.

## v2 regression gate

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | 400% corner, icon and text crops at 100% and D4 2× substitute | **PASS** | 16/16 mandatory verified crop sets, 8/8 physical 175% companions, 52/52 observed app/result crops across 8/8 required groups. |
| 2 | Crisp corners, icons and text without fringe or halo | **FAIL** | 12/44 required sets pass all three detail checks. 51/52 dock/Search icons pass fringe, 51 with source alpha. |
| 3 | Wallpaper transmission and blur on both fixtures | **PASS** | 44/44 required overlay surface/scale pairs show blur and transmission. |
| 3b | Settings Mica | **PASS** | 4/4 pairs with type 2 and ≥2 RGB shift. 100 [2, 2], 5.70 RGB; 150 [2, 2], 6.77 RGB; 175 [2, 2], 6.23 RGB; app2x-win100 [2, 2], 5.90 RGB. |
| 4 | Depth recipe across all surfaces | **FAIL** | 11 overlay surfaces, border 11/11, sheen 11/11, shadow 11/11, padding 9/11, typography 11/11. [Readings](v2/summary.json) |
| 5 | Design corner radii | **PASS** | 24/24 surface/scale groups within 1 DIP, 101 fitted arcs, max error 0.0 DIP. |
| 6 | Real, crisp icons | **FAIL** | 96/96 runtime inventories, 40/40 additional Settings pages, 0 stand-ins, 241/1004 draws pass fringe and sharpness. |
| 7 | 120–180 ms motion without stutter | **PASS on retest** | 4/4 checks pass. Estimated duration 142.7–171.3 ms with zero confirmed stutter gaps. [Retest](#c7-motion-retest) |
| 8 | Widget drag and resize without drift | **PASS** | 2/2 checks pass. drag 36 frames, 13 raster boxes, 0.0 px scene / 0 px raster max error; resize 36 frames, 11 raster boxes, 0.0 px scene / 1 px raster max error. [Readings](v2/summary.json) |
| 9 | Modern Settings across scales | **PASS** | 4/4 scale passes. Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. [Captures](v2/settings/) |
| 10 | Idle CPU under 1%, with working set reported | **PASS** | 0.219% of 16 logical CPUs, 145.1 MiB total working set over 20.0 s. |
| 11 | Hotkey open time under 300 ms | **PASS** | 284.9 ms median of 10 warm WM_HOTKEY opens. 1349.7 ms cold startup. [Readings](v2/summary.json) |
| 12 | Passing unit tests and 30-minute stable soak | **PASS** | Unit test exit 0. Soak samples 181, clean 30-minute soak yes. Slopes rss_mib -0.098/min, gdi +0.246/min, user +0.053/min, threads -0.181/min, windows +0.003/min. Orphaned windows 0. |
| 13 | Safe mode, taskbar restore and appearance reset | **BLOCKED** | Safe mode and appearance reset passed. The pre-existing recovery journal and hidden Explorer taskbar blocked the taskbar probe. [Readings](v2/summary.json) |
| 14 | Direct widget drag, position persistence and optional snapping | **PASS** | 7/7 widgets pass direct drag, persistence and snapping. Passes: clock, date, calendar, battery, performance, network, music. [Frames](v2/widgets/) |
| 15 | Widget hover controls, context menu and tray/dock restore | **PASS** | 7/7 widgets pass hover controls, hide, tray and dock restore. Passes: clock, date, calendar, battery, performance, network, music. [Frames](v2/widgets/) |

The full v2 output preserves the first-run harness verdicts. The historical v2 record treated the Dock's 8 DIP padding as a pass under D26. This strict run found first ink at 3 DIP for Dock and 15 DIP for Music.

C13 could not stage an Explorer taskbar lease. A pre-existing recovery journal was present and Explorer reported the taskbar already hidden. The safe mode and reset checks both passed.

[Full v2 output](v2/summary.md) · [Unit test log](v2/logs/unittest.txt) · [v2 screenshots](v2/captures/) · [v2 pixel crops](v2/crops/)

### Visible 30-minute soak

1800.0 seconds, 181 samples, exit code 0, crash observed False, 0 orphaned windows.

The soak recorded 14 interaction misses across calendar hover (1), dock hover (3), media seek (3), Search (1), and widget drag (6). The v2 C12 verdict uses the unit suite, run length, process exit, leak trends and orphan checks.

[Soak measurements](soak/soak.json) · [Interaction trace](soak/actions.jsonl) · [Resource trace](soak/samples.jsonl)

### C7 motion retest

The initial gate could not reserve Ctrl+Alt+G. The retest sent the same hotkey message to the QA-owned GlassDesk Recovery window and sampled the same Clock motion with the original scoring limits.

- close: **PASS**. 125.0 ms measured, 171.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps
- open: **PASS**. 125.0 ms measured, 171.3 ms estimated full duration, 0 stutter gaps, 0 unverified gaps
- hover: **PASS**. 111.0 ms measured, 152.2 ms estimated full duration, 0 stutter gaps, 0 unverified gaps
- press: **PASS**. 104.1 ms measured, 142.7 ms estimated full duration, 0 stutter gaps, 1 unverified gaps

[Retest measurements](motion-retest/motion.json) · [Motion frames](motion-retest/review/)

## v3 text, icon and chart contrast

All 272 captures verified both Windows DPI and app render scale. Each cell gives the lowest observed draw ratio for that surface and condition. Bold values are below 4.5:1. An asterisk marks incomplete draw coverage. Settings combines six visible pages. The Search results and magnifier yielded readings. The Search prompt yielded no measurable ink under these captures. The threshold uses the unrounded ratio.

[Per-draw ratios, bounds and capture errors](contrast.json) · [Paired capture frames](contrast-frames.zip) · [Detector method](../../../tools/qa/README.md#light-and-dark-contrast-matrix)

### Light mode on light wallpaper

| Surface | 100% | 150% | 175% | App 2× |
|---|---:|---:|---:|---:|
| dock | **1.22** | **1.22** | **1.16** | **1.13** |
| island-compact | **2.64** | **2.88** | **2.87** | **2.87** |
| island-expanded | **2.16** | **2.65** | **2.79** | **2.75** |
| clock | **3.05** | **3.43** | **2.98** | **3.43** |
| date | **2.97** | **2.91** | **3.04** | **3.42** |
| calendar | **2.41**\* | **3.25** | **2.89** | **3.27** |
| battery | **2.41** | **2.91** | **3.08** | **3.33** |
| performance | **2.86**\* | **2.40** | **2.91** | **3.20** |
| network | **2.50** | **3.38** | **2.75** | **3.30** |
| music | **3.29** | **3.28** | **3.28** | **3.28** |
| search | **1.01**\* | **1.00**\* | **1.01**\* | **1.01**\* |
| settings | **2.28** | **2.03** | **4.00** | **4.09** |

### Light mode on dark wallpaper

| Surface | 100% | 150% | 175% | App 2× |
|---|---:|---:|---:|---:|
| dock | **1.12** | **1.16** | **1.14** | **1.15** |
| island-compact | 4.76 | 5.65 | 5.65 | 5.65 |
| island-expanded | **3.57** | 4.74 | 5.43 | 5.40 |
| clock | 5.25 | 6.17 | 4.93 | 6.17 |
| date | 5.02 | 4.82 | 5.94 | 6.01 |
| calendar | **3.69**\* | 5.76 | 4.83 | 5.81 |
| battery | **3.69** | 4.82 | 5.86 | 5.86 |
| performance | 4.70 | **3.65** | 4.81 | 5.71 |
| network | **3.82** | 5.92 | 5.90 | 5.80 |
| music | 5.79 | 5.77 | 5.74 | 5.76 |
| search | **1.01**\* | **1.01**\* | **1.01**\* | **1.01**\* |
| settings | **2.28** | **2.03** | **4.00** | **4.10** |

### Dark mode on light wallpaper

| Surface | 100% | 150% | 175% | App 2× |
|---|---:|---:|---:|---:|
| dock | **1.22** | **1.22** | **1.16** | **1.13** |
| island-compact | **2.64** | **2.88** | **2.87** | **2.87** |
| island-expanded | **2.16** | **2.65** | **2.79** | **2.75** |
| clock | **3.05** | **3.43** | **2.98** | **3.43** |
| date | **2.97** | **2.91** | **3.04** | **3.42** |
| calendar | **2.41**\* | **3.25** | **2.89** | **3.27** |
| battery | **2.41** | **2.91** | **3.08** | **3.33** |
| performance | **2.86** | **2.40** | **2.91** | **3.20** |
| network | **2.50** | **3.38** | **2.75** | **3.30** |
| music | **3.29** | **3.28** | **3.28** | **3.28** |
| search | **1.01**\* | **1.00**\* | **1.01**\* | **1.01**\* |
| settings | **2.28** | **2.85** | **3.92** | **4.00** |

### Dark mode on dark wallpaper

| Surface | 100% | 150% | 175% | App 2× |
|---|---:|---:|---:|---:|
| dock | **1.12** | **1.16** | **1.14** | **1.15** |
| island-compact | 4.76 | 5.65 | 5.65 | 5.65 |
| island-expanded | **3.57** | 4.74 | 5.43 | 5.40 |
| clock | 5.25 | 6.17 | 4.93 | 6.17 |
| date | 5.02 | 4.82 | 5.94 | 6.01 |
| calendar | **3.69**\* | 5.76 | 4.83 | 5.81 |
| battery | **3.69** | 4.82 | 5.86 | 5.86 |
| performance | 4.70 | **3.65** | 4.81 | 5.71 |
| network | **3.82** | 5.92 | 5.90 | 5.80 |
| music | 5.79 | 5.77 | 5.74 | 5.76 |
| search | **1.01**\* | **1.01**\* | **1.01**\* | **1.01**\* |
| settings | **2.28** | **2.85** | **3.56** | **4.20** |

### Contrast coverage

- Light mode measured 96/96 surface conditions. 65 had a draw below 4.5:1. 11 had incomplete evidence.
- Dark mode measured 96/96 surface conditions. 65 had a draw below 4.5:1. 10 had incomplete evidence.

A targeted retest replaced the occluded Light-mode compact Island capture at 175% on the dark wallpaper. It measured all four observed draws, with a minimum of 5.65:1.

| Appearance | Draw kind | Measured | Below 4.5 | Unmeasured |
|---|---|---:|---:|---:|
| Light | text | 1862 | 256 | 12 |
| Light | glyph | 862 | 60 | 0 |
| Light | shell | 72 | 72 | 0 |
| Light | chart | 23 | 10 | 1 |
| Dark | text | 1862 | 242 | 12 |
| Dark | glyph | 862 | 66 | 0 |
| Dark | shell | 72 | 72 | 0 |
| Dark | chart | 24 | 12 | 0 |

### Native Windows validation

| Rich Edit sample | Expected | Measured | Interior pixels | Threshold verdict |
|---|---:|---:|---:|---|
| [native-light-text](native/native-light-text.png) | 16.719 | 16.719 | 838 | PASS |
| [native-light-glyph](native/native-light-glyph.png) | 16.719 | 16.719 | 124 | PASS |
| [native-dark-text](native/native-dark-text.png) | 16.719 | 16.719 | 838 | PASS |
| [native-dark-glyph](native/native-dark-glyph.png) | 16.719 | 16.719 | 124 | PASS |
| [native-light-low-text](native/native-light-low-text.png) | 1.575 | 1.575 | 838 | FAIL |
| [native-light-low-glyph](native/native-light-low-glyph.png) | 1.575 | 1.575 | 124 | FAIL |
| [native-dark-low-text](native/native-dark-low-text.png) | 1.767 | 1.767 | 838 | FAIL |
| [native-dark-low-glyph](native/native-dark-low-glyph.png) | 1.767 | 1.767 | 124 | FAIL |

All eight controls matched the expected ratios. A native Windows Rich Edit window drew Segoe UI text and a system glyph. Each appearance included a known high- and low-contrast pair.

## Desktop restoration

The soak, legacy gate, contrast run and focused retests all verified restoration.

Final Windows readback showed **100%**, background type **3**, and the assigned wallpaper `C:\Users\mohan\AppData\Local\Packages\MicrosoftWindows.Client.CBS_cw5n1h2txyewy\LocalCache\Microsoft\IrisService\15843667515808165354\134407124651180311.jpg`.

[Final display readback](display.json)
