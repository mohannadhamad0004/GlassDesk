# QA-D dock recheck on 9390876

The live product tree matches `93908767609a0953f10ad8cc550ae0a863ec06f6`. Probes that record `3c98c4a` used the QA merge commit with the same `src/` and `contracts/` trees.

## Dock notes and contrast

The dock had no persistent item plates, one divider before the system items, and 6 DIP gaps between hit slots. The stack filled the 40 DIP dock-icon box with four full-colour Shell renders. At Windows 100% the cells are 18 px on a 22 px pitch. The clock used the weight-300 face and the uppercase 11 DIP caption used primary ink.

| Scale | Horizontal light | Horizontal dark | Vertical light | Vertical dark |
|---|---|---|---|---|
| Windows 100% | [PNG](dock/100-light-bottom-light.png) | [PNG](dock/100-dark-bottom-dark.png) | [PNG](dock/100-light-right-light.png) | [PNG](dock/100-dark-right-dark.png) |
| Windows 150% | [PNG](dock/150-light-bottom-light.png) | [PNG](dock/150-dark-bottom-dark.png) | [PNG](dock/150-light-right-light.png) | [PNG](dock/150-dark-right-dark.png) |
| Windows 175% | [PNG](dock175/175-light-bottom-light.png) | [PNG](dock175/175-dark-bottom-dark.png) | [PNG](dock175/175-light-right-light.png) | [PNG](dock175/175-dark-right-dark.png) |
| App 2× at Windows 100% | [PNG](dock/200-app-light-bottom-light.png) | [PNG](dock/200-app-dark-bottom-dark.png) | [PNG](dock/200-app-light-right-light.png) | [PNG](dock/200-app-dark-right-dark.png) |

All 34 repeat conditions and all eight physical 175% companion cases passed the V16 4.5:1 gate for time, date, and Search. The busy wallpaper is the starting Spotlight photograph. The minimum three readings occurred in the vertical dock in Light appearance on that fixture. The horizontal Match case on the bright fixture was included. [Full draw metadata and ratios](dock/result.json) · [Physical 175% results](dock175/result.json) · [Bright Match frame](dock/100-light-bottom-match.png) · [Its ink-free frame](dock/100-light-bottom-match-background.png)

| Draw | Matrix minimum | Bright horizontal Match at 100% |
|---|---:|---:|
| Time | 6.263980799372981:1 | 7.256333978945769:1 |
| Date | 6.194161313292886:1 | 7.355421277746944:1 |
| Search | 5.987133182666931:1 | 7.212316192306201:1 |

Adaptive ink and one uniform compositor brush provide the contrast. The observed alpha bytes were 158, 161, and 166. The 166/255 cap is the implementation's 8-bit representation of the 65% cap and supersedes V21's 69.8% exception. The stack focus crop passed 104/104 Shell source-over fringe checks at 100% and app 2×. V10 excludes this full-colour artwork from the contrast verdict. [Stack detail at 2×](dock/200-app-dark-right-dark-stack-400.png) · [Shell source references](dock/icon-sources/)

The Search contour diagnostic flagged two pixels in every 100% crop. Those same diagnostic failures were present in all 18 pre-fix 100% captures. App-2× Search crops passed on both heads. These readings are part of the historical crispness evidence. [Correct-polarity live and native readings](dock/search-edge-reference.json) · [Pre-fix reading](dock/search-edge-historical.json)

## Dock transmission under V28

The default-profile dock passed the 10% QA-D minimum and the v2 7–80% band at all four scales using the aligned ink-free compositor frames. At Windows 175%, the ink-free reading was 34.18950159051497% and the paired foreground-visible reading was 2.7836538669800674%. The historical v2 gate sampled the inset dock body with its foreground visible. V28 assigns the verdict to the glass material reading while retaining both. [Default-profile aligned pairs](../../../final/v3-9390876/v28/result.json)

The stack-equipped probe at Windows 100% measured 34.26016351911895–37.101565020624366% horizontally and 33.89641903339747–36.81991787037302% vertically. There were 10 eligible stripe tiles per fixture in all four comparisons. [Stack-equipped pairs](dock/result.json)

## Interaction

Synthetic pointer drag reversed the two pin orders on both dock edges. Activating the fixture pin showed two owned window previews, which dismissed when the pointer left. Both docks hid, revealed on the handle, and hid after the pointer left. The confirmation waited for the dock's fade to finish before reading its visible state. [Interaction trace](interact-fade/result.json) · [Horizontal previews](interact-fade/bottom-previews.png) · [Vertical previews](interact-fade/right-previews.png)
