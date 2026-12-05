# Island, Clock, and performance rechecks on 8cd5c30

## Island and stack function

The four pill/notch round trips kept the same Island HWND. The notch and return had a zero-pixel top gap. The pill gaps were 12, 18, 21, and 24 px at Windows 100%, 150%, 175%, and app 2× respectively. The lower radius was 18 DIP at every scale. [Geometry and round trips](../shape/shape.json)

The stack fan completed open and close in **153.0 ms** and **163.1 ms**, respectively, on a 150 ms target. The 120–180 ms C9 bound is unchanged. Create, rename, reorder, scratch-member launch, and delete also passed. [Fan and stack lifecycle](../stack/live.json)

## Motion

All four legacy v2 Clock motion checks passed under D20/D23 with zero confirmed stutters. The island morph was measured separately with DWM-flushed samples of the same HWND's changing geometry. The first open estimated **200.6580112417974 ms**, above the 196.7 ms comparison, while close estimated **169.76025178095816 ms**. This island comparison supplements the historical Clock-based v2 motion row. [Raw motion traces](result.json) · [Clock open](review/open.gif) · [Island open](review/island-open.gif)

| Clock transition | Estimated duration, ms | Unverified capture gaps |
|---|---:|---:|
| Open | 185.84007122804127 | 5 |
| Close | 169.34251176689764 | 4 |
| Hover | 139.93464961071942 | 4 |
| Press | 131.43302190973853 | 4 |

The live island comparison exceeded 196.7 ms on two of four opening samples and one of four closing samples. All runs reached the expected geometry with the same HWND and had zero confirmed stutters. The repeats also retain the v2 frame-difference projection used in the previous acceptance round. Its estimates use image changes across the resizing panel. [Repeat 1](../island-repeat-1/result.json) · [Repeat 2](../island-repeat-2/result.json) · [Repeat 3](../island-repeat-3/result.json)

| Island observation | Geometry open, ms | Geometry close, ms | Raster projection open / close, ms |
|---|---:|---:|---:|
| Initial | 200.6580112417974 | 169.76025178095816 | — |
| Repeat 1 | 175.5791875219665 | 175.62778478267413 | 224.5629118204743 / 209.51348460290248 |
| Repeat 2 | 209.53458407487378 | 202.50539385254703 | 263.93124092001966 / 188.68619247519587 |
| Repeat 3 | 182.0621789592246 | 178.00578298572154 | 236.34572249105594 / 183.85573010351692 |

## C12

Idle CPU was **0.1414415214183644%**, working set was **151.05078125 MiB**, and the median of ten warm opens was **285.11305002029985 ms**. Windows job accounting ran over 20.02263000002131 s after six seconds of settle. One warm trial measured 612.9951999755576 ms. The GOAL's warm-open verdict uses the median. [Per-process and warm-open samples](result.json)
