# DOCK-V1 private desktop evidence

A native dock surface rendered into a DWM thumbnail above each repository QA wallpaper fixture. The probe attaches its GUI thread to a private desktop before creating any windows. The readback uses PrintWindow on that desktop only. The app uses the cached wallpaper bitmap for the ink estimate. The probe uses actual compositor tint bytes and renders at the listed scale without changing Windows display scaling. The Search item is hovered in every capture. A four-member stack uses the merged DOCK-V2 painter and real Windows app icons.

## Contrast and tint

The V16 minimum was **4.863:1** over 72 time, date and search-glyph measurements. Adaptive ink (step 1) uses the palette with the stronger modeled primary contrast. The model checks a 5.2:1 primary floor and uses the V16 4.5:1 floor for caption and icon. These are the final fixture results with fixed uniform tint (step 3). The contrast test checks that the clock and fallback glyphs draw without per-item plates.

At 55% tint, the Light-appearance date on the dark fixture measured 3.72:1 in the legacy private probe. At 65% it measured 4.40:1. A pure-white tint at 65% improved that fixture reading to 4.59:1, with only 4.23:1 modeled over black wallpaper. A shadow with a 2-DIP radius cannot provide a dependable correction across the V16 sampling ring 2–4 physical pixels from the ink at 100% scaling. A trial with wallpaper-dependent tint reduced effective Light-appearance transmission to 3.05%. A uniform 178/255 (69.80%) tint maintained V16 contrast and transmission for both orientations. This is 4.80 percentage points above the preferred design maximum. The fixture tint colors were `#FCFDFE` in Light appearance and `#141A24` in Dark appearance.

| Edge | Scale | Appearance | Wallpaper | Time | Date | Search | Tint | Readback |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| bottom | 100% | light | light | 10.916 | 5.637 | 9.724 | 69.80% | [PNG](bottom-1x-light-on-light.png) |
| bottom | 100% | dark | light | 10.749 | 7.018 | 8.607 | 69.80% | [PNG](bottom-1x-dark-on-light.png) |
| bottom | 100% | light | dark | 8.908 | 4.958 | 8.237 | 69.80% | [PNG](bottom-1x-light-on-dark.png) |
| bottom | 100% | dark | dark | 14.507 | 8.794 | 11.359 | 69.80% | [PNG](bottom-1x-dark-on-dark.png) |
| bottom | 150% | light | light | 11.055 | 5.652 | 9.830 | 69.80% | [PNG](bottom-1.5x-light-on-light.png) |
| bottom | 150% | dark | light | 10.468 | 6.985 | 8.422 | 69.80% | [PNG](bottom-1.5x-dark-on-light.png) |
| bottom | 150% | light | dark | 9.006 | 4.979 | 8.297 | 69.80% | [PNG](bottom-1.5x-light-on-dark.png) |
| bottom | 150% | dark | dark | 14.284 | 8.748 | 11.277 | 69.80% | [PNG](bottom-1.5x-dark-on-dark.png) |
| bottom | 200% | light | light | 10.902 | 5.613 | 9.897 | 69.80% | [PNG](bottom-2x-light-on-light.png) |
| bottom | 200% | dark | light | 10.689 | 7.089 | 8.315 | 69.80% | [PNG](bottom-2x-dark-on-light.png) |
| bottom | 200% | light | dark | 8.920 | 4.951 | 8.313 | 69.80% | [PNG](bottom-2x-light-on-dark.png) |
| bottom | 200% | dark | dark | 14.507 | 8.808 | 11.243 | 69.80% | [PNG](bottom-2x-dark-on-dark.png) |
| right | 100% | light | light | 10.211 | 5.525 | 9.481 | 69.80% | [PNG](right-1x-light-on-light.png) |
| right | 100% | dark | light | 11.874 | 7.297 | 9.059 | 69.80% | [PNG](right-1x-dark-on-light.png) |
| right | 100% | light | dark | 8.260 | 4.863 | 7.924 | 69.80% | [PNG](right-1x-light-on-dark.png) |
| right | 100% | dark | dark | 15.618 | 8.976 | 12.049 | 69.80% | [PNG](right-1x-dark-on-dark.png) |
| right | 150% | light | light | 10.212 | 5.555 | 9.414 | 69.80% | [PNG](right-1.5x-light-on-light.png) |
| right | 150% | dark | light | 11.873 | 7.226 | 9.170 | 69.80% | [PNG](right-1.5x-dark-on-light.png) |
| right | 150% | light | dark | 8.249 | 4.898 | 7.893 | 69.80% | [PNG](right-1.5x-light-on-dark.png) |
| right | 150% | dark | dark | 15.628 | 8.910 | 12.078 | 69.80% | [PNG](right-1.5x-dark-on-dark.png) |
| right | 200% | light | light | 10.514 | 5.652 | 9.640 | 69.80% | [PNG](right-2x-light-on-light.png) |
| right | 200% | dark | light | 11.381 | 6.985 | 8.841 | 69.80% | [PNG](right-2x-dark-on-light.png) |
| right | 200% | light | dark | 8.512 | 4.979 | 8.049 | 69.80% | [PNG](right-2x-light-on-dark.png) |
| right | 200% | dark | dark | 15.171 | 8.748 | 11.764 | 69.80% | [PNG](right-2x-dark-on-dark.png) |

## Wallpaper transmission

Transmission is the low-frequency light-to-dark change inside the bar, divided by the change in the same region of the wallpaper fixture. The task threshold is 10%.

| Edge | Scale | Appearance | Transmission |
| --- | ---: | --- | ---: |
| bottom | 100% | light | 15.92% |
| bottom | 100% | dark | 15.96% |
| bottom | 150% | light | 15.87% |
| bottom | 150% | dark | 15.97% |
| bottom | 200% | light | 15.80% |
| bottom | 200% | dark | 15.90% |
| right | 100% | light | 15.00% |
| right | 100% | dark | 15.47% |
| right | 150% | light | 14.86% |
| right | 150% | dark | 15.43% |
| right | 200% | light | 15.11% |
| right | 200% | dark | 15.47% |

## Pixel gate and display QA

The time and Search crops ending in `-400pct.png` use nearest-neighbor 4× magnification at 100% and 200% scale in both orientations and appearances. The captures use a named weight-300 Segoe UI Variable Text Light face with Segoe UI Light as fallback. The full frames show the 11 px uppercase date, a 1 DIP divider and the flat dock bar.

QA-D owns the on-display check on bright, dark and busy wallpaper, wallpaper matching, the compositor pixel gate, drag reorder, autohide and previews. The stack is present in these combined private captures. QA-D will also check the stack on the real display.
