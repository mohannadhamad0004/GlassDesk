# I1-P4 repeated volume-key repaint

On the original path, a repeated key retained the previous fill and requested a redraw. At full size, that request only invalidated the HWND. The endpoint event then started another ease from the preceding fill. QA-D recorded one key reaching the UI in 2.1 ms, its endpoint reaching the UI in 3.9 ms, and the first qualifying paint at 130.5 ms. Another key took 117.0 ms to reach the UI and painted at 117.9 ms. QA's source data is on `agent/v3-qa-d` under `docs/final/v3-a720d35/levels-events/` and `levels-mid/`.

The fix submits the predicted fill on the repeated key's UI tick, including at unchanged bounds. The endpoint confirms or corrects that frame without moving the hide deadline. A matching older callback cannot erase a later prediction while its own readback is pending. Queued hardware volume input is serviced before the next island morph frame and during a short poll while Levels is visible. The island uses the shared UI queue and submits frames without waiting for the compositor.

## Repeated keys on a private desktop

Each trial drove 78% → 80% → 82% with two volume-up events. The second press's composed frame qualified at 81% fill, half of its two-point step. The fixed source is `614b446`, with the implementation later merged with `agent/integration`. The baseline source is `20fe577`.

| Second key phase | Trials | Baseline key → UI | Fixed key → UI | Fixed key → paint submitted | Baseline key → composed fill | Fixed key → composed fill |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Start of opening | 8 | 29.23–38.23 ms | 0.67–14.82 ms | 1.61–16.41 ms | 57.27–75.64 ms | 13.75–44.02 ms |
| 20% of opening | 8 | 1.47–3.97 ms | 1.16–3.52 ms | 2.10–4.78 ms | 44.13–64.33 ms | 12.63–33.93 ms |
| 40% of opening | 7 | 1.84–3.61 ms | 1.62–3.44 ms | 2.90–4.85 ms | 46.91–67.07 ms | 14.67–19.26 ms |
| Full size | 7 | 22.51–26.58 ms | 5.18–6.80 ms | 6.37–8.51 ms | 64.46–85.24 ms | 15.79–34.52 ms |
| Within acceptance limit | 30 | 15/30 | **30/30** | | 13/30 | **30/30** |

The key-to-UI limit is 20 ms and the composed-fill limit is 60 ms. Fixed trials expired 1500.64–1514.99 ms after the second key. The final fill value matched the supplied endpoint in all 30 trials.

## Primary onset matrix

| Phase | Trials | Baseline key → composed popup | Fixed key → composed popup | 150 ms gate |
| --- | ---: | ---: | ---: | ---: |
| First after startup | 3 | 42.21–60.94 ms | 24.49–47.50 ms | 3/3 |
| After hide | 21 | 10.03–61.06 ms | 13.23–61.64 ms | 21/21 |
| Before the mid-morph case | 3 | 9.23–41.99 ms | 11.72–43.95 ms | 3/3 |
| Reopen during collapse | 3 | 10.59–41.89 ms | 45.22–47.58 ms | 3/3 |

Both runs passed 30/30 primary onsets. Primary hide timers expired 1501.02–1515.88 ms from the last key on the baseline and 1500.99–1514.86 ms with the fix.

The harness resets the panel's cached reading for startup trials while the synthetic watcher stays warm. The automated regression separately exercises a blocked initial volume read. Morph tests cover the 150 ms deadline and the final geometry snap. In the trace, `motion_target_ms` measures the first placement at the final dimensions from the morph request. The placement can precede the deadline because the preexisting geometry snaps inside the final two pixels.

## Trace and visual evidence

- [Fixed trace](fixed.csv) and [baseline trace](baseline.csv) include UI delivery, endpoint emission and delivery, qualifying paint start and submission, actual morph phase, the composed frame timestamp, hide, and final endpoint error. `phase=100` schedules the second key after settlement. The start-of-opening case sends it as soon as the first morph submission returns.
- [Private trace runner](private_trace.py) uses the production key observer, Tk action queue, Levels renderer and native composition surface. The Windows capture pool reads the window's visual tree on an inactive desktop. The pixel detector normalizes accent fill against each captured frame's own card width. Primary frames qualify at 75% fill, below either endpoint in the fixture. The runner invokes the key observer and supplies endpoint events directly. The real display, brightness and volume are untouched.

| Theme | 1× | 1.5× | 2× |
| --- | --- | --- | --- |
| Light | [PNG](levels-repeat-light-1x.png) | [PNG](levels-repeat-light-1.5x.png) | [PNG](levels-repeat-light-2x.png) |
| Dark | [PNG](levels-repeat-dark-1x.png) | [PNG](levels-repeat-dark-1.5x.png) | [PNG](levels-repeat-dark-2x.png) |

The PNGs show the 82% repeat frame using the off-screen software renderer. Display QA still needs to rerun the size-aware two-key case, primary onsets and hides using real Windows input and endpoint delivery, including firmware WMI brightness. The fixture measures native composition but cannot reproduce the live machine's desktop workload or physical presentation timing.
