# GlassDesk v3 batch 1 live QA

Tested product commit `72d276566bd452e20ab9dcbf9059946c3d398545` on the interactive Windows display at 1920 × 1080. The matrix uses Windows 100%, 150%, and 175%, plus app 2× at Windows 100%. All launches used temporary QA profiles.

## Criterion 1 · FIX-1 contrast · FAIL

**Light mode passed 34/96 cells** (62 failed), up from 31/96. **Dark mode passed 55/96 cells** (41 failed), up from 31/96. A cell passes when every observed draw reaches 4.5:1 and the capture has verified DPI, render scale, and draw coverage. An unmeasured draw leaves the cell incomplete and counts as a failure. The lowest measured ratio can come from an incomplete cell.

The eight native calibration controls matched their expected contrast verdicts on both runs. The combined matrix has 288 captures and zero capture errors. After the overlay matrix started, the QA observer was updated for Quick setup. A focused rerun then replaced the original Settings rows and captured Quick setup plus all six Advanced pages for each condition. The baseline grouped six Settings pages in the same Settings cell, so this run adds one page per cell.

| Surface | Light passes | Dark passes | Lowest measured | Incomplete cells | Failure crop |
|---|---:|---:|---:|---:|---|
| Dock | 0/8 | 0/8 | 1.09:1 | 0/16 | [Shell icon](contrast-crops/dock.png) |
| Island, compact | 3/8 | 6/8 | 2.47:1 | 1/16 | [Text](contrast-crops/island-compact.png) |
| Island, expanded | 2/8 | 4/8 | 1.03:1 | 0/16 | [Text](contrast-crops/island-expanded.png) |
| Clock | 7/8 | 8/8 | 4.25:1 | 0/16 | [Glyph](contrast-crops/clock.png) |
| Date | 5/8 | 7/8 | 3.08:1 | 0/16 | [Text](contrast-crops/date.png) |
| Calendar | 2/8 | 5/8 | 1.17:1 | 4/16 | [Text](contrast-crops/calendar.png) |
| Battery | 5/8 | 5/8 | 3.00:1 | 0/16 | [Text](contrast-crops/battery.png) |
| Performance | 0/8 | 6/8 | 2.15:1 | 0/16 | [Chart](contrast-crops/performance.png) |
| Network | 6/8 | 6/8 | 3.52:1 | 0/16 | [Text](contrast-crops/network.png) |
| Music | 4/8 | 8/8 | 3.80:1 | 0/16 | [Text](contrast-crops/music.png) |
| Search | 0/8 | 0/8 | 1.01:1 | 16/16 | [Shell icon](contrast-crops/search.png) |
| Settings | 0/8 | 0/8 | 2.03:1 | 12/16 | [Text](contrast-crops/settings.png) |

| Scale | Light passes | Dark passes |
|---|---:|---:|
| Windows 100% | 8/24 | 8/24 |
| Windows 150% | 7/24 | 14/24 |
| Windows 175% | 7/24 | 17/24 |
| App 2×, Windows 100% | 12/24 | 16/24 |

