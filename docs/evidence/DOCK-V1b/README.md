# DOCK-V1b dock contrast and transmission

The dock uses one regional wallpaper sample for the compositor brush and adaptive ink. Match wallpaper and manual settings still supply the requested tint and appearance. The date keeps its uppercase 11 DIP caption and uses primary ink. The sampled brush is capped at 166/255 opacity (65.10%). Hover shading supports the chosen ink.

## Findings

QA-D measured a live minimum of 5.88:1 for time, 4.09:1 for the date and 5.87:1 for Search at Windows 100% on the light fixture with Match wallpaper. On the private desktop, the same configuration already sampled the wallpaper and installed a calibrated black brush at 145/255. The previous secondary date ink modeled at 4.64:1 in that case. The private thumbnail's background was darker than the live background, so the original V16 failure appears in QA-D's live measurement and in the model's margin, while the private V16 baseline remains above 4.5:1.

The live contrast source is `docs/evidence/QA-D/dock/result.json` at `0aeee8e`. The live default-dock transmission source is `docs/final/v3-8fb5ff0/v2/README.md` at `4ecd860`. The private before run uses the product code at `2728fbe`.

The physically measured v2 default dock showed 2.68% transmission at 175%. The private baseline reproduced the drop with the complete foreground present. Hiding the foreground in the aligned pair raised the measurement from 1.91% to 16.07% with the same brush and geometry. V28 uses the ink-free pair for the material judgment and retains the foreground-visible numbers.

## Private readback summary

| Metric | Before | After | Floor |
| --- | ---: | ---: | ---: |
| Minimum V16 time | 7.61:1 | 5.81:1 | 4.5:1 |
| Minimum V16 date | 4.64:1 | 5.80:1 | 4.5:1 |
| Minimum V16 search | 7.64:1 | 6.17:1 | 4.5:1 |
| Minimum modeled ratio | 4.53:1 | 5.80:1 | 5.0:1 |
| Minimum ink-free transmission | 14.96% | 16.09% | 10% |

Both runs used the QA wallpaper fixtures and the same Spotlight photograph logged by QA-D. The busy case presents the original photo through a temporary extensionless Spotlight transcode and a stale SPI path. The probe runs production surface styling and wallpaper sampling against an emulated 1920 × 1080 monitor. It reads the actual composition color brush and uses PrintWindow on a DWM thumbnail on its private desktop. The 150% and 175% rows use the corresponding renderer scales. QA-D owns the physical DPI and live compositor recheck.

The contrast matrix covers 72 stack-equipped cases across both edges, four scales, three wallpapers and three appearance settings. Search is hovered in these cases. Eight additional default-dock cases use the three actual Shell icons and the v2 Light and Dark wallpapers in Dark appearance. Each V16 cell lists time, date and Search, in that order. Baseline luma uses the previous appearance-dependent extrema. The patch records the regional mean. Match selected Dark for all three fixtures in this matrix.

## Default dock transmission

| Scale | QA-D live foreground before | Private foreground before | Private foreground after | Private ink-free before | Private ink-free after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 100% | 9.15% | 5.27% | 5.01% | 16.08% | 18.61% |
| 150% | 7.44% | 4.08% | 4.11% | 16.08% | 18.61% |
| 175% | 2.68% | 1.91% | 1.44% | 16.07% | 18.60% |
| App 2× | 8.49% | 3.35% | 1.91% | 15.98% | 18.55% |

## Stack-equipped dock transmission

