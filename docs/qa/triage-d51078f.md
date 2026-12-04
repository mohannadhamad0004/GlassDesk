# GlassDesk QA triage

The comparison uses the saved [9a920e2 run](run-9a920e2/summary.md), a fresh matrix pinned to `2d9dd43`, and a second full capture matrix pinned to `d51078f`, which includes the popup GIL and widget-control merges. The first fresh matrix used the original benchmark. Its alignment child picked up an in-progress observer edit, so the alignment result from that run is excluded. The `d51078f` matrix used a fixed harness snapshot, with later corrections checked against its captured frames and in a focused live pass.

## Product defects and follow-up

| Criterion | Surface and finding | Likely source |
| --- | --- | --- |
| C11 | Dock, Island and seven widgets. The visible warm median was 349.7 ms in the matrix and 392.4 ms at full pixel resolution, against a target below 300 ms. The full-resolution repeat’s handler-to-commit median was 243.1 ms. Isolate changes after the commit, including surface repaints, before attributing the delay to a specific layer. | [Hotkey and composition batch](../../src/desktop_hotkeys.py), [Surface compositing](../../src/v08_native.py), [periodic updates](../../src/desktop_core.py) |
| C4 | Compact Island artist label reaches 4 DIP from the card edge against the 16 DIP C4 requirement. | [Compact media layout](../../src/v08_island.py) |
| C4 | Expanded Island seek track, Search selected-result plate, Battery gauge, and Network pill each reach 15 DIP under the first-ink metric. These are one pixel below the 16 DIP gate at 1×. Confirm the antialiased boundary before moving the layout. | [Island painter](../../src/v08_island.py), [Search painter](../../src/v09_search.py), [widget painters](../../src/v08_widgets.py) |

The remaining C2/C6, C5 and C7/C8 failures require the isolated reproduction or calibration described below before assigning product fixes.

## C11 and C10 | Warm open, cold startup, and RAM

The historical `ede7986` and `9a920e2` harnesses both invoked `v11.py` with a hidden profile, waited for the Recovery HWND, and sent the first chord immediately. Their 301.9 ms and 1,420.5 ms samples therefore cover a first hotkey during startup, with no idle settle or previous open/close. The original probe measured 427.2 ms on `2d9dd43`. That establishes a protocol mismatch with the warm criterion. The launcher was already `v11.py` at `ede7986`. The timing difference between those two runs cannot be assigned to a launcher switch from these records. L1-3’s 222 ms off-screen sample used a different endpoint.

The warm probe opens the app normally, waits six seconds, then closes and settles the nine surfaces before each of ten `WM_HOTKEY` posts to the app’s Recovery window. The external latency ends at the first matching frame in a confirmed 80 ms sequence. The app’s own render log separately times handler receipt to the compositor commit. Cold startup runs from process creation to the first stable visible frame with all nine surfaces present.

| d51078f reading | Full matrix | Full-resolution repeat |
| --- | ---: | ---: |
| Warm visible median, 10 opens | 349.7 ms | 392.4 ms |
| Warm visible range | 268.1–537.5 ms | 280.2–585.1 ms |
| Cold startup, one launch | 1,321.1 ms | 1,639.1 ms |
| Idle CPU, 20 s after 6 s settle | 0.176% | 0.185% |
| Overlay `python.exe`, `v11.py` entry point | 142.95 MiB, PID 29764 | 144.23 MiB, PID 18872 |
| Child `conhost.exe` | 8.02 MiB, PID 28400 | 8.02 MiB, PID 18356 |
| Total working set | 150.97 MiB | 152.25 MiB |

The full-resolution visible samples were 296.5, 397.5, 420.9, 585.1, 387.3, 400.4, 382.5, 280.2, 386.0 and 400.5 ms. All ten handler-to-commit samples in that repeat were under 300 ms. The visible endpoint includes any changes in the captured compositor output after that commit. [Per-trial readings](triage-d51078f-evidence/measurements.json).

