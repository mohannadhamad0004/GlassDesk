# I1-P3 volume onset during island morphs

## Baseline and fix

QA-D's live input on `9390876` found three mid-morph onsets at 168.9–174.8 ms. A follow-up that accepted moving bar geometry still saw two early-opening misses at 199.9 and 210.2 ms. [QA-D criterion 5](../../final/criteria.md) · [QA-D C5 trace](../../final/v3-9390876/levels/README.md)

At the `939b41b` baseline, a queued press 40 ms into a Media resize selected Levels in the same tick, but started at the last drawn 270 × 58 frame. The geometry at the time of the press was 288 × 62. When Levels was already selected, a second press only reset the hide timer. The 120 ms easing started again from the still-moving bar once the endpoint reported the new level. Island morph frames also blocked the Tk thread in DWM for up to 20.03 ms in the private baseline. Early-opening repeated presses took 141.21–194.02 ms to reach the HWND readback threshold in that run. [Baseline rows](baseline.csv)

The host now samples and replaces the in-flight geometry on the show tick. Island placement yields to the Tk message loop after submitting the frame. If Levels already owns the target, the key redraws that panel and keeps the geometry timer running. During a volume morph, the bar eases over two nominal frames from its current value. A response delivered after time has already elapsed can advance by one frame for the first paint. The key timestamp preserves this behavior when its endpoint response arrives just after the morph. The hide deadline is still anchored to the most recent input.

## Private desktop procedure

Run `python docs/evidence/I1-P3/private_trace.py 10` from the repository root. The probe launches a below-normal process on a separate Windows desktop and never switches the input desktop. It uses the production volume-key observer, audio worker, shared UI queue at its 25 ms poll interval, Levels panel, island host and composed HWND. A stand-in Media panel supplies the collapsed geometry. The probe injects key data into the observer and simulates endpoint notification delivery approximately 35 ms later. It makes no system volume or brightness writes.

The measured press occurs at 0%, 30%, 60% or 90% of the nominal 180 ms morph. The collapse cases reopen Levels while it is collapsing toward Media. In the opening cases the bar starts at 78%, a setup notification requests 80%, and the measured press changes it to 82%. The first request on a fresh private host and the request after the previous hide serve as controls. The poll records the show/redraw request, host retarget, first qualifying panel paint and hide timer expiry. A separate private-desktop thread records the first HWND readback showing the bar, or crossing 81% for the repeated-opening cases. Hide is measured from the actual key observation to timer expiry and the start of the collapse. The first post-expiry compositor frame is a separate measurement.

The baseline used the original observer variant that required matching geometry bounds before and after each capture. The final observer accepts changing bounds and uses the wider width for the opening-bar threshold, so the 80% setup value cannot satisfy it. The baseline startup control began while the initial island fade could still be active. The final startup control starts once the HWND is ready. Baseline and final rows identify the native renderer used.

## Final private desktop trace

All 40 collapse retargets and all 40 repeated opening presses met the 110 ms
HWND onset target. Both controls met the same target. Each hide expiry was
within one 16 ms frame of the 1,500 ms deadline. [Individual trials](final.csv)

All times are in milliseconds from the measured key. A dash in the retarget
column means the show request repainted the existing Levels morph.

| Case | Phase | Presses | Latest show | Latest retarget | Latest paint | Worst onset | Hide range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First after start | — | 1 | 30.98 | 31.15 | 31.68 | 61.28 | 1509.43 |
| After hide | — | 1 | 15.47 | 15.59 | 16.12 | 26.40 | 1512.77 |
| Collapse retarget | 0% | 10 | 15.63 | 15.74 | 16.65 | 32.57 | 1506.21–1510.24 |
| Collapse retarget | 30% | 10 | 25.74 | 25.85 | 26.52 | 40.60 | 1500.47–1515.12 |
| Collapse retarget | 60% | 10 | 20.89 | 20.92 | 21.51 | 37.62 | 1510.30–1513.66 |
| Collapse retarget | 90% | 10 | 29.11 | 29.22 | 29.97 | 43.74 | 1503.30–1513.43 |
| Repeated while opening | 0% | 10 | 31.75 | — | 80.74 | 109.35 | 1505.49–1510.28 |
| Repeated while opening | 30% | 10 | 27.54 | — | 59.68 | 75.13 | 1501.60–1514.65 |
| Repeated while opening | 60% | 10 | 19.64 | — | 69.05 | 85.88 | 1509.03–1514.02 |
| Repeated while opening | 90% | 10 | 29.23 | — | 61.53 | 75.81 | 1502.53–1510.48 |

The latest geometry retarget was 0.17 ms after its show request.
The regression test checks the exact interpolated geometry and cancellation of
the previous timer on the same queue drain.

## Regression coverage and QA handoff

The complete suite passed on a private desktop at below-normal priority.
It ran 416 tests in 115.714 s. This includes the same-HWND pill/notch
geometry, Media, and stack-fan tests and the two new levels onset tests.

QA should repeat the physical volume-key sequence on the display, including
the first press after launch, repeated presses during opening, and a press
during collapse. Confirm visible onset within 150 ms, real bar tracking,
Windows flyout behavior and expiry from the last input. Check a same-HWND
pill/notch round trip, Media on return, and stack-fan open and close. The
private run has 0.65 ms of margin on its slowest repeated press against the
110 ms target. Physical input delivery and display capture remain to be verified.