| Edge | Scale | Appearance | Foreground before | Foreground after | Ink-free before | Ink-free after |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Bottom | 100% | Light | 15.19% | 19.07% | 15.78% | 19.70% |
| Bottom | 100% | Dark | 15.29% | 17.57% | 15.88% | 18.26% |
| Bottom | 100% | Match | 17.26% | 16.17% | 17.77% | 16.61% |
| Bottom | 150% | Light | 15.21% | 19.09% | 15.57% | 19.71% |
| Bottom | 150% | Dark | 15.31% | 17.64% | 15.88% | 18.26% |
| Bottom | 150% | Match | 17.27% | 16.19% | 17.44% | 16.56% |
| Bottom | 175% | Light | 15.20% | 19.13% | 15.57% | 19.70% |
| Bottom | 175% | Dark | 15.35% | 17.63% | 15.88% | 18.26% |
| Bottom | 175% | Match | 17.27% | 16.23% | 17.44% | 16.45% |
| Bottom | App 2× | Light | 15.24% | 19.12% | 15.56% | 19.69% |
| Bottom | App 2× | Dark | 15.35% | 17.72% | 15.87% | 18.25% |
| Bottom | App 2× | Match | 17.26% | 16.23% | 17.43% | 16.44% |
| Right | 100% | Light | 14.92% | 18.46% | 15.13% | 18.67% |
| Right | 100% | Dark | 14.92% | 17.18% | 15.33% | 17.84% |
| Right | 100% | Match | 16.66% | 15.59% | 17.23% | 16.16% |
| Right | 150% | Light | 14.89% | 18.48% | 15.03% | 18.81% |
| Right | 150% | Dark | 14.95% | 17.19% | 15.44% | 17.79% |
| Right | 150% | Match | 16.79% | 15.66% | 17.38% | 16.21% |
| Right | 175% | Light | 14.88% | 18.46% | 14.98% | 18.76% |
| Right | 175% | Dark | 14.98% | 17.18% | 15.44% | 17.74% |
| Right | 175% | Match | 16.88% | 15.65% | 17.28% | 16.16% |
| Right | App 2× | Light | 14.88% | 18.45% | 14.96% | 18.69% |
| Right | App 2× | Dark | 14.98% | 17.17% | 15.42% | 17.72% |
| Right | App 2× | Match | 16.93% | 15.74% | 17.21% | 16.09% |

## Per-condition brush and V16 measurements