The historical working set was 298.3 MiB at 0.400% CPU. The first fresh run was 150.8 MiB at 0.171%, close to PERF-1's 162 MiB. Qt capture and recovery are separate launches. The working-set sample includes the benchmark root and its live descendants, and the current ledgers contain only the two processes shown above. The historical file has no PID ledger, which leaves the cause of its 298.3 MiB reading unresolved.

## C4 | First foreground pixel

The historical widget minima came from the diagonal resize grips at the lower right. All seven had the same 6 DIP result. The flat fixture wrote a top-level lock field, while the app reads `widget_layout.<name>.locked`. The corrected fixture locks the widgets, measures the foreground texture at alpha ≥16/255, and saves a crop centered on the nearest qualifying pixel. The surface compositor draws the rim, sheen and shadow separately. They do not enter the foreground texture. [Historical grip crops](triage-d51078f-evidence/historical-resize-grips.png) · [Locked first-ink crops](triage-d51078f-evidence/locked-first-ink.png).

| Surface | 9a920e2 DIP | d51078f DIP | First ink on d51078f |
| --- | ---: | ---: | --- |
| Dock | 8 | 8 | First app artwork, left edge |
| Compact Island | 4 | 4 | Artist label, bottom edge |
| Expanded Island | 15 | 15 | Seek track, right edge |
| Clock | 6 | 17 | Leading calendar glyph, left edge |
| Date | 6 | 17 | Leading calendar glyph, left edge |
| Calendar | 6 | 17 | Month heading, left edge |
| Battery | 6 | 15 | Filled gauge, right edge |
| Performance | 6 | 16 | Colored metric dots, right edge |
| Network | 6 | 15 | Rounded control plate, right edge |
| Music | 6 | 16 | Album placeholder plate, left edge |
| Search | 15 | 15 | Selected-result plate, right edge |

The full matrix reported 4/11 borders because the pointer hovered over each 100% widget in turn. The locked-widget raster rose 2 px relative to the nominal body axes. Parking the pointer in the screen corner restored all seven readings to 0.1788–0.1797 top and 0.0379 bottom. Combined with the other four surfaces, all 11 border checks pass and 5/11 padding checks pass. The matrix now parks and restores the pointer.

The harness retains the 16 DIP C4 gate. DESIGN separately specifies 8 DIP for the Dock and 16 DIP inside every widget, so the Dock’s 8 DIP agrees with its own spacing token.

## C5 | Radius fit

| Surface or group | Target DIP | 9a920e2 at 1× / 2× | d51078f at 1× / 2× |
| --- | ---: | --- | --- |
| Dock | 22 | 24.14 fail / 24.42 fail | 24.14 fail / 24.42 fail |
| Compact Island | 18 | 20.03 fail / 20.35 fail | 20.03 fail / 20.35 fail |
| Expanded Island | 18 | 20.52 fail / 20.61 fail | 20.52 fail / 20.61 fail |
| Clock | 20 | 22.22 fail / 19.68 pass | 22.22 fail / 19.68 pass |
| Date | 20 | 22.19 fail / 19.65 pass | 22.19 fail / 19.65 pass |
| Calendar | 20 | 22.29 fail / 19.79 pass | 22.29 fail / 19.79 pass |
| Battery | 20 | 22.19 fail / 19.65 pass | 22.19 fail / 19.65 pass |
| Performance | 20 | 22.23 fail / 19.72 pass | 22.23 fail / 19.72 pass |
| Network | 20 | 22.19 fail / 19.65 pass | 22.19 fail / 19.65 pass |
| Music | 20 | 22.23 fail / 19.72 pass | 22.23 fail / 19.72 pass |
| Settings controls | 8 | 8/46 arcs pass / 24/31 pass | 8/46 arcs pass / 20/26 pass |