[Per-condition and per-draw readings](contrast.json) · [QA-R baseline](../v3-baseline-a2748dc/summary.md#v3-text-icon-and-chart-contrast)

## Criterion 2 · FIX-2 caption and Snap Layouts · FAIL

The three caption controls were in bounds and minimize, maximize, restore, and close worked at all four scales. Their QML glyph values matched the expected Fluent codes. The screen captures show duplicated glyphs, especially maximize and close. At app 2×, the additional glyphs appear smaller and offset above and to the right of the main buttons.

| Scale | Caption actions | Snap Layouts on maximize hover | Evidence |
|---|---|---|---|
| Windows 100% | 4/4 | Visible | [Caption](caption/100-caption.png) · [Hover](caption/100-snap-hover.png) |
| Windows 150% | 4/4 | Visible | [Caption](caption/150-caption.png) · [Hover](caption/150-snap-hover.png) |
| Windows 175% | 4/4 | Visible | [Caption](caption/175-caption.png) · [Hover](caption/175-snap-hover.png) |
| App 2×, Windows 100% | 4/4 | Absent in both captures | [Caption](caption/app2x-win100-caption.png) · [Two-second hover](caption/app2x-retest-snap-hover.png) |

[Native window-state and glyph readings](caption/result.json) · [App 2× retest readings](caption/app2x-retest.json)

## Criterion 3 · Q1 Quick setup · FAIL

Quick setup opened by default. All five cards applied their saved selection in all 25 trials. Advanced settings reached all six pages. The 100% live runs sampled Settings and ten overlay windows, including Search and the seven widgets. The final timing uses the first of two consecutive compositor samples matching the settled appearance in a region. Median sampling intervals were 34.7–35.0 ms. Settings was the last surface in all 25 trials, and all five measured medians exceeded the 300 ms gate. The frame cadence limits precision around that boundary.

| Card | Overlay-only median | All-surface median of five |
|---|---:|---:|
| Clear glass | 107.5 ms | 313.1 ms |
| Frosted | 113.6 ms | 320.1 ms |
| Minimal | 97.5 ms | 306.3 ms |
| Vibrant | 110.5 ms | 313.5 ms |
| Match wallpaper | 104.9 ms | 316.7 ms |

| Slider | Before → while held | Dock observation |
|---|---|---|
| Transparency | Opacity 62% → 57% | Dock pixels changed before release. |
| Roundness | Radius 20 → 31 DIP | Saved during the drag. The sampled dock pixels stayed identical in both live runs. |
| Size | Dock thickness 54 → 76 DIP | Dock host height changed from 136 to 156 physical pixels before release. |

The affected dock uses retained composition geometry. At the pinned commit, `Surface.style()` stores the requested radius, while the placement path rebuilds the composition clip when size changes. This is a candidate explanation for the roundness result.

[Preset, slider and page readings](quick/result.json) · [Initial run](quick/result-initial.json) · [Quick setup](quick/quick-setup.png) · [Advanced settings](quick/advanced-settings.png) · [Roundness before](quick/slider-roundness-before.png) · [Roundness during](quick/slider-roundness-during.png)

## Criterion 5 · I1 system-level popup · PASS

Ten unobscured `keybd_event` volume-up/down trials produced a **38.1 ms median** first visible popup frame, with a range of 36.3–119.2 ms. The settled fill matched the Core Audio endpoint within **0.45 percentage points** across 78% and 80%. Collapse began at a median of 1,502.6 ms after the first visible frame, or 1,540.4 ms after the key. The resting island returned at a median of 1,705.2 ms after the key. One additional trial was excluded after a different window covered the island.

A separate volume-key press showed the Windows flyout at the bottom center, over the QA dock and vertically clear of the island. It was visible at 0.15 s and 2.0 s, and gone by 2.5 s.

The internal panel provided a brightness readback. A `WmiSetBrightness` step from 76% to 77% showed the sun popup within 70.6 ms of the WMI test trigger. The sampled bar measured 76.4%. The hardware step and restoration took effect, and GlassDesk's setter raised `ValueError: NULL pointer access` when reading the WMI return object on both writes. The brightness stimulus was the WMI hardware-level step.

[Trial timings and level readbacks](levels/result.json) · [First volume frame](levels/volume-3-first.png) · [Volume at 80%](levels/volume-3-steady.png) · [Volume at 78%](levels/volume-4-steady.png) · [Brightness](levels/brightness-steady.png) · [Windows flyout](levels/windows-flyout-visible.png) · [Flyout gone](levels/windows-flyout-gone.png)

## Restoration and eligibility

Final readback verified Windows **100%**, the assigned Spotlight image with **Spotlight mode 3**, endpoint volume **78% unmuted**, and panel brightness **76%**. The user's GlassDesk process, PID `26964`, kept its original start time. The live verdicts apply to the pinned product commit.

The local QA branch was synced with integration at `3a69c18`. The full suite passed all **326 tests** with `python -m unittest discover -s tests`, including the Quick setup description checks and the QA harness regressions for page enumeration, level-bar sampling, and preset timing.
