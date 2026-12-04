# C5 Settings corner radii

**PASS** on `agent/integration` at `c6c0727011f752aec92623464a0ce8a252766bf5`, which includes SET-8. All 24 page/scale combinations and all 176 page-level `ControlFrame` fits passed. Every fitted radius was **8.00 DIP**, the renderer requested **8.00 DIP**, and the contract specifies **8.00 DIP**. The maximum error against either reference was **0.00 DIP** at two decimal places, within D24's 1 DIP tolerance.

The original D4 scoring uses Windows 100% and app-2×. Both Settings groups now pass. The 150% and 175% runs expand Settings coverage. The 22 overlay groups carry forward from `12d9d54`, for a combined C5 result of **24/24 required surface/scale groups**. Source changes between the two targets are confined to Settings. [Earlier overlay fits](../../run-12d9d54/summary.md#c5-fitted-radii) · [D24 decision](../../../run-log.md)

## Page readings

Each cell is passing fits over observed frames. Links open the top-of-page capture at that scale. The scroll readings identify the screenshot for each visible corner.

| Settings page | Windows 100% | Windows 150% | Windows 175% | App-2× at Windows 100% |
| --- | ---: | ---: | ---: | ---: |
| Appearance | [6/6](scroll/100-page-0-scroll-00.png) | [6/6](scroll/150-page-0-scroll-00.png) | [6/6](scroll/175-page-0-scroll-00.png) | [6/6](scroll/app2x-win100-page-0-scroll-00.png) |
| Dock & Island | [9/9](scroll/100-page-1-scroll-00.png) | [9/9](scroll/150-page-1-scroll-00.png) | [9/9](scroll/175-page-1-scroll-00.png) | [9/9](scroll/app2x-win100-page-1-scroll-00.png) |
| Widget gallery | [10/10](scroll/100-page-2-scroll-00.png) | [10/10](scroll/150-page-2-scroll-00.png) | [10/10](scroll/175-page-2-scroll-00.png) | [10/10](scroll/app2x-win100-page-2-scroll-00.png) |
| Clock | [6/6](scroll/100-page-3-scroll-00.png) | [6/6](scroll/150-page-3-scroll-00.png) | [6/6](scroll/175-page-3-scroll-00.png) | [6/6](scroll/app2x-win100-page-3-scroll-00.png) |
| Startup & Recovery | [8/8](scroll/100-page-4-scroll-00.png) | [8/8](scroll/150-page-4-scroll-00.png) | [8/8](scroll/175-page-4-scroll-00.png) | [8/8](scroll/app2x-win100-page-4-scroll-00.png) |
| Search & Taskbar | [5/5](scroll/100-page-5-scroll-00.png) | [5/5](scroll/150-page-5-scroll-00.png) | [5/5](scroll/175-page-5-scroll-00.png) | [5/5](scroll/app2x-win100-page-5-scroll-00.png) |
| **Total** | **44/44** | **44/44** | **44/44** | **44/44** |

The previous app-2× Dock & Island capture had three failed fits at 4.00 DIP. The c6c0727 top-of-page viewport passed all three fully visible frames at 8.00 DIP. The scroll pass also fit all four named cards at **8.00 DIP fitted / 8.00 DIP requested** at each scale, for **16/16** card fits. At app-2×, that corresponds to a **16 px** physical radius. [Original failing capture](../../run-12d9d54/captures/app2x-win100-flat-settings-page-1.png) · [App-2× Dock dimensions and Dock cards](scroll/app2x-win100-page-1-scroll-00.png) · [App-2× Dynamic Island and Dock pins cards](scroll/app2x-win100-page-1-scroll-02.png)

## Method and verification

- The standard viewport pass used the harness Settings launcher, isolated profile, flat fixture, QML observer, and `settings_controls` fitter. It passed **142/142** fully visible frame fits across the 24 captures. [Raw geometry, fits and screenshot references](viewport/measurements.json)
- The supplemental pass walked page-owned `ControlFrame` items and scrolled each QML viewport through its available range. It used the live rectangle's requested radius and dimensions to compute the clamped quarter-arc, then applied the harness `clip_radius` fit. This D24 geometry path excludes the compositor rim and shadow. Each frame is counted once per page and scale. Screenshots show **170/176** sampled corners. Two Appearance corners at 175% and four at app-2× were clipped by the fitted viewport and scored from live geometry. [Raw geometry, fit and screenshot for each sampled frame](scroll/measurements.json)
- Windows reported **96, 144, 168 and 96 DPI** and Qt reported **1.00, 1.50, 1.75 and 2.00 DPR**, respectively. The natural Settings window height doubled from **800 px** to **1,600 px** at app-2× before fitting it to the display.
- The independent SET-8 off-screen raster probe measured the Dock dimensions card at **7.85 DIP** at DPR 1 and **7.99 DIP** at DPR 2, both with and without its rows loaded. The full unit suite passed **248 tests**.
- Windows **100%** and the original **Spotlight wallpaper** were restored and verified by reading both back after capture.
