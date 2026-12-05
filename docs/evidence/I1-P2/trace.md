# I1-P2 level popup timing

Before the fix, an endpoint callback following the first volume key armed a
second 1,500 ms timer. On the baseline at `2728fbe`, the startup press armed
the first timer at 31.95 ms, the endpoint notification arrived at 187.98 ms,
the UI handled it and rearmed the timer at 202.20 ms, and the island began to
collapse at 1702.14 ms.

| Baseline case | Observed key offsets (ms) | Endpoint notification offsets (ms) | Timer arm offsets (ms) | Collapse after last key (ms) |
| --- | --- | --- | --- | ---: |
| First after start | 0.00 | 187.98 | 31.95, 202.20 | 1702.14 |
| After hide | 0.00 | 77.46 | 16.18, 89.00 | 1603.28 |
| Repeated | 0.00, 525.18, 1017.46 | 75.52, 700.08, 1190.31 | 15.80, 110.37, 541.30, 700.37, 1017.62, 1206.07 | 1699.10 |

## Procedure

Run [the probe](private_trace.py) below normal priority. Each repetition uses a
fresh process, a nonswitched private Windows desktop, Tk, and the production
island host, level panel and Win32 surface. It runs one startup trial, one
trial after the previous popup and morph finish, and one three-key sequence.
It feeds synthetic key data to the production volume-key observer and replays
endpoint values through the ctypes Core Audio callback. The startup callback
is delayed about 180 ms to model the cold-endpoint observation. No hardware
level writes or input desktop switches are involved.

The trace records the key observation, entry to the endpoint callback, Tk
timer arms, and the start of the host's collapse morph. Onset is completion
of the first private `PrintWindow` readback containing 30 consecutive accent
pixels in the bar. For each notification, the probe also checks the value
received by the visible panel. The trace uses a 16 ms window on either side
of the 1,500 ms deadline, matching the host's frame interval.

## Isolated private-desktop trace

All 30 trials met the 110 ms onset limit and the 16 ms collapse tolerance.
Every key armed one timer. No endpoint notification in these trials armed a timer.

| Case | Trials | Collapse after last key (ms) | Slowest onset (ms) |
| --- | ---: | ---: | ---: |
| First after start | 10 | 1501.83 to 1514.16 | 102.33 |
| After hide | 10 | 1501.50 to 1514.92 | 61.12 |
| Repeated | 10 | 1507.40 to 1513.03 | 70.34 |

Event offsets are measured from the first key in each trial.

