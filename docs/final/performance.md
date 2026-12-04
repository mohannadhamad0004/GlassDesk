# Performance

Pinned revision `12d9d5482985a21ccb01a3e328486046dfb52160`.

Idle CPU averaged **0.200%** of 16 logical processors over 20.03 seconds after a 6-second settle. Windows job accounting reported **150.75 MiB** total working set.

| Process | Role | Working set (MiB) |
|---|---|---:|
| python.exe | GlassDesk desktop and overlay runtime | 142.72 |
| conhost.exe | Windows console host | 8.02 |

This working set comes from the regular launcher with the dock, island and seven widgets active. The separate Qt Settings window was closed during the idle sample.

Warm open median **411.8 ms** across 10 trials. Cold launch to a stable frame **1393.7 ms**.

Warm samples in milliseconds. 380.1, 322.4, 371.3, 398.0, 323.9, 528.8, 476.0, 511.5, 425.6, 487.3.

## Ten-trial warm open batches

| Revision and run | Median warm open (ms) | Cold start (ms) | Ten warm samples (ms) |
|---|---:|---:|---|
| 12d9d548 initial matrix, TEST-1 load | 286.4 | 1329.9 | 400.9, 286.7, 292.0, 274.6, 269.2, 281.2, 286.0, 310.9, 407.0, 240.3 |
| 12d9d548 corrected matrix, TEST-1 load | 411.8 | 1393.7 | 380.1, 322.4, 371.3, 398.0, 323.9, 528.8, 476.0, 511.5, 425.6, 487.3 |
| 529922f retest after TEST-1 completed | 274.7 | 1383.2 | 276.7, 286.5, 268.8, 280.2, 249.8, 272.8, 264.0, 261.5, 287.6, 298.7 |

C11 uses the post-TEST-1 retest. [Retest measurements](../qa/run-529922f/performance/performance.json).

[Initial benchmark measurements](../qa/run-12d9d54/initial-performance.json)

[Raw performance measurements](../qa/run-12d9d54/summary.json) · [Renderer timing log](../qa/run-12d9d54/logs/performance-render.txt)
