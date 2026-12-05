# v2 gate on QA-D

Product pin `8fb5ff028ce65f62c61cf4a91461c75f3d5313af`. The full compositor gate ran at Windows 100%, 150%, and 175%, plus the D4 app-2× capture at Windows 100%. The harness keeps its strict outcomes. D26 accepts the observed 8 DIP dock padding, and v2 criteria 2 and 6 are historical crispness failures. [Harness summary](harness-summary.md) · [Raw gate output](summary.json.gz) · [409-test preflight](unittest.txt)

| v2 criterion | Verdict | Observations |
|---|---|---|
| 1. 400% crops | PASS | 16/16 required sets, 8/8 physical 175% sets, 60/60 Dock and Search crops. |
| 2. Crisp detail | FAIL, historical | 13/44 sets passed all three detail checks. 18/60 Dock and Search icon crops passed fringe. |
| 3. Overlay glass | FAIL | 43/44 pairs. The default dock at Windows 175% transmitted 2.682288320003222%, below 7%. All four dock pairs had eligible light and dark fixture tiles. |
| 3b. Settings Mica | PASS | Four pairs with backdrop type 2 and at least 2 RGB levels of active shift. |
| 4. Depth | PASS under D26 | 11/11 for border, sheen, shadow and type. Strict padding 10/11, with the dock at 8 DIP. |
| 5. Corner radii | PASS | 24/24 groups and 101 fitted arcs within 1 DIP. |
| 6. Crisp icons | FAIL, historical | 96/96 runtime inventories, 40/40 additional Settings page inventories, zero stand-ins, and 160/973 draws passing both checks. |
| 7. Clock motion | PASS | Hover 130.77530349021131 ms, press 128.9874935987048 ms, open 163.25114429655437 ms, close 176.40762288824894 ms. Zero confirmed stutters. The observer retained 3, 5, 5 and 4 unverified capture gaps, respectively. |
| 8. Drag and resize alignment | PASS | Scene error 0 px for both. Raster error 0 px on drag and 1 px on resize. |
| 9. Settings interaction | PASS | 4/4 scale cases, with keyboard focus, pointer and keyboard toggles, and styled selection. |
| 10. Idle CPU | PASS | 0.19019845372999344% over 20.024314999987837 s. Process-tree working set 151.08203125 MiB. |
| 11. Warm opens | PASS | Median 263.98275000974536 ms over ten opens. Three trials exceeded 300 ms. The separate cold open was 1452.712700003758 ms. [All samples](performance.json) |
| 12. Suite and stability | PASS | 409 preflight tests passed. The separate visible workload ran 1800.000522300019 s with exit 0 and zero orphan windows. [Visible soak](../soak/README.md) |
| 13. Recovery | PASS | Safe mode, both taskbar restore paths, and 14/14 appearance defaults. |
| 14. Widget drag and persistence | PASS | 7/7 drag, persisted positions, and snap. |
| 15. Widget controls and restore | PASS | 7/7 hover controls, hide, tray restore, and dock restore. |

## Default-profile dock stripe

Both original fixture placements gave eligible tiles. The fixture geometry and stripe gate stayed unchanged. The live default dock at Windows 100% satisfied the v2 transmission range and fell below QA-D's 10% minimum. The dedicated stack-equipped dock checks are reported separately. [QA-D dock evidence](../../../evidence/QA-D/README.md)

| Scale | Light tiles | Light gain | Dark tiles | Dark gain | Transmission |
|---|---:|---:|---:|---:|---:|
| 100% | 1 | -0.00029502503031670024 | 1 | -0.0009797552554349288 | 9.1479302617789% |
| 150% | 10 | -0.0002964464903595269 | 10 | -0.0005519841414987783 | 7.440973533399001% |
| 175% | 21 | -0.0008379539573975063 | 21 | 0.0 | 2.682288320003222% |
| App 2× | 33 | 0.0 | 34 | -0.00006215816839623935 | 8.494303682494098% |