The d51078f 1× widget values use the parked-pointer samples. All 20 measured compositor radii on the Dock, Island and widgets matched their design token. The full matrix's 14/22 apparent pass count included seven hovered 1× widget samples. With the parked-pointer measurements, the count is 7/22 under the existing fitter. The largest historical outlier was 14.47 DIP on an 8 DIP Settings control. The largest d51078f fitted error was 2.61 DIP on the 2× Expanded Island.

Plain 8×-supersampled antialiased rectangles at 18, 20 and 22 DIP fit within 0.11 DIP at both 1× and 2×. Keeping their geometry fixed and adding the specified white rim and sheen plus a neutral two-layer shadow moves the same half-contrast fit outward by 1.93–2.25 DIP. The live overlay observer records the compositor’s requested radius beside the raster fit. The synthetic result explains the direction and size of the common overlay misses. The current fitter remains useful on plain shapes, and a radius estimate from the composed edge alone is insufficient to establish a geometry regression. [Synthetic readings](triage-d51078f-evidence/radius-calibration.csv).

Settings C5 samples QML `ControlFrame` rectangles, where `radius: Theme.radius` resolves to 8 DIP. The failure includes both unmeasurable frames and fitted outliers on bordered controls. The overlay shadow simulation does not validate the QML detector. A control-specific fill/border reference is needed before assigning a radius defect to [ControlFrame.qml](../../src/settings_qt/qml/ControlFrame.qml).

## C2 and C6 | Pixel detail and icon inventory

The historical 23/44 detail total counts entire corner/icon/text sets. The [C2 ledger](triage-d51078f-evidence/historical-c2-failures.csv) lists every failing detail and the four failing Dock/Search draw rows. The [C6 ledger](triage-d51078f-evidence/historical-c6-failures.csv) identifies all 284 failing draws by surface, scale, fixture, glyph or draw index, and measured values. The source frames and source icon data remain in the [historical run](run-9a920e2/). Reference images use Windows Segoe UI/MDL2 GDI rasterization at the sampled pixel size. Glyph references use the observed code point and were composited at the sampled crop’s contrast where the frame was available. Shell controls replay the recorded original premultiplied Windows icon at its draw size. The recorded native edge metrics remain next to the measured metrics in the ledgers.

| Detector | Calibration and disposition |
| --- | --- |
| Corner geometry and color residual | Windows GDI+ antialiased controls at 8/18/20/22 DIP pass at native 1× and 2× with sufficient contrast. The same controls have zero eligible rows on the gray-60 fixture, close to the body luma. Historical dark-fixture `insufficient measurable arc` rows on the Island and widgets therefore need a higher-contrast repeat. The Dock light corner contains the first app icon in the body-color sample, confounding its chroma/halo readings. [Crops and controls](triage-d51078f-evidence/native-corner-calibration.csv). |
| Settings window corner | The same stock DWM rounded reference passes with 8 px and fails with 20 px. The old Settings sampler used the widget’s radius and then doubled it for forced Qt 2×. All four historical Settings frames pass when replayed at their physical 8 px DWM radius. C2 now uses HWND DPI for that frame. |
| Detail edge gradient and rise width | The old Calendar crop misses the observed chevrons. At 2× the real 32 px chevrons pass both fixtures at 47 usable scans. At 1× each 16 px chevron yields two usable GlassDesk scans against 27–29 for the native glyph. The two measurable scans have acceptable gradient and rise width, so the five-scan floor leaves sharpness unverified. The corrected Calendar crop follows the observed chevron. The old Expanded Island crop is fixture album art, and the Music crop is artwork or its placeholder. Their glyph comparisons do not establish blurry icons. |
| Glyph fringe | A one-pixel gap between native strokes could be treated as a weaker core and turn a neighboring stroke into a halo. The corrected detector compares both inward samples. At the existing 18-luma threshold, the native glyph reference false positives fell from 88 to 41 in the historical failing-draw audit. Remaining native flags make fringe alone insufficient for those draws. Settings 2× caption text still warrants same-string GDI/QML comparison before assigning a product sharpness defect. |
| Shell icon edge and sharpness | Three historical Search result 6 shell draws have no eligible clear exterior inside their draw rectangle. Their actual fractional residuals are within 0.86 luma levels against the 8-level gate. The old clear-exterior requirement also failed the native source composite. The check now evaluates eligible fractional and clear pixels independently. Shell sharpness uses the icon’s own source composite at the same pixel size, replacing the Segoe gear reference. The fourth historical result 6 row was a fallback glyph at 2× on light wallpaper. Its original contour score was 32.98 against 18, so it needs a stable reproduction of the fallback state before a product assignment. |