| Run | Case | Keys (ms) | Endpoint notifications (ms) | Timer arms (ms) | First paint (ms) | Readback (ms) | Collapse offset (ms) | Collapse after last key (ms) |
| ---: | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| 1 | First after start | 0.00 | 202.97 | 14.67 | 58.97 | 87.63 | 1505.83 | 1505.82 |
| 1 | After hide | 0.00 | 85.00 | 26.62 | 48.90 | 58.61 | 1510.84 | 1510.84 |
| 1 | Repeated | 0.00, 522.69, 1017.91 | 78.69, 698.13, 1193.07 | 28.11, 538.54, 1018.13 | 47.74 | 52.87 | 2527.30 | 1509.39 |
| 2 | First after start | 0.00 | 188.63 | 31.25 | 64.89 | 85.75 | 1511.20 | 1511.20 |
| 2 | After hide | 0.00 | 72.44 | 28.45 | 47.04 | 52.24 | 1505.45 | 1505.45 |
| 2 | Repeated | 0.00, 525.46, 1016.86 | 90.74, 699.45, 1192.15 | 12.59, 556.72, 1032.75 | 32.85 | 32.90 | 2526.48 | 1509.62 |
| 3 | First after start | 0.00 | 199.39 | 31.20 | 64.78 | 85.05 | 1506.75 | 1506.75 |
| 3 | After hide | 0.00 | 93.25 | 0.23 | 17.86 | 17.31 | 1513.70 | 1513.69 |
| 3 | Repeated | 0.00, 525.07, 1020.09 | 74.65, 700.94, 1195.63 | 31.66, 556.96, 1036.28 | 49.08 | 47.24 | 2532.82 | 1512.73 |
| 4 | First after start | 0.00 | 202.96 | 31.49 | 64.46 | 89.10 | 1512.69 | 1512.69 |
| 4 | After hide | 0.00 | 90.16 | 12.01 | 32.39 | 37.11 | 1501.50 | 1501.50 |
| 4 | Repeated | 0.00, 522.21, 1016.60 | 75.82, 696.96, 1191.32 | 15.94, 538.07, 1048.08 | 48.99 | 41.14 | 2525.17 | 1508.58 |
| 5 | First after start | 0.00 | 184.73 | 32.43 | 66.53 | 87.47 | 1513.78 | 1513.77 |
| 5 | After hide | 0.00 | 78.42 | 25.52 | 48.55 | 49.39 | 1509.79 | 1509.79 |
| 5 | Repeated | 0.00, 525.50, 1018.32 | 76.24, 702.38, 1193.44 | 25.73, 541.84, 1018.48 | 48.73 | 49.12 | 2530.73 | 1512.41 |
| 6 | First after start | 0.00 | 199.38 | 31.72 | 71.84 | 102.33 | 1507.45 | 1507.44 |
| 6 | After hide | 0.00 | 85.99 | 25.72 | 49.42 | 61.12 | 1511.34 | 1511.34 |
| 6 | Repeated | 0.00, 524.85, 1018.59 | 88.57, 701.84, 1194.71 | 27.03, 541.22, 1018.80 | 48.30 | 52.34 | 2531.62 | 1513.03 |
| 7 | First after start | 0.00 | 183.12 | 31.14 | 64.46 | 82.75 | 1511.90 | 1511.89 |
| 7 | After hide | 0.00 | 89.05 | 15.72 | 33.77 | 34.65 | 1514.93 | 1514.92 |
| 7 | Repeated | 0.00, 522.51, 1014.81 | 93.89, 697.04, 1190.20 | 12.41, 538.51, 1046.15 | 33.08 | 37.59 | 2525.49 | 1510.68 |
| 8 | First after start | 0.00 | 185.19 | 14.72 | 49.97 | 80.32 | 1514.16 | 1514.16 |
| 8 | After hide | 0.00 | 91.95 | 12.50 | 32.59 | 39.21 | 1509.37 | 1509.37 |
| 8 | Repeated | 0.00, 525.11, 1018.11 | 93.07, 699.69, 1192.95 | 27.66, 556.85, 1034.06 | 48.74 | 70.34 | 2527.82 | 1509.71 |
| 9 | First after start | 0.00 | 185.55 | 31.01 | 62.63 | 84.55 | 1511.39 | 1511.39 |
| 9 | After hide | 0.00 | 77.20 | 25.12 | 49.03 | 48.76 | 1512.42 | 1512.42 |
| 9 | Repeated | 0.00, 523.83, 1015.81 | 72.33, 699.66, 1192.01 | 14.87, 556.04, 1031.78 | 32.24 | 37.77 | 2526.90 | 1511.09 |
| 10 | First after start | 0.00 | 183.65 | 0.44 | 19.26 | 40.80 | 1501.83 | 1501.83 |
| 10 | After hide | 0.00 | 78.76 | 31.96 | 49.41 | 54.19 | 1511.73 | 1511.73 |
| 10 | Repeated | 0.00, 524.53, 1013.29 | 79.56, 696.06, 1203.76 | 15.36, 540.58, 1045.01 | 32.55 | 39.81 | 2520.69 | 1507.40 |

## Suite results

The full suite ran below normal priority on a private desktop. The branch
ran 411 tests with five failures. A detached checkout of `agent/integration`
at `3f33a82` ran 408 tests with the same five failures. The dock pins, dock
stacks, island style and settings labels tests rejected an unexpected Qt
`QObject::disconnect` warning. The Quick Setup test rejected a QML
`onAdvancedRequested` connection warning. All 19 level-related tests passed.

## Timing under concurrent suite load

In a separate 30-trial run with the full-suite processes active, the slowest
startup readback took 124.81 ms and one after-hide trial began collapse at
1516.76 ms. The other 28 trials met both limits.

## QA handoff

Check the first physical volume key after a fresh launch, a key after hide,
and a held or repeated key on the QA display. Check real level and mute
tracking, the Windows flyout, and brightness hardware and Quick Toggles
sliders. The slider timestamp comes from the start of the existing worker's
committed write. Brightness firmware changes use WMI as the input signal.
WMI may quantize a slider's requested value on real hardware. Windows
endpoint notifications carry no key identifier, so the panel treats the first
volume report following an observed key or slider write as its response,
including when it arrives after hide. A volume key at a limit can produce no
report, leaving that next notification ambiguous.
