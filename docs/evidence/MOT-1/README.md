# MOT-1 Clock open motion

Clock now opens with a 150 ms opacity and scale animation at the default speed. Both keyframes use the existing easing and are queued before the prepared Clock HWND is shown. The existing overlay commit submits the animation and reveal in the same UI turn.

The integration baseline used the shared 180 ms duration. It already queued both keyframes before showing the window. The private capture reproduced the timing overrun against the 170 ms builder gate in four of five trials, with a 176.3 ms median. The probe uses a private thumbnail and did not reproduce the exact 196.9–206.5 ms estimates from the visible QA gate.

## Private-desktop measurements

| Warm open | Baseline estimate | Retimed estimate | Missed-capture gaps after retiming |
| --- | ---: | ---: | ---: |
| 1 | 176.7 ms | 157.1 ms | 4 |
| 2 | 175.9 ms | 158.3 ms | 6 |
| 3 | 155.8 ms | 155.2 ms | 3 |
| 4 | 176.3 ms | 153.1 ms | 4 |
| 5 | 177.4 ms | 148.7 ms | 4 |
| Median | 176.3 ms | 155.2 ms | |

All five retimed opens met the 170 ms gate. The estimator found zero confirmed stutter gaps. The [baseline trace](baseline.json) and [retimed trace](clock-open.json) include the projection samples, threshold crossings and unverified capture gaps.

Each run used a temporary Clock-only profile at 100% animation speed with seconds disabled. The probe attached its GUI thread to a never-activated Windows desktop, waited for Clock to finish closing, and posted `WM_HOTKEY` to its own recovery window. It fenced DWM, stamped samples with distinct vblank times, and read a Clock thumbnail over a neutral plate via `PrintWindow(PW_RENDERFULLCONTENT)`. The vblank period was 6.94 ms. The existing QA estimator projected frames between the initial and final pixels, then used the configured Bézier to estimate full duration from the interpolated 2% and 98% crossings.

The regression tests cover the 150 ms duration, speed scaling, disabled animation, both keyframes preceding the reveal, and the shared fade duration for other overlays and Clock close. The island morph, stack fan and hover/press paths retain their existing timing code. The QA lane should rerun the visible C11 Clock-open gate and check frame continuity where the private readback missed refreshes.

| Mode | 1× | 1.5× | 2× |
| --- | --- | --- | --- |
| Light | [298 × 192](clock-light-1x.png) | [447 × 288](clock-light-1.5x.png) | [596 × 384](clock-light-2x.png) |
| Dark | [298 × 192](clock-dark-1x.png) | [447 × 288](clock-dark-1.5x.png) | [596 × 384](clock-dark-2x.png) |