The d51078f matrix has 23/44 complete C2 sets before replaying the Settings and Calendar changes and 25/44 after replay. The current source-icon check passes 52/52 Dock/Search icons. C6 records 218/504 passing draws and zero stand-ins. It still flags 286 draws, including 49 for which matched native fringe controls also flag. The [current C2 ledger](triage-d51078f-evidence/current-c2-failures.csv) and [current C6 ledger](triage-d51078f-evidence/current-c6-failures.csv) contain the unadjusted matrix rows. The eight affected Settings and Calendar before/after readings are in [measurements](triage-d51078f-evidence/measurements.json).

## C7 and C8 | Motion and alignment

The 9a920e2 refresh was 6.9423 ms. All four gaps beyond two refresh intervals include missing compositor samples. The three press gaps were 0.00–20.83, 62.48–83.31 and 83.31–104.13 ms. The close gap was 69.42–90.25 ms. Hover and open had no long gaps. The revised gate counts confirmed stutter only when the frames in the gap were captured. It retains each missing-capture interval and leaves that transition unverified. [Historical replay](triage-d51078f-evidence/historical-motion-replay.json).

For the design easing curve, the 2–98% bracket is 72.95% of the programmed duration. A programmed 120 ms transition can cross both cutoffs in 87.54 ms. The old gate compared that clipped interval directly with 120–180 ms. The corrected gate retains the measured bracket, estimates the full duration, and applies the refresh tolerance to the bracket. The historical hover/press/open/close estimates are 133.2/142.8/171.3/180.8 ms. The pixel projection estimates duration and is sensitive to changes in visible area.

The historical alignment reader projected the root visual but omitted the shared interaction transform. The app still applies its 2 DIP lift and 0.98 press scale at zero animation speed. For a 218×112 card the press scale moves each horizontal edge about 2.18 px, and changes vertical edges by roughly 1.12 px before the lift. That matches the order of the 2–3 px raster offsets. The three saved frame boxes translate consistently, and the neutral shadow can be distinguished from the tinted card. The harness now projects both transforms for the card, the face, the content texture, and the shadow casters.

The full-resolution follow-up found zero confirmed stutters. Its only capture gap above two refresh intervals was the first press interval, 0–20.83 ms. The curve-adjusted hover/press/open/close durations were 152.2/142.8/190.3/190.3 ms. Open and close missed the duration tolerance by about 0.6 ms in the raw bracket. The frame sampler captured about every other refresh, leaving these borderline measurements unresolved. Press remains unverified because of the missing samples.

The projected scene error was 0 px for drag and resize in both d51078f runs. Raster drag fell to 1 px and passes. The bright Clock text bounding box relative to the tinted card was identical in the three saved drag frames, `[17,17,193,89]`. Resize peaked at 2 px late in the gesture and remains over the 1 px gate. The difference appears at the raster card outline while the face, texture and both shadow casters remain aligned in the scene. Independent content or shadow drift remains unverified. [Alignment crops](triage-d51078f-evidence/alignment-frames.png) · [Frame timings and boxes](triage-d51078f-evidence/measurements.json).

## Validation

The full suite passed all 221 tests after updating the lane to `agent/integration`. The display readback confirmed 100% scaling and the original Spotlight JPG after the matrix and both focused runs. The scoped matrix omitted the 30-minute soak and manual Settings acceptance review.
