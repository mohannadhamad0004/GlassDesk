# GlassDesk v3 QA — v2 gate classification

QA-F tested product `68ee7c8945a74df0ce3584b1ea2f1ae3d66ceac4`. Its first pass identified eight discrepancies in criteria previously treated as passes. The targeted retest cleared C5 and C13. C2 and C6 also failed in the v2 final and v3 baseline, so neither is a lost historical pass.

The v2 reference is the final criteria table at local ref `agent/integration-v2`, available with `git show 907278a:docs/final/criteria.md`. The [v3 baseline](../v3-baseline-a2748dc/summary.md) tested `a2748dc`. The QA-F comparison is at `ed870f2:docs/final/v3-68ee7c8/v2-rerun/comparison.md`, with the first and targeted measurements in the adjacent `v2-rerun/summary.json` and `v2-targeted-retest/summary.json`.

| v2 row | v2 final | v3 baseline | QA-F on `68ee7c8` | Classification |
|---|---|---|---|---|
| 3b — Settings Mica | PASS, 4/4, active shift 5.70–6.77 RGB | PASS, same Mica retest evidence | FAIL, 0/4, 1.00 RGB at every scale | **Real regression.** Active HWND and backdrop type 2 verified on both fixtures. Inactive shift stayed 0.00. The visible title-bar shift fell below the original 2 RGB gate. [Measured caption crops](mica-caption-crops.png) |
| 4 — Depth recipe | PASS under D26, strictly 10/11 padding and 11/11 typography | Strict FAIL, 9/11 padding and 11/11 typography. Dock 3 DIP, Music 15 DIP | FAIL, 10/11 padding and 7/11 typography. Dock 8 DIP qualifies for D26 | **Observer gap in typography.** Both Island layouts, Calendar and Performance used the v3 Dark label at 168/255 alpha. Their type sizes, weights and caption case passed. The observer compared against the legacy 0.62 token. Compare against the selected mode palette and keep the v2 fallback. |
| 5 — Corner radii | PASS, 24/24 groups | PASS, 24/24 groups | First 22/24, then PASS 24/24 and 98 fitted arcs | **Observer gap already corrected.** Quick setup initially yielded no Advanced Settings page observations. The retest opened Advanced and measured five additional pages on both mandatory scales. |
| 7 — Motion | PASS, 4/4 under D20. Open 190.3 ms by original observer | PASS on retest, 4/4. Open 171.3 ms | First close 199.8 ms, targeted open 209.3 ms. Zero confirmed stutters on both | **Observer gap.** Outside-frame bracketing overestimated the 2–98% interval. Interpolating across each crossing gives 188.6 ms for first close and 178.7 ms for targeted open, within the unchanged 103.3–196.7 ms limits. All four transitions pass in both replays. Capture gaps remain recorded. |
| 9 — Modern Settings | PASS, 4/4 | PASS, 4/4 | First PASS 4/4, then 3/4 after the 100% retest failed to acquire foreground | **Observer gap.** The retest failed before sending input. Wait for the QA Settings HWND and verify it owns the fallback click point. |
| 12 — Tests and 30-minute soak | PASS, RSS +0.294 MiB/min | PASS, RSS −0.098 MiB/min | FAIL, RSS +1.777 MiB/min, 158.81 → 346.70 MiB in 30 minutes | **Real regression.** 181 samples, exit 0, zero orphan windows. First and second half slopes +2.720 and +1.792 MiB/min, both above the half-run threshold. [Working-set trace comparison](soak-working-set.png) |
| 13 — Safe mode, taskbar and reset | PASS, 3/3 | Taskbar blocked by pre-existing lease. Safe mode and reset passed | First reset 0/3 actions. Retest PASS 3/3, 14/14 defaults | **Observer gap already corrected.** Enter Advanced Settings before issuing Startup & Recovery, Reset appearance and Confirm. QA-F independently verified safe mode and both taskbar restore paths. |
| 15 — Hover controls, tray and Dock restore | PASS, 7/7 | PASS, 7/7 | First 0/7, then 6/7. Clock passed hover, hide and tray restore. Dock menu trace was empty | **Observer gap.** QA-F corrected tray menu attribution and the v3 Dock Settings hit key. Verify the Dock still owns the point after moving the pointer, which can reveal the auto-hide taskbar. The full rerun verified all seven Dock hits and restores. |

