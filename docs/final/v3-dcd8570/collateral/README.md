# Island, Clock, stack, and performance on dcd8570

## Island morph

**FAIL at 120–180 ms (7/8). PASS under the 196.7 ms comparison (8/8).** The first repeat's opening estimate was 194.9231957261287 ms in the `src/island_host.py` geometry path. The DWM-flushed observer measured the same HWND within each round trip, using the changing painted window bounds and the same 2% and 98% crossings as QA-D. There were zero confirmed stutters. The trace captures unverified frame gaps separately.

| Live observation | Open, ms | Close, ms | Unverified gaps, open / close |
|---|---:|---:|---:|
| [Initial](result.json) | 162.8104468620365 | 156.49051187620708 | 5 / 4 |
| [Repeat 1](../island-repeat-1/result.json) | 194.9231957261287 | 162.22341887154514 | 5 / 4 |
| [Repeat 2](../island-repeat-2/result.json) | 170.77578651757565 | 146.93949482320477 | 5 / 4 |
| [Repeat 3](../island-repeat-3/result.json) | 154.9535162262099 | 165.5823557232435 | 5 / 5 |

[Initial opening frames](review/island-open.gif) · [Initial closing frames](review/island-close.gif) · [Prior QA-D comparison](../../v3-8cd5c30/collateral/README.md)

## C6 and C9

**C6 PASS.** Four live notch → pill → notch cycles kept the same HWND within each cycle. The two notch states had 0 px top gap and 18 DIP rounded lower corners. Pill gaps were 12, 18, 21, and 24 physical pixels at Windows 100%, 150%, 175%, and app 2× respectively. [Geometry](../shape/shape.json) · [175% corner crop](../shape/175-left-400.png)

**C9 PASS.** Create, rename, reorder, launch the scratch stack member, and delete succeeded. The fan completed both open and close in 155.4 ms, within 120–180 ms. [Stack lifecycle and frames](../stack/live.json)

## v2 Clock motion

**PASS.** Four of four live checks met the existing 103.3–196.7 ms comparison (D20/D23) with zero confirmed stutters. Open, close, and press had five unverified capture gaps each. Hover had six. [Raw timings and frame traces](result.json) · [Clock open frames](review/open.gif)

| Transition | Estimated full duration, ms |
|---|---:|
| Open | 162.06296307835254 |
| Close | 172.87134895871534 |
| Hover | 151.77708876514552 |
| Press | 132.02938718788118 |

## C12

**PASS.** Idle CPU was 0.2438543631429042% over 20.023478100076318 s after a 6 s settle, and the idle process-tree working set was 150.48828125 MiB. Ten warm opens had a 259.99025005148724 ms median. [Windows job accounting and ten raw trials](result.json)
