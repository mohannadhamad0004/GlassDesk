# Widget hover controls and restore retest

Pinned revision `5b40f98bebb05050142353f550d5058fd5cf2ad7`.
Windows 100%. The pointer entered the Hide hit box 26 DIP left of the right edge and 26 DIP below the top. The 20 DIP target starts 16 DIP in from both edges. The probe waited 350 ms for the 120 ms fade.
The probe checked the widget context menu, dismissed it, clicked the revealed Hide button, and restored the window from the tray. A separately launched profile started the widget hidden for the Dock context menu **Show widget** cascade. The probe invoked the observed cascade entry and verified the new visible window.

| Widget | Hover Hide / Lock | Menu labels / Hide / tray restore | Dock cascade path / restored | Result and reason | Evidence |
|---|---|---|---|---|---|
| Clock | True / True | True / True / True | [4, 0] / True | **PASS**. All observed actions passed. | [Hover](widgets/clock-hover.png) · [Menu trace](widgets/clock-menus.jsonl) |
| Date | True / True | True / True / True | [4, 1] / True | **PASS**. All observed actions passed. | [Hover](widgets/date-hover.png) · [Menu trace](widgets/date-menus.jsonl) |
| Calendar | True / True | True / True / True | [4, 2] / True | **PASS**. All observed actions passed. | [Hover](widgets/calendar-hover.png) · [Menu trace](widgets/calendar-menus.jsonl) |
| Battery | True / True | True / True / True | [4, 3] / True | **PASS**. All observed actions passed. | [Hover](widgets/battery-hover.png) · [Menu trace](widgets/battery-menus.jsonl) |
| Performance | True / True | True / True / True | [4, 4] / True | **PASS**. All observed actions passed. | [Hover](widgets/performance-hover.png) · [Menu trace](widgets/performance-menus.jsonl) |
| Network | True / True | True / True / True | [4, 5] / True | **PASS**. All observed actions passed. | [Hover](widgets/network-hover.png) · [Menu trace](widgets/network-menus.jsonl) |
| Music | True / True | True / True / True | [4, 6] / True | **PASS**. All observed actions passed. | [Hover](widgets/music-hover.png) · [Menu trace](widgets/music-menus.jsonl) |

Display restoration verified **True**.

[Raw measurements](c15.json) ? [Initial menu Hide attempt](../c15-menu/README.md)