C6's first run missed 40 Advanced Settings inventory observations for the same reason as C5. The targeted pass recovered all 40. Both releases still fail the independent sharpness check (v2 247/983, QA-F v3 253/974 draws passing fringe and sharpness). C2 was 10/44 in the v2 final, 12/44 at the v3 baseline and 11/44 in QA-F, all against a 44/44 gate.

## Current-head verification

The complete live v2 gate first ran on `f90bd4c`. The observers were exercised again on `fcfee18` after the integration merges for W1c and SRCH-2. The next integration head, `a819d55`, changes only the task queue and run log. Both runs used isolated profiles and the physical 100%, 150%, and 175% cases, plus the D4 app-2× case at Windows 100%. The targeted `fcfee18` run repeated the full overlay set at 100% and Settings at all four cases.

The first `f90bd4c` close estimate was 196.720 ms, just over the 196.7 ms limit. Three focused closes estimated 200.16–212.11 ms. The back-to-back control used a clean `a2748dc` checkout and the same observer, fixtures and display session as `fcfee18`.

| Clock motion | Baseline `a2748dc` estimates (ms) | Latest `fcfee18` estimates (ms) |
|---|---|---|
| Close | 200.72, 176.12, 185.73 (2/3) | 178.16, 172.01, 173.79 (3/3) |
| Open | 235.54, 178.57, 210.91 (1/3) | 190.86, 214.18, 221.50 (1/3) |
| Hover | 152.00, 143.74, 144.04 (3/3) | 147.71, 163.07, 150.40 (3/3) |
| Press | 138.83, 127.07, 157.03 (3/3) | 137.34, 171.59, 136.56 (3/3) |

The current C7 gate remains below a reliable pass on this host. Both builds had unverified capture gaps and zero confirmed stutters. The baseline misses are comparable, and the product's native Clock fade code is unchanged. The fresh runs do not isolate a timing regression from the v2 baseline.

| Check | Latest result |
|---|---|
| C3b Mica | FAIL, 0/4. All four pairs verified active HWNDs and type-2 backdrops. Each shifted 1.00 RGB active and 0.00 inactive. The initial full rerun's 25.41 RGB app-2× outlier returned to 1.00 in the focused repeat and on the latest head. |
| C4 depth | PASS under D26. Border, sheen, shadow and typography 11/11 each. Strict padding 10/11, with the Dock at its 8 DIP token. |
| C5 Settings radii | 71/71 fitted Settings arcs at the two mandatory scale cases, with five additional Advanced pages captured for each. The earlier full rerun passed 24/24 groups across all surfaces. |
| C9 Settings interaction | PASS 4/4, including keyboard focus, Space toggle, pointer toggle and saved dropdown selection. |
| C13 recovery | PASS 3/3. Both taskbar paths restored the original visible Explorer taskbar with auto-hide, and reset restored 14/14 defaults. |
| C15 widget restore | PASS 7/7 through both the tray and Dock. Each Dock click verified window ownership after moving the pointer. [Clock menu trace](clock-menus.jsonl) |

The first full rerun also flagged two previously passing rows. **C3 Dock transmission is a newly confirmed regression.** At 100%, retention was 6.73% on the first rerun, 6.94% on its focused repeat, and 6.94% on `fcfee18`. The same-session `a2748dc` control retained 36.91%. The other 43 surface/scale pairs in the full matrix passed. **C11 warm open passed on the latest rerun** at 277.6 ms median of ten samples, against 260.3 ms for the baseline. The first rerun had measured 324.4 ms, and its focused repeat exited before it could obtain a stable frame for timing. [Archived replays and live readings](v2-rerun-readings.json)

## v3 C5 — Brightness

