# C5 level popup acceptance on dcd8570

**FAIL.** Two of three size-aware same-direction second presses exceeded the unchanged 150 ms limit on the live `src/island_host.py` and `src/island_panels/levels.py` path. In each pair, SendInput raised the Windows endpoint from 78% to 80% and then 82%. The observer sampled the accent fill using the current Island dimensions. The second press followed the first visible change by 12.461100006476045, 11.554399970918894, and 13.531399890780449 ms. [Follow-up raw samples and readback](../levels-mid/result.json)

| Same-direction pair | Second response, ms | 150 ms verdict |
|---|---:|---|
| 1 | 156.85550007037818 | FAIL |
| 2 | 125.15829992480576 | PASS |
| 3 | 151.93060005549341 | FAIL |

**30-press matrix PASS.** All 30 onsets met 150 ms. The three first-after-start readings were 32.8, 37.3, and 31.2 ms. The slowest of 21 after-hide readings was 71.2 ms. The three second presses in the mid-morph pairs measured 109.98670000117272, 115.27349997777492, and 114.10369991790503 ms. Tracking error on 24 settled volume readings was at most 0.450001192092897 percentage points against the actual endpoint. [Matrix and samples](result.json) · [Computed verdict](verdict.json)

**Last-key hide PASS.** All 27 timer callbacks returned to Media, with delays of 1486.3433999707922 to 1514.9246000219136 ms after the last recorded key. The existing I1-P2 observation window is 1500 ms ±16 ms. The corresponding compositor collapse samples for the three first presses were 1506.0, 1529.4, and 1543.5 ms. [Timer and frame traces](result.json) · [I1-P2 observation window](../../../evidence/I1-P2/trace.md)

**WMI brightness PASS.** A WMI write changed brightness from 76% to 77%, the popup appeared in 82.3 ms, and the visible bar read 76.36%. Brightness restored to 76% and volume to 78% unmuted. The Windows volume flyout appeared over the lower screen at the 150.4 ms sample and was gone at 2500.5 ms. The WMI probe exercises the brightness update from Windows; the hardware Fn-key path was outside the available synthetic input. [Brightness](../levels-base/result.json) · [Native flyout present](../levels-base/windows-volume-bottom-0.15s.png) · [Dismissed](../levels-base/windows-volume-bottom-2.5s.png)

The first attempt used QA-D's two-argument observer on the new three-argument callback and raised a TypeError. Its traces include the old hard-coded `a720d35` label in the original matrix. The corrected run forwarded the prediction step and recorded the actual checkout SHA. The final scoring run also uses the shared SendInput driver for native key and pointer input. [Invalid matrix and exception](../invalid-trace/levels/app-0.txt) · [Invalid follow-up and exception](../invalid-trace/levels-mid/app-0.txt)
