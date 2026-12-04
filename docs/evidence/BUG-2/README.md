# BUG-2 · Dock icon edges

On Chrome, Explorer and Windows Terminal, 207 of 6,150 fractional-alpha samples differed from the source-area reference by more than 8 luma levels on integration commit `8e8b518`. The shared area filter reduced that count to zero. The largest remaining error was 1.40/255. This is an off-screen renderer measurement. The live dock/search gate on `84a6a81` was 31/52 and awaits a QA rerun.

## 400% crops

Each sheet pairs the integration render with the fixed render on white and black. Rest and full hover use exact-size shell handles. At 1.04× magnification the dock can draw a prefetched 1.08× handle while its exact icon loads. The sheets include that transition. Each source pixel occupies a 4 × 4 block.

- [100% scale · 40, 42 and 43 device pixels](icons-1x-400pct.png)
- [2× app scale · 80, 83 and 86 device pixels](icons-2x-400pct.png)

## What changed in the image

Both builds decoded the 256 px shell images for chrome.exe, explorer.exe and the installed Windows Terminal app. Comparison with the matching embedded or packaged PNGs confirmed identical alpha and a mean absolute premultiplied channel error below 0.36 on fractional-alpha source pixels for each app.

Previously, exact-size handles used the Windows Imaging Component Fant scaler. A mismatched hover handle went through GDI+ bicubic sampling. They produced different coverage at the same destination size. Both paths now area-average premultiplied BGRA from the same source, then draw the exact device-size result 1:1.

For each frame we rendered transparent content into a ContentCanvas, uploaded it with the production composition texture, and read the completed surface back into a D3D11 staging texture using CopySurface. The readback matched the uploaded bytes on both builds. The sheets show source-over blends of those recovered pixels on white and black. This exercised the GPU upload without creating an on-screen window.

The reference weighted every original texel by its geometric overlap with the destination pixel, independently averaging the four channels in floating point. Signed error below is observed minus expected Rec. 709 luma, over device pixels with reference alpha between 0 and 250, exclusive. Negative values are too dark. Counts pool the three dock states at both scales.

| Icon | Background | Samples | Before min … max | After min … max | Over 8 before → after |
|---|---|---:|---:|---:|---:|
| Chrome | White | 1,455 | −9.83 … +9.40 | −1.23 … +1.03 | 6 → 0 |
| Chrome | Black | 1,455 | −10.73 … +8.12 | −0.63 … +0.65 | 26 → 0 |
| Explorer | White | 823 | −9.89 … +11.10 | −1.15 … +1.40 | 57 → 0 |
| Explorer | Black | 823 | −10.03 … +13.07 | −0.53 … +0.56 | 36 → 0 |
| Terminal | White | 797 | −3.65 … +13.76 | −0.88 … +1.24 | 82 → 0 |
| Terminal | Black | 797 | −4.28 … +6.11 | −0.57 … +0.86 | 0 → 0 |

Every fully transparent reference pixel retained the background on both builds. The new known-color icon test rendered onto pure white and black at 30, 40, 60 and 80 px. The maximum channel excursion beyond the interior/background range was 0/255, with a maximum error of 1.18/255 against analytic source-over. Other cases cover AND-only and zero-alpha color icons, rectangular art, pending hover handles and actual composition readback.

`python -m unittest discover -s tests` passed all 163 tests. The alpha and GPU checks are in `tests/test_icon_alpha.py`.

## What QA can verify on the display

- The saved 100%-light Explorer crop flagged (34, 39) at 21.56 luma. Its captured RGB (0, 98, 180) exactly matches the opaque blue source detail (alpha 255). This pixel should pass an alpha-blending check.
- A fractional edge is visible elsewhere in the saved 2× dark Explorer crop. At (11, 78), source-area alpha is 63.75/255 and the capture is RGB (83, 74, 60). Linear interpolation from the crop's left and right background borders gives an expected RGB near (94, 82, 59). The capture is about 7.9 luma levels too dark. The fixed render over that estimated backdrop gives RGB (94, 82, 59).
- For the fringe detector, align each icon's original shell art to its actual snapped draw rectangle. At destination pixels with 0 < reference alpha < 250, compare the observed RGB with filtered premultiplied source RGB plus local background RGB × (1 − alpha/255). Also check for unexpected ink in fully transparent exterior pixels. An opaque logo detail can be checked separately for fidelity.
- Recheck the dock at rest, through hover and on return to rest, and the search results after icons load. Use the light and dark fixtures at 100% and 2×. The off-screen readback ends at the composition surface. Live brush placement, hover timing and the actual glass backdrop remain QA checks. The Qt pin-library icon inventory is a separate task.