The ASUS TUF Gaming F17 FX706HEB uses Fn+F7 and Fn+F8. Injecting the ordinary F7 and F8 scan codes (`0x41` and `0x42`) into a QA focus window left panel brightness at 76% and produced no Island popup. Windows handles dedicated brightness buttons as Consumer HID usages, and the trial could not synthesize the embedded Fn path. Quick Settings showed a brightness slider but did not expose a visible slider element through the window-scoped UI Automation query. [ASUS keyboard manual](https://dlcdnets.asus.com/pub/ASUS/GamingNB/FX506HC/E18638_FX506H_FX706H_EM_V2.pdf#page=38) · [Windows brightness HID documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/display-brightness-control)

A window-verified pointer click on the Windows Quick Settings brightness slider changed the panel from 76% to 71%. The listener received `WmiMonitorBrightnessEvent` at 71%, and the visible Island bar filled 70.45%. The popup took 294.8 ms from the slider click and started collapsing 1,531.3 ms after onset. The separate direct WMI write from 76% to 70% showed the popup in 77.6 ms with a 69.55% bar. Both trials restored 76%. Physical Fn-key latency remains unverified. [Brightness readings](brightness.json) · [Slider before](brightness-slider-before.png) · [Slider after](brightness-slider-after.png) · [Island popup](brightness-quick-settings-steady.png) · [Direct WMI popup](brightness-wmi-steady.png)

## Product follow-ups

- **SET-C2 — Restore visible Settings Mica transmission.** On `68ee7c8` use Windows 100%, Dark GlassDesk Settings, and the QA light and dark wallpaper fixtures at the same window position. With Settings foreground, read DWM backdrop type 2 and average the caption strip at one-third to one-half of client width and y=6–22 DIP. Repeat after moving focus to a QA reference window. Compare the maximum channel shift between wallpapers. The active shift measured 1.00 RGB against the ≥2 threshold. The inactive shift was 0.00. Likely file `src/settings_qt/qml/Theme.qml`, where v3 introduced the 80% opaque Mica scrim used by `SettingsWindow.qml`. Preserve v3 contrast while restoring the v2 material response. [SET-C2](../../../tasks/v3/SET-C2-mica-balance.md)
- **LEAK-2 — Release composition allocations on repeated overlay use.** Reproduce on `68ee7c8` with `python -m tools.qa.soak --worktree <pinned-worktree> --out <new-output> --minutes 30` using isolated QA profiles. Repeat the logged interaction cycle and inspect process-tree working set at 10-second intervals. The whole-window limit is +0.50 MiB/min and each half must exceed +0.25 MiB/min to fail. Suspect `src/v08_native.py` based on the separate native-allocation bisect. The exact allocation path remains for that lane to confirm.
- **V2-DOCK-GLASS — Recover the Dock's wallpaper transmission.** On `fcfee18` use Windows 100%, a fresh Dark profile, default material, and Match wallpaper off. Run `python -m tools.qa.run --worktree <pinned-worktree> --out <new-output> --quick --surfaces dock` and inspect the 100% Dock in the JSON `glass` array. The expected range is 7–80% and the measured retention is 6.94%. The baseline control on the same desktop passed at 36.91%. The blur check passes on both fixtures. Investigate the wallpaper-luminance input in `src/v08_native.py` and the tint contrast floor in `src/theme.py` while preserving v3 contrast. [Matched Dock crops](dock-transmission-crops.png)

## Validation and desktop restoration

`python -m unittest discover -s tests` passed 380/380 on the merged QA branch. The preceding full attempt failed `test_wallpaper_regions_use_image_samples_and_cache_until_notification` in `tests/test_theme.py`. That case passed in isolation and on the full repeat. C12 still needs the post-LEAK-2 30-minute soak.

The post-suite readback verified 100% scaling, the original Spotlight image and background mode, 78% unmuted volume, 76% brightness, Dark mode as found, and a visible Explorer taskbar with the original auto-hide state. The audio endpoint started at 50.4% this session and was set to the requested 78% at cleanup. The QA trials left Wi-Fi, Bluetooth, Do Not Disturb and Night light as found. PID 26964 was absent from the initial and final process lists. All QA live-run processes exited. [Desktop readback](desktop-restoration.json)
