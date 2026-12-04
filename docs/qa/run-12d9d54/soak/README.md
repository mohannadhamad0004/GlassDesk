# 30-minute visible interaction soak

Pinned app revision `12d9d5482985a21ccb01a3e328486046dfb52160`.
181 samples over 1800.00 seconds.
Crash False, clean exit True, 0 orphaned windows, restored display True.

| Resource | Whole-run slope per minute | First half | Second half | Leak |
|---|---:|---:|---:|---|
| rss_mib | +0.294 | +0.936 | -0.102 | False |
| gdi | +0.134 | +0.534 | -0.000 | False |
| user | +0.021 | +0.117 | +0.000 | False |
| threads | -0.195 | -0.441 | -0.004 | False |
| windows | +0.003 | +0.013 | -0.000 | False |

A leak requires a whole-run slope above the resource limit and both half-run slopes above half that limit.

| Action | Observed | Failed |
|---|---:|---:|
| dock_hover | 180 | 0 |
| calendar_hover | 179 | 1 |
| music_hover | 180 | 0 |
| music_seek | 178 | 2 |
| search | 180 | 0 |
| overlay_toggle | 180 | 0 |
| widget_drag | 180 | 0 |

[Samples](samples.jsonl) · [Action log](actions.jsonl) · [Results](soak.json) · [Search context capture](search-context.png)