| Dock / scale / appearance / wallpaper | Before brush RGB / opacity / luma / ink | Before V16 | After brush RGB / opacity / luma / ink | After V16 | After model minimum |
| --- | --- | ---: | --- | ---: | ---: |
| bottom-1x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 11.05 / 5.68 / 9.81 | `#F3F6FA` / 61.96% / 0.634 / Light | 9.70 / 9.20 / 8.77 | 8.00 |
| bottom-1x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.48 / 6.91 / 8.46 | `#05070A` / 65.10% / 0.634 / Dark | 11.57 / 12.50 / 12.41 | 6.17 |
| bottom-1x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 10.57 / 7.09 / 8.78 | `#000000` / 63.14% / 0.634 / Dark | 11.92 / 12.82 / 12.69 | 6.26 |
| bottom-1x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 9.00 / 5.00 / 8.32 | `#F3F6FA` / 61.96% / 0.068 / Light | 7.39 / 6.89 / 6.95 | 6.15 |
| bottom-1x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.33 / 8.69 / 11.20 | `#05070A` / 65.10% / 0.068 / Dark | 15.94 / 16.67 / 15.77 | 9.97 |
| bottom-1x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 15.12 / 9.04 / 12.16 | `#090608` / 65.10% / 0.068 / Dark | 15.98 / 16.67 / 15.75 | 9.98 |
| bottom-1x-light-on-busy | `#FCFDFE` / 69.80% / 0.020 / Light | 8.47 / 4.90 / 8.07 | `#F3F6FA` / 61.96% / 0.041 / Light | 6.78 / 6.57 / 6.68 | 5.99 |
| bottom-1x-dark-on-busy | `#141A24` / 69.80% / 0.093 / Dark | 15.25 / 8.91 / 11.72 | `#05070A` / 65.10% / 0.041 / Dark | 16.87 / 17.21 / 16.10 | 10.52 |
| bottom-1x-match-on-busy | `#000001` / 56.86% / 0.093 / Dark | 17.08 / 9.59 / 13.69 | `#000001` / 63.14% / 0.041 / Dark | 17.40 / 17.62 / 16.53 | 10.98 |
| bottom-1.5x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.96 / 5.67 / 9.79 | `#F3F6FA` / 61.96% / 0.635 / Light | 9.55 / 9.16 / 8.71 | 8.00 |
| bottom-1.5x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.62 / 6.92 / 8.49 | `#05070A` / 65.10% / 0.635 / Dark | 11.72 / 12.54 / 12.52 | 6.17 |
| bottom-1.5x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 10.79 / 7.10 / 8.85 | `#000000` / 63.14% / 0.635 / Dark | 12.12 / 12.95 / 12.81 | 6.26 |
| bottom-1.5x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 8.94 / 5.00 / 8.24 | `#F3F6FA` / 61.96% / 0.068 / Light | 7.29 / 6.87 / 6.85 | 6.15 |
| bottom-1.5x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.39 / 8.69 / 11.36 | `#05070A` / 65.10% / 0.068 / Dark | 16.06 / 16.71 / 15.82 | 9.97 |
| bottom-1.5x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 15.23 / 9.07 / 12.28 | `#090608` / 65.10% / 0.068 / Dark | 16.07 / 16.72 / 15.84 | 9.98 |
| bottom-1.5x-light-on-busy | `#FCFDFE` / 69.80% / 0.017 / Light | 8.55 / 4.91 / 8.07 | `#F3F6FA` / 61.96% / 0.043 / Light | 6.85 / 6.62 / 6.68 | 5.99 |
| bottom-1.5x-dark-on-busy | `#141A24` / 69.80% / 0.105 / Dark | 15.20 / 8.89 / 11.72 | `#05070A` / 65.10% / 0.043 / Dark | 16.84 / 17.12 / 16.10 | 10.52 |
| bottom-1.5x-match-on-busy | `#000001` / 56.86% / 0.105 / Dark | 17.04 / 9.59 / 13.69 | `#000001` / 63.14% / 0.043 / Dark | 17.31 / 17.62 / 16.53 | 10.98 |
| bottom-1.75x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.97 / 5.67 / 9.79 | `#F3F6FA` / 61.96% / 0.639 / Light | 9.63 / 9.16 / 8.71 | 8.00 |
| bottom-1.75x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.59 / 6.93 / 8.49 | `#05070A` / 65.10% / 0.639 / Dark | 11.69 / 12.54 / 12.51 | 6.17 |
| bottom-1.75x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 10.71 / 7.13 / 8.85 | `#000000` / 63.14% / 0.639 / Dark | 12.04 / 12.95 / 12.81 | 6.26 |
| bottom-1.75x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 8.94 / 4.99 / 8.26 | `#F3F6FA` / 61.96% / 0.069 / Light | 7.32 / 6.82 / 6.89 | 6.15 |
| bottom-1.75x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.34 / 8.73 / 11.36 | `#05070A` / 65.10% / 0.069 / Dark | 16.06 / 16.79 / 15.82 | 9.97 |
| bottom-1.75x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 15.19 / 9.09 / 12.24 | `#090608` / 65.10% / 0.069 / Dark | 16.06 / 16.79 / 15.86 | 9.98 |
| bottom-1.75x-light-on-busy | `#FCFDFE` / 69.80% / 0.017 / Light | 8.57 / 4.90 / 8.07 | `#F3F6FA` / 61.96% / 0.044 / Light | 6.86 / 6.56 / 6.69 | 6.00 |
| bottom-1.75x-dark-on-busy | `#141A24` / 69.80% / 0.188 / Dark | 15.09 / 8.91 / 11.72 | `#05070A` / 65.10% / 0.044 / Dark | 16.83 / 17.22 / 16.10 | 10.49 |
| bottom-1.75x-match-on-busy | `#000001` / 56.86% / 0.188 / Dark | 17.03 / 9.60 / 13.69 | `#000001` / 63.14% / 0.044 / Dark | 17.29 / 17.62 / 16.51 | 10.98 |
| bottom-2x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.99 / 5.65 / 9.79 | `#F3F6FA` / 61.96% / 0.646 / Light | 9.70 / 9.10 / 8.68 | 8.00 |
| bottom-2x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.56 / 6.99 / 8.51 | `#05070A` / 65.10% / 0.646 / Dark | 11.66 / 12.58 / 12.52 | 6.17 |
| bottom-2x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 10.71 / 7.17 / 8.88 | `#000000` / 63.14% / 0.646 / Dark | 12.00 / 12.96 / 12.81 | 6.26 |
| bottom-2x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 9.00 / 4.98 / 8.22 | `#F3F6FA` / 61.96% / 0.070 / Light | 7.34 / 6.82 / 6.84 | 6.15 |
| bottom-2x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.36 / 8.75 / 11.39 | `#05070A` / 65.10% / 0.070 / Dark | 16.01 / 16.80 / 15.86 | 9.97 |
| bottom-2x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 15.12 / 9.09 / 12.33 | `#090608` / 65.10% / 0.070 / Dark | 16.02 / 16.80 / 15.88 | 9.90 |
| bottom-2x-light-on-busy | `#FCFDFE` / 69.80% / 0.014 / Light | 8.63 / 4.90 / 8.07 | `#F3F6FA` / 61.96% / 0.044 / Light | 6.93 / 6.57 / 6.69 | 6.00 |
| bottom-2x-dark-on-busy | `#141A24` / 69.80% / 0.188 / Dark | 15.05 / 8.91 / 11.70 | `#05070A` / 65.10% / 0.044 / Dark | 16.72 / 17.21 / 16.08 | 10.49 |
| bottom-2x-match-on-busy | `#000001` / 56.86% / 0.188 / Dark | 16.90 / 9.59 / 13.58 | `#000001` / 63.14% / 0.044 / Dark | 17.19 / 17.62 / 16.46 | 10.98 |
| right-1x-light-on-light | `#FCFDFE` / 69.80% / 0.392 / Light | 10.28 / 5.59 / 9.70 | `#F3F6FA` / 61.96% / 0.667 / Light | 8.81 / 8.87 / 8.51 | 8.07 |
| right-1x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 11.74 / 7.13 / 8.74 | `#05070A` / 65.10% / 0.667 / Dark | 13.10 / 13.03 / 12.75 | 6.07 |
| right-1x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 12.40 / 7.46 / 9.23 | `#000000` / 63.14% / 0.667 / Dark | 13.57 / 13.43 / 13.13 | 6.16 |
| right-1x-light-on-dark | `#FCFDFE` / 69.80% / 0.025 / Light | 8.31 / 4.90 / 8.09 | `#F3F6FA` / 61.96% / 0.075 / Light | 6.57 / 6.56 / 6.68 | 6.22 |
| right-1x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 15.53 / 8.91 / 11.67 | `#05070A` / 65.10% / 0.075 / Dark | 17.19 / 17.22 / 16.11 | 9.84 |
| right-1x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 16.53 / 9.31 / 12.66 | `#090608` / 65.10% / 0.075 / Dark | 17.22 / 17.25 / 16.15 | 9.79 |
| right-1x-light-on-busy | `#FCFDFE` / 69.80% / 0.000 / Light | 7.83 / 4.67 / 7.64 | `#F3F6FA` / 61.96% / 0.026 / Light | 6.07 / 5.90 / 6.17 | 5.80 |
| right-1x-dark-on-busy | `#141A24` / 69.80% / 0.479 / Dark | 16.45 / 9.34 / 12.78 | `#05070A` / 65.10% / 0.026 / Dark | 17.88 / 18.12 / 16.83 | 11.00 |
| right-1x-match-on-busy | `#000001` / 56.86% / 0.479 / Dark | 18.24 / 9.89 / 14.90 | `#000001` / 63.14% / 0.026 / Dark | 18.34 / 18.59 / 17.15 | 11.63 |
| right-1.5x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.24 / 5.58 / 9.71 | `#F3F6FA` / 61.96% / 0.672 / Light | 8.79 / 8.83 / 8.58 | 8.07 |
| right-1.5x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 11.84 / 7.15 / 8.69 | `#05070A` / 65.10% / 0.672 / Dark | 13.20 / 13.09 / 12.69 | 6.07 |
| right-1.5x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 12.49 / 7.48 / 9.15 | `#000000` / 63.14% / 0.672 / Dark | 13.68 / 13.54 / 13.00 | 6.16 |
| right-1.5x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 8.31 / 4.90 / 8.12 | `#F3F6FA` / 61.96% / 0.077 / Light | 6.57 / 6.55 / 6.74 | 6.22 |
| right-1.5x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 15.53 / 8.91 / 11.61 | `#05070A` / 65.10% / 0.077 / Dark | 17.19 / 17.24 / 16.01 | 9.84 |
| right-1.5x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 16.50 / 9.31 / 12.59 | `#090608` / 65.10% / 0.077 / Dark | 17.22 / 17.27 / 16.05 | 9.79 |
| right-1.5x-light-on-busy | `#FCFDFE` / 69.80% / 0.000 / Light | 7.61 / 4.64 / 7.70 | `#F3F6FA` / 61.96% / 0.038 / Light | 5.81 / 5.80 / 6.22 | 5.94 |
| right-1.5x-dark-on-busy | `#141A24` / 69.80% / 0.638 / Dark | 16.81 / 9.40 / 12.65 | `#05070A` / 65.10% / 0.038 / Dark | 18.23 / 18.24 / 16.80 | 10.53 |
| right-1.5x-match-on-busy | `#000001` / 56.86% / 0.638 / Dark | 18.69 / 9.94 / 14.89 | `#000001` / 63.14% / 0.038 / Dark | 18.69 / 18.71 / 17.13 | 11.14 |
| right-1.75x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.25 / 5.57 / 9.72 | `#F3F6FA` / 61.96% / 0.669 / Light | 8.76 / 8.82 / 8.59 | 8.07 |
| right-1.75x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 11.82 / 7.15 / 8.61 | `#05070A` / 65.10% / 0.669 / Dark | 13.18 / 13.10 / 12.59 | 6.07 |
| right-1.75x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 12.49 / 7.48 / 9.07 | `#000000` / 63.14% / 0.669 / Dark | 13.65 / 13.56 / 12.99 | 6.16 |
| right-1.75x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 8.31 / 4.90 / 8.13 | `#F3F6FA` / 61.96% / 0.076 / Light | 6.57 / 6.56 / 6.76 | 6.22 |
| right-1.75x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 15.53 / 8.91 / 11.59 | `#05070A` / 65.10% / 0.076 / Dark | 17.19 / 17.22 / 16.01 | 9.84 |
| right-1.75x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 16.50 / 9.31 / 12.52 | `#090608` / 65.10% / 0.076 / Dark | 17.22 / 17.25 / 16.02 | 9.79 |
| right-1.75x-light-on-busy | `#FCFDFE` / 69.80% / 0.000 / Light | 7.61 / 4.68 / 7.76 | `#F3F6FA` / 61.96% / 0.045 / Light | 5.81 / 5.90 / 6.29 | 6.00 |
| right-1.75x-dark-on-busy | `#141A24` / 69.80% / 0.638 / Dark | 16.81 / 9.34 / 12.52 | `#05070A` / 65.10% / 0.045 / Dark | 18.23 / 18.11 / 16.74 | 10.49 |
| right-1.75x-match-on-busy | `#000001` / 56.86% / 0.638 / Dark | 18.69 / 9.88 / 14.76 | `#000001` / 63.14% / 0.045 / Dark | 18.70 / 18.57 / 17.00 | 10.83 |
| right-2x-light-on-light | `#FCFDFE` / 69.80% / 0.381 / Light | 10.25 / 5.57 / 9.73 | `#F3F6FA` / 61.96% / 0.665 / Light | 8.82 / 8.82 / 8.60 | 8.07 |
| right-2x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 11.82 / 7.15 / 8.59 | `#05070A` / 65.10% / 0.665 / Dark | 13.18 / 13.10 / 12.57 | 6.07 |
| right-2x-match-on-light | `#000000` / 56.86% / 0.939 / Dark | 12.49 / 7.48 / 9.01 | `#000000` / 63.14% / 0.665 / Dark | 13.65 / 13.57 / 12.97 | 6.16 |
| right-2x-light-on-dark | `#FCFDFE` / 69.80% / 0.024 / Light | 8.33 / 4.90 / 8.15 | `#F3F6FA` / 61.96% / 0.075 / Light | 6.59 / 6.57 / 6.78 | 6.22 |
| right-2x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 15.50 / 8.90 / 11.55 | `#05070A` / 65.10% / 0.075 / Dark | 17.17 / 17.19 / 15.98 | 9.84 |
| right-2x-match-on-dark | `#130D10` / 63.14% / 0.168 / Dark | 16.47 / 9.29 / 12.41 | `#090608` / 65.10% / 0.075 / Dark | 17.19 / 17.22 / 15.99 | 9.79 |
| right-2x-light-on-busy | `#FCFDFE` / 69.80% / 0.000 / Light | 7.63 / 4.72 / 7.76 | `#F3F6FA` / 61.96% / 0.051 / Light | 5.83 / 6.06 / 6.29 | 6.06 |
| right-2x-dark-on-busy | `#141A24` / 69.80% / 0.638 / Dark | 16.79 / 9.24 / 12.52 | `#05070A` / 65.10% / 0.051 / Dark | 18.21 / 17.88 / 16.68 | 10.36 |
| right-2x-match-on-busy | `#000001` / 56.86% / 0.638 / Dark | 18.67 / 9.82 / 14.75 | `#000001` / 63.14% / 0.051 / Dark | 18.68 / 18.34 / 16.99 | 10.67 |
| default-bottom-1x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.59 / 6.90 / 10.55 | `#05070A` / 65.10% / 0.636 / Dark | 11.71 / 12.41 / 11.72 | 6.17 |
| default-bottom-1x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.32 / 8.69 / 13.99 | `#05070A` / 65.10% / 0.068 / Dark | 15.97 / 16.67 / 15.56 | 9.97 |
| default-bottom-1.5x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.60 / 6.99 / 10.63 | `#05070A` / 65.10% / 0.642 / Dark | 11.73 / 12.58 / 11.74 | 6.17 |
| default-bottom-1.5x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.36 / 8.75 / 13.98 | `#05070A` / 65.10% / 0.069 / Dark | 16.02 / 16.80 / 15.52 | 9.97 |
| default-bottom-1.75x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.74 / 7.00 / 10.54 | `#05070A` / 65.10% / 0.648 / Dark | 11.84 / 12.70 / 11.72 | 6.17 |
| default-bottom-1.75x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.40 / 8.78 / 14.05 | `#05070A` / 65.10% / 0.071 / Dark | 16.08 / 16.83 / 15.56 | 9.97 |
| default-bottom-2x-dark-on-light | `#141A24` / 69.80% / 0.939 / Dark | 10.77 / 7.01 / 10.54 | `#05070A` / 65.10% / 0.653 / Dark | 11.87 / 12.74 / 11.72 | 6.10 |
| default-bottom-2x-dark-on-dark | `#141A24` / 69.80% / 0.168 / Dark | 14.51 / 8.79 / 13.98 | `#05070A` / 65.10% / 0.072 / Dark | 16.19 / 16.90 / 15.54 | 9.84 |

