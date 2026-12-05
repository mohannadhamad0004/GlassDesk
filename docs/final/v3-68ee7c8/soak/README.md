# Pinned v3 visible soak

Product `68ee7c8945a74df0ce3584b1ea2f1ae3d66ceac4`. **FAIL**. 1822.1 seconds, 181 resource samples, 15.6 s maximum sample gap. Exit code 0, crash absent, 0 orphan windows.

| Resource | First | Last | Minimum | Maximum | Slope per minute | Leak gate |
|---|---:|---:|---:|---:|---:|---|
| rss_mib | 158.81 | 346.70 | 158.81 | 354.19 | +1.777 | FAIL (limit 0.50) |
| gdi | 105.00 | 183.00 | 105.00 | 189.00 | +0.125 | PASS (limit 0.50) |
| user | 50.00 | 85.00 | 50.00 | 87.00 | +0.069 | PASS (limit 0.50) |
| threads | 28.00 | 37.00 | 28.00 | 59.00 | -0.190 | PASS (limit 0.25) |
| windows | 20.00 | 23.00 | 20.00 | 23.00 | +0.003 | PASS (limit 0.25) |

The leak gate requires the full-run slope above the limit and both half-run slopes above half the limit.

The RAM slopes in the first and second halves were +2.720 and +1.792 MiB/min. Discarding the first two minutes still gives +1.498 MiB/min. A Windows sharing violation stopped the QA observer from acknowledging actions in cycles 176–180. The resource trace continued and GlassDesk exited cleanly. Each v3 action had succeeded at least 28 times before the observer stopped responding. The observer now retries temporary request-file locks.

| Action | Successful | Misses | Frame |
|---|---:|---:|---|
| dock hover | 174 | 6 | — |
| calendar hover | 174 | 6 | — |
| music hover | 175 | 5 | — |
| music seek | 172 | 8 | — |
| search | 176 | 4 | [First cycle](search-context.png) |
| overlay toggle | 180 | 0 | — |
| widget drag | 175 | 5 | — |
| toggles | 30 | 0 | [First cycle](toggles.png) |
| levels | 29 | 1 | [First cycle](levels.png) |
| shelf | 29 | 1 | [First cycle](shelf.png) |
| stack | 28 | 2 | [First cycle](stack.png) |
| badge | 29 | 1 | [First cycle](badge.png) |
| settings | 29 | 1 | [First cycle](settings.png) |

[Resource trace](samples.jsonl) · [Action trace](actions.jsonl) · [Pinned verdict](soak.json)
