# GlassDesk v3 QA-F2a

Product tested at `e5121fb4d4674f0fc773524eed8b9c6285e6caf7` on the interactive Windows desktop. The QA profiles were isolated from the user's profile.

| Criterion | Verdict | Evidence |
| --- | --- | --- |
| C1 Search and spot checks | **PASS** | Search 16/16, Settings 16/16, Clock 16/16. Lowest V16 ratios were 4.722:1, 7.830:1, and 5.420:1 respectively. The stock v11 Search prompt passed its live check. |
| C4 Match wallpaper | **FAIL** | The Light fixture island clock measured **4.144:1** on both runs against 4.5:1. Dark measured 8.108:1. All six palette updates took 46.8–111.7 ms, and the manual tint override left mode and accent tracking the wallpaper. |
| v2 C3b Settings Mica | **PASS** | 8/8 foreground pairs at backdrop type 2. The maximum per-channel shift for each pair ranged from 4.897 to 13.196 RGB levels against a threshold of 2. |

## C1 Search, Settings, and Clock

Each cell uses the verified OS DPI and app render scale. App 2× ran at Windows 100% with a verified 2.0 render scale. Settings includes Quick setup and all six Advanced pages in each cell. Clock is the widget spot check at every scale. Dock also passed 16/16 with a 5.471:1 minimum. The run recorded 160 captures, zero capture errors, and 8/8 passing native calibration controls.

The table reports the lowest V16 ratio for each surface. All entries passed. V16 measures the effective foreground color against a live 2–4 physical pixel background ring. V10 excludes full-color Shell artwork. Ink-peak and the same-size native reference remain diagnostic and are recorded with every applicable draw. [Per-draw measurements](contrast.json.gz) · [Lowest Search crop](search-lowest-v16.png) · [Lowest Settings crop](settings-lowest-v16.png) · [Lowest Clock crop](clock-lowest-v16.png)

| Windows / app scale | Mode | Fixture | Search | Empty prompt | Cleared prompt | Settings | Clock |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100% | Light | Light | 5.42 | 5.419 | 5.419 | 7.85 | 6.23 |
| 100% | Light | Dark | 5.25 | 5.419 | 5.419 | 7.83 | 5.42 |
| 100% | Dark | Light | 4.72 | 6.643 | 6.643 | 8.28 | 6.38 |
| 100% | Dark | Dark | 5.55 | 6.643 | 6.643 | 8.28 | 7.69 |
| 150% | Light | Light | 5.42 | 5.419 | 5.419 | 7.85 | 6.24 |
| 150% | Light | Dark | 5.20 | 5.419 | 5.419 | 7.85 | 5.43 |
| 150% | Dark | Light | 4.81 | 6.643 | 6.643 | 8.28 | 6.32 |
| 150% | Dark | Dark | 5.79 | 6.643 | 6.643 | 8.28 | 7.67 |
| 175% | Light | Light | 5.42 | 5.419 | 5.419 | 7.84 | 6.24 |
| 175% | Light | Dark | 5.07 | 5.419 | 5.419 | 7.85 | 5.42 |
| 175% | Dark | Light | 4.83 | 6.643 | 6.643 | 8.28 | 6.37 |
| 175% | Dark | Dark | 5.83 | 6.643 | 6.643 | 8.28 | 7.67 |
| 100% / 2× | Light | Light | 5.42 | 5.419 | 5.419 | 7.85 | 6.24 |
| 100% / 2× | Light | Dark | 5.03 | 5.419 | 5.419 | 7.85 | 5.43 |
| 100% / 2× | Dark | Light | 4.74 | 6.643 | 6.643 | 8.28 | 6.32 |
| 100% / 2× | Dark | Dark | 5.66 | 6.643 | 6.643 | 8.28 | 7.67 |

The extra 100% Dark mode / Light fixture check launched `src/v11.py` directly. The native EDIT prompt painted the same pixels outside the caret area when focused, unfocused, and cleared. Typing `z` removed the prompt. [Stock v11 captures](stock-search.png)

## C4 Match wallpaper

At Windows 100%, the island ran with Match wallpaper on and appearance set to System. Both runs used actual Windows wallpaper changes. The table gives the first run's V16 contrasts for the title, clock, and lowest of the three Fluent glyphs. Palette timing measures from the wallpaper change request to the observed palette update.

| Fixture | Title | Clock | Lowest glyph | First run | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Light, derived tint | 7.544:1 | **4.144:1** | 7.860:1 | 101.3 ms | 111.7 ms |
| Dark, derived tint | 15.636:1 | 8.108:1 | 9.150:1 | 74.3 ms | 53.9 ms |
| Light, manual tint | 8.380:1 | **4.391:1** | 8.751:1 | 54.7 ms | 46.8 ms |

The repeat verified a derived island tint of `#feffff` on Light and `#130d10` on Dark. After applying `#111317` on Dark, the island retained that tint on Light. Only the tint override flag was set. Mode changed from Dark to Light and the active accent from `#969eb0` to `#000000`. The repeat reproduced the same clock ratios. [First run measurements](wallpaper.json) · [Repeat measurements](wallpaper-repeat/result.json) · [Light clock](wallpaper-repeat/step-0-light.png) · [Paired background](wallpaper-repeat/step-0-light-background.png)

## v2 C3b Settings Mica

Each pair used a single Settings HWND at a fixed position. QA applied the two actual wallpapers and verified Settings owned the foreground HWND in both captures. The caption strip covered one-third to one-half of the visible window width at 6–22 DIP below the top. Shift is the largest absolute difference between the two mean RGB channel values. [Caption strips](mica-captions.png) · [RGB and HWND readbacks](mica-and-stock-search.json)

| Windows / app scale | DPI | Render scale | Light mode shift | Dark mode shift |
| --- | ---: | ---: | ---: | ---: |
| 100% | 96 | 1.00 | 12.105 | 5.437 |
| 150% | 144 | 1.50 | 13.196 | 5.770 |
| 175% | 168 | 1.75 | 11.701 | 5.232 |
| 100% / 2× | 96 | 2.00 | 9.541 | 4.897 |

## Desktop restoration and validation

Windows returned to 100% scaling and the original Spotlight image in Spotlight mode. Readback before and after the full suite matched at 78% volume, unmuted, 76% brightness, Windows Dark mode, and the visible taskbar with its original auto-hide flag. QA left Wi-Fi, Bluetooth, Do Not Disturb, and Night Light controls untouched. Windows did not expose readable values for those four controls through the GlassDesk API. PID 26964 was absent before and after the run. Cleanup targeted only QA-owned processes.

The contrast harness verified restoration of scale, wallpaper, pointer, and foreground. Both full unit runs passed 381 tests, including a regression for the Mica foreground, scale, alignment, backdrop type, and RGB threshold. Integration advanced to `0f6cfa4` during QA with a task-document-only edit. The second suite ran after the local fast-forward. The live product evidence stays associated with `e5121fb`.

## Reproduction

```powershell
python -m tools.qa.contrast_run --worktree . --out <new-contrast-directory> --surfaces dock settings clock
python -m tools.qa.wallpaper_probe --worktree . --out <new-wallpaper-directory>
python -m tools.qa.f2a --worktree . --out <new-focused-directory>
python -m unittest discover -s tests
python tools/premerge_scope.py agent/v3-qa-f2a tasks/v3/QA-F2a-recheck.md
```
