# ISL-M island morph evidence

The probe ran the production Tk loop, Media and Levels painters, and Windows composition surface on a private desktop at below-normal priority. The desktop was never activated. It used a fixed display area at 1× and animation speed 100%. Media open and close alternated on the same island window. The probe left the real display, system volume, and brightness alone.

## Results

| Measure | Trials | Range | Limit |
| --- | ---: | ---: | ---: |
| Estimated Media open | 10/10 | 158.2–168.3 ms | ≤170 ms |
| Estimated Media close | 10/10 | 157.1–164.0 ms | ≤170 ms |
| Same-direction updated bar | 40/40 | 45.3–48.1 ms | ≤110 ms |
| Opposite-direction updated bar | 40/40 | 46.1–63.6 ms | ≤110 ms |
| Last-input hide | 80/80 | 1500.07–1515.04 ms | 1500 ms ±16.7 ms |

The first glyph and bar submission after the follow-up took 0.43–2.31 ms across the 80 presses. The full suite passed 419 tests, including regressions for first-frame content, deadline-relative scheduling, and the final texture resize.

## Trace tables

- [Morph trials](morph-trials.csv) lists the first frame return, exact target placement, and estimated duration for each opening and closing.
- [Morph frames](morph-frames.csv) records each native placement with its start and end times from the request and its width and height in DIP. The full-duration estimate projects the geometry onto the path from compact to expanded, interpolates the 2% and 98% crossings, then divides by the same Bézier time fraction used by the QA motion observer.
- [Press trials](press-trials.csv) records the scheduled phase, actual request offset, first glyph and bar submission, updated bar onset, and timer expiry from the follow-up press. Same-direction trials follow the start of a Levels open. Opposite-direction trials reopen Levels while its close toward Media is in flight.
- [Press frames](press-frames.csv) records each qualifying composition submission after the follow-up. The probe feeds `volume_pressed` a warmed 60% value and delivers a controlled 62% endpoint update 30 ms after the follow-up. It counts the first uploaded fill covering at least 61.8% of the track. Normalizing by track width lets the observer measure the level while the HWND is still resizing.

At the baseline the host placed the start geometry synchronously and used a 180 ms deadline. The private trace reproduced late Tk callbacks and uploads after nominal frame times. The baseline host had no explicit `DwmFlush` in its morph path. At unchanged starting bounds, placement invalidated the surface and left content submission to the queued paint. ISL-M keeps the shared easing and animation-speed scaling, sets a 150 ms island deadline, and processes the pending first-frame paint in the placement tick. It requests 15 ms frames against the morph clock. Once easing reaches 98% and both dimensions are within two physical pixels, it submits the target and avoids a redundant texture resize. The same window is retained through the morph and the Levels renderer uses the current canvas bounds.

These measurements end at native placement or app-side composition submission. QA can rerun the live DWM observer with physical volume keys to verify display presentation and endpoint delivery under the C5 setup.

## First-frame exports

The software renderer produced these PNGs from the first Levels morph frame at the compact 206 × 64 DIP geometry, with a warmed 60% volume reading.

| Theme | 1× | 1.5× | 2× |
| --- | --- | --- | --- |
| Light | [PNG](levels-first-light-1x.png) | [PNG](levels-first-light-1.5x.png) | [PNG](levels-first-light-2x.png) |
| Dark | [PNG](levels-first-dark-1x.png) | [PNG](levels-first-dark-1.5x.png) | [PNG](levels-first-dark-2x.png) |