## Off-screen PNGs

| Scale | Light | Dark | Match over light |
| --- | --- | --- | --- |
| 100% | [Light](bottom-1x-light-on-light.png) | [Dark](bottom-1x-dark-on-dark.png) | [Match](bottom-1x-match-on-light.png) |
| 150% | [Light](bottom-1.5x-light-on-light.png) | [Dark](bottom-1.5x-dark-on-dark.png) | [Match](bottom-1.5x-match-on-light.png) |
| 175% | [Light](bottom-1.75x-light-on-light.png) | [Dark](bottom-1.75x-dark-on-dark.png) | [Match](bottom-1.75x-match-on-light.png) |
| App 2× | [Light](bottom-2x-light-on-light.png) | [Dark](bottom-2x-dark-on-dark.png) | [Match](bottom-2x-match-on-light.png) |

## Verification

The Match regression checks the single sample, uploaded brush, adaptive palette and primary date ink while a tint override is active. The opacity regression checks uniform cap behavior across manual tints and opposite wallpaper extremes. The private probe checks V16, the modeled floor and ink-free transmission, and records the foreground-visible result.

The full suite passed all 413 tests after merging `agent/integration` at `37c4aa8`. The suite and readback ran at below-normal priority on private desktops.

QA-D should recheck the light-fixture Match date at physical 100% and the default dock's ink-free v2 transmission at physical 100%, 150% and 175%, plus app 2? under D4. The foreground-visible v2 crop is kept in the tables because its result depends on the dock artwork and its coverage of the crop.
