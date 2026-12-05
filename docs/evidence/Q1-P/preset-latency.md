# Q1-P Quick Setup preset latency

All 11 windows changed in every trial. Each value is the click-to-settled time in milliseconds for the last measured window. Every card met the private-desktop targets of a median at or below 220 ms and a maximum at or below 270 ms.

| Card | Baseline trials (ms) | Baseline median / max | Standalone candidate trials (ms) | Candidate median / max |
| --- | --- | ---: | --- | ---: |
| Clear glass | 259.3, 265.6, 271.7, 251.2, 258.4 | 259.3 / 271.7 | 88.3, 79.1, 77.2, 80.6, 95.6 | 80.6 / 95.6 |
| Frosted | 273.4, 270.4, 247.7, 258.2, 259.7 | 259.7 / 273.4 | 109.3, 95.5, 79.1, 87.5, 110.7 | 95.5 / 110.7 |
| Minimal | 261.1, 264.1, 247.7, 254.7, 271.2 | 261.1 / 271.2 | 132.7, 92.5, 95.7, 88.9, 83.9 | 92.5 / 132.7 |
| Vibrant | 257.7, 267.3, 253.5, 264.7, 251.1 | 257.7 / 267.3 | 92.0, 74.0, 83.2, 96.9, 98.4 | 92.0 / 98.4 |
| Match wallpaper | 252.0, 252.8, 244.0, 267.8, 257.7 | 252.8 / 267.8 | 196.4, 85.9, 84.3, 116.2, 89.4 | 89.4 / 196.4 |

The connected Settings run also updated all 11 windows in all 25 trials. Its card medians were 99.1, 81.4, 102.3, 106.2 and 102.8 ms in table order. The connected maximum was 213.3 ms on the first Match wallpaper trial.

## Measurement

- The baseline was `1ddb117`. The standalone candidate used the Q1-P changes on `fd68aa7`. Both used private Windows desktops at 100% DPI and an isolated profile. Qt Test clicked the actual cards. Each measured click started from Frosted, with Minimal as the starting preset for Frosted.
- A separate process read DWM thumbnails of the Settings caption and the dock, island, clock, date, calendar, battery, performance, network, music and search windows. The first of two consecutive samples matching the final region marked the settled time. The sampler used the RGB thresholds from `tools/qa/live_batch.py` on the thumbnail regions. The probe directed ordinary save notifications to its own overlay on both builds.
- The baseline Settings caption settled in 244.0–273.4 ms. The standalone candidate caption settled in 5.6–52.0 ms. Updating the tone on the existing Mica backdrop left a DWM color transition. Recreating the backdrop in the same dispatch removed that transition in the readback and restored backdrop type 2.
- The standalone candidate finished all 25 profile writes in 6.0–9.9 ms after clicking. The regression holds the write open and verifies that the overlay still styles and repaints all test surfaces in a single UI-queue pass. It also verifies that save completion leaves the applied preset in place and that a late acknowledgement cannot undo a newer preview.

## Physical-display QA

- Re-run C3 against the original 300 ms acceptance bound on the combined integration build.
- Recheck FIX-2 caption glyphs, maximize, restore, and Snap Layouts at 100%, 150%, 175%, and app 2×. Repeat the active Settings Mica backdrop type 2 and RGB-shift check with both wallpaper fixtures.
