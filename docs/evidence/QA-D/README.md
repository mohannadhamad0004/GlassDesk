# QA-D dock acceptance evidence

Integration pin `8fb5ff028ce65f62c61cf4a91461c75f3d5313af`, with product changes through `09e4bf4`. The Windows desktop is 1920 × 1080. The physical series uses 100% and 150%. The 200% series uses 2× app rendering at Windows 100% under D4 because the panel tops out at physical 175%.

The dock probe started separate profiles with a four-app stack and captured the dock HWND at the bottom and right edges. It used the checked-in light and dark fixtures at every scale and the starting Spotlight photograph as a busy fixture at Windows 100%. The Windows wallpaper and nonactivating fixture window used the same image. The original [draw and compositor readings](dock/result.json) include 34 conditions, with independent Light and Dark appearances and Match wallpaper at Windows 100%.

## Representative frames

| Scale | Horizontal light | Horizontal dark | Vertical light | Vertical dark |
|---|---|---|---|---|
| Windows 100% | [PNG](dock/100-light-bottom-light.png) | [PNG](dock/100-dark-bottom-dark.png) | [PNG](dock/100-light-right-light.png) | [PNG](dock/100-dark-right-dark.png) |
| Windows 150% | [PNG](dock/150-light-bottom-light.png) | [PNG](dock/150-dark-bottom-dark.png) | [PNG](dock/150-light-right-light.png) | [PNG](dock/150-dark-right-dark.png) |
| App 2×, Windows 100% | [PNG](dock/200-app-light-bottom-light.png) | [PNG](dock/200-app-dark-bottom-dark.png) | [PNG](dock/200-app-light-right-light.png) | [PNG](dock/200-app-dark-right-dark.png) |

The full grid spans the 40 DIP dock icon box as specified by DOCK-V2. At Windows 100% the renderer placed four 18 × 18 px Shell icons at a 22 px pitch, leaving a 4 px cross gap. The date is uppercase and 11 px at Windows 100%. The dock painter requests the weight-300 Light face for the clock. The initial observer reported the body token's default weight in its metadata. The observer regression test checks the explicit weight override.

## V16 contrast

V16 uses the theme foreground composited over the measured live RGB in the 2–4 physical pixel ring around each draw's ink. Full-colour Shell art is excluded under V10. The 4.5:1 threshold is applied directly. The lowest time and Search glyph samples passed. The lowest date sample failed, at Windows 100% with the light fixture, horizontal dock, and Match wallpaper enabled. [Live frame](dock/100-light-bottom-match.png) · [Ink-free frame](dock/100-light-bottom-match-background.png) · [Raw ratios and diagnostic readings](dock/result.json)

| Draw | Minimum | Verdict |
|---|---:|---|
| Time | 5.883443725844739:1 | PASS |
| Date | 4.090355204020402:1 | FAIL |
| Search glyph | 5.868045276391581:1 | PASS |

Adaptive ink and the single, stronger dock tint are in `src/theme.py` and `src/v08_dock.py`. DOCK-V1 did not use a local soft text shadow for the contrast correction. V21 permits the uniform tint above the Design recipe's 65% upper bound. The live Contrast verdict still requires 4.5:1.

## Wallpaper transmission

The isolated ink-free dock paired each light fixture crop with the same dark fixture crop. Both fixtures had 10 eligible stripe tiles across all four comparisons. [Matched geometry, full stripe statistics, and raw transmission](dock/result.json)

| Dock | Appearance | Transmission |
|---|---|---:|
| Horizontal | Light | 29.50679497028964% |
| Horizontal | Dark | 29.551212214597494% |
| Vertical | Light | 29.17626281480632% |
| Vertical | Dark | 29.230968038365464% |
