# v2 gate on the final v3 build

Product `865ce8ea161422f4776a8d8583c2a3924ab5ff8b`. Eleven of fourteen historical passes were confirmed, including the depth result under D26 and the Settings Mica check under D17. Clock open motion and the default dock stripe measurement remain failures in the v2 gate. The two historical crispness failures remain outside the v3 regression passing set.

| v2 criterion | Final verification | Measurement |
|---|---|---|
| 1. 400% crops | PASS | 16/16 required crop sets, 8/8 physical 175% companions and 60/60 observed Dock/Search detail crops. |
| 2. Crisp detail | FAIL, historical | 11/44 sets met all three checks. 18/60 Dock/Search icon draws passed the fringe check. |
| 3. Overlay blur and transmission | FAIL in the default-profile stripe gate | 43/44 pairs passed. At 100%, the standard horizontal dock transmitted 23.01% on the full run and 21.30% on the focused repeat, inside 7–80%. Both produced a dark-fixture stripe reading and no eligible light-fixture stripe tile. With the two-member test stack, the focused horizontal dock gave 24.70%, vertical dock 24.24% and all four fan tile pairs 24.04–24.42%. Both fixture stripe readings passed in all six focused comparisons. [Horizontal, vertical and fan measurements](../dock-glass/result.json) |
| 3b. Settings Mica | PASS | All four active pairs verified backdrop type 2. Maximum per-channel shifts ranged from 4.70 to 5.77 RGB, above 2. All inactive controls showed zero shift. |
| 4. Depth | PASS under D26 | 11/11 border, sheen, shadow and typography. Strict padding 10/11. D26 accepts the Dock's 8 DIP design token. |
| 5. Corner radii | PASS | 24/24 groups and 98 fitted arcs. Maximum reported error 0.0 DIP. |
| 6. Crisp icons | FAIL, historical | 96/96 runtime inventories and 40/40 additional Settings page inventories. 160/975 draws passed fringe plus sharpness. |
| 7. Motion | FAIL | Initial Clock open estimated at 196.9 ms vs 196.7 ms under D20/D23. Three focused opens measured 199.29, 206.46 and 201.87 ms. No confirmed stutter. The original readings and all three repeats retain their capture gaps. |
| 8. Widget drag and resize alignment | PASS | 0 px scene error. Maximum raster error 0 px on drag and 1 px on resize. |
| 9. Modern Settings and controls | PASS | 4/4 scale cases. Focus, keyboard and pointer toggles, and styled selection passed. |
| 10. Idle CPU | PASS | 0.195% over 20.02 seconds after 6 seconds of settle. Working set 151.01 MiB. |
| 11. Warm overlay open | PASS | 259.57 ms median across 10 opens. Three trials exceeded 300 ms. |
| 12. Automated suite and stability | PASS | 391 pinned tests and a clean 30-minute visible soak under the sustained-growth gate. |
| 13. Recovery | PASS | Safe mode, both taskbar restore paths and 14/14 appearance defaults. |
| 14. Widget drag and persistence | PASS | 7/7 direct drag, persisted positions and snapping. |
| 15. Widget controls and restore | PASS | 7/7 hover controls, hide, tray restore and Dock restore. |

[Full gate readings](summary.json.gz) · [Same-profile dock and motion retests](focused-retest.json) · [Benchmark samples](performance.json) · [Pinned suite](logs/unittest.txt) · [Representative captures](key/)
