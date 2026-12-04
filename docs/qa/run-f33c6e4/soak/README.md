# L4-5 visible stability soak

GlassDesk ran on integration commit `f33c6e4cd29566712269b713a06b2e447a133e9f` for 1,800 seconds at Windows 100% on the assigned Spotlight wallpaper. The harness recorded 181 resource samples. GlassDesk exited gracefully with code 0, with zero crashes and zero orphaned top-level windows. The display readback matched the original settings.

| Metric | Slope per minute | Leak threshold per minute |
|---|---:|---:|
| Working set | +0.317 MiB | +0.500 MiB |
| GDI objects | +0.139 | +0.500 |
| USER objects | +0.012 | +0.500 |
| Threads | −0.186 | +0.250 |
| Top-level windows | +0.003 | +0.250 |

All five metrics passed the stability limits. The working set started at 136.7 MiB and ended at 270.2 MiB. Search and media activity started after the first sample, and the trend check covers the full run.

| Interaction | Verified attempts |
|---|---:|
| Dock hover | 180/180 |
| Calendar hover | 179/180 |
| Music hover | 179/180 |
| Music seek | 179/180 |
| Search typing, row hover, and native menu open/dismiss | 179/180 |
| Overlay hotkey hide/show | 180/180 |
| Clock drag | 121/180 |

The harness delivered targeted `WM_HOTKEY` messages for Ctrl+Alt+F and Ctrl+Alt+G and sent typed characters to the Search edit control. The seek fixture recorded requests made through the app's media worker. Four attempts encountered contention reading the observer file. After one missed seek the Music widget overlapped the Clock's original drag point. The last 58 Clock drag attempts showed no position change. The harness was subsequently updated to place Music away from Clock, confirm the seek target before pressing, and tolerate the read contention.

[Raw resource samples](samples.jsonl) · [Action outcomes](actions.jsonl) · [Seek requests](media-events.txt) · [Search context menu](search-context.png) · [Machine-readable result](soak.json) · [App log](app.txt)

A 30-second follow-up on the same commit verified all seven actions in three cycles using the updated harness. The full-duration stability verdict uses the original 30-minute readings. [Follow-up action outcomes](harness-recheck.jsonl)
