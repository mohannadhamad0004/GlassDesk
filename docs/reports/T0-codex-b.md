## Report — T0-codex-b

**Changed files**  
Session Artifacts contains `docs/reports/T0-codex-b.md` and 32 PNGs under `docs/screens/T0/`. The repository worktree is clean. Application code, configuration, contracts and tests have no changes. Scope is the DESIGN.md v1.1 target at `65e567a`. The portable build selects `src/v11.py` at `tools/PortableLauncher.cs:15`, which calls `v09.main("1.1")` and then `v08.main(v09_settings, version)`. The unversioned source launcher starts the separate v0.7 Tk application.

**What I did**

- Traced the active UI from its release entry point through top-level HWNDs, canvas paint callbacks, menus, modal dialogs and six Settings pages.
- Indexed the visual literals by file and line, mapped them to DESIGN.md and identified metrics that still need a design decision.
- Followed runtime icons, artwork, preview thumbnails and Tk control rasters from their source to the displayed size.
- Captured the production UI on a Windows desktop at 96 and 144 DPI. Repeated the performance measurement after restoring the original 96 DPI.
- Used in-memory settings to show every widget and disable the standalone Windows-key hook. The alternate profile path disables startup-shortcut and taskbar management. No profile, source or system taskbar settings were written by the audit harness.

**Screenshots**

Two window-level captures per row. Windows Settings confirmed 100% before, 150% during and 100% after capture. The dock window measured 256×54 then 384×81 physical pixels. The capture shows each window, including the Settings title bar. The PNG dimensions can be slightly smaller than the Win32 window bounds. Images show the page at its initial scroll position. Visible media, counters and dates are live. No light/dark wallpaper comparison was made. T0 specifies two scales and introduced no UI change.

| Surface | 100% | 150% |
|---|---|---|
| Dock | [PNG](../screens/T0/100-dock.png) | [PNG](../screens/T0/150-dock.png) |
| Island | [PNG](../screens/T0/100-island.png) | [PNG](../screens/T0/150-island.png) |
| Clock | [PNG](../screens/T0/100-clock.png) | [PNG](../screens/T0/150-clock.png) |
| Date | [PNG](../screens/T0/100-date.png) | [PNG](../screens/T0/150-date.png) |
| Calendar | [PNG](../screens/T0/100-calendar.png) | [PNG](../screens/T0/150-calendar.png) |
| Battery | [PNG](../screens/T0/100-battery.png) | [PNG](../screens/T0/150-battery.png) |
| Performance | [PNG](../screens/T0/100-performance.png) | [PNG](../screens/T0/150-performance.png) |
| Network | [PNG](../screens/T0/100-network.png) | [PNG](../screens/T0/150-network.png) |
| Music | [PNG](../screens/T0/100-music.png) | [PNG](../screens/T0/150-music.png) |
| Settings · Appearance | [PNG](../screens/T0/100-appearance.png) | [PNG](../screens/T0/150-appearance.png) |
| Settings · Dock & Island | [PNG](../screens/T0/100-placement.png) | [PNG](../screens/T0/150-placement.png) |
| Settings · Widget gallery | [PNG](../screens/T0/100-widgets.png) | [PNG](../screens/T0/150-widgets.png) |
| Settings · Clock | [PNG](../screens/T0/100-clock-settings.png) | [PNG](../screens/T0/150-clock-settings.png) |
| Settings · Startup & Recovery | [PNG](../screens/T0/100-recovery-settings.png) | [PNG](../screens/T0/150-recovery-settings.png) |
| Settings · Search & Taskbar | [PNG](../screens/T0/100-search-settings.png) | [PNG](../screens/T0/150-search-settings.png) |
| Recovery handle | [PNG](../screens/T0/100-recovery.png) | [PNG](../screens/T0/150-recovery.png) |

**Perf before → after**  
CPU idle **0.16% → 0.16%** | RAM **65.08 → 64.55 MiB** (68.24 → 67.69 decimal MB) | open **705 → 676 ms**. Two launches of the same code, 100% Windows scale, Python 3.14/Tk 9, all widgets visible and Settings open. Timing starts in Python before UI imports and ends at the first Tk idle callback after desktop construction. CPU is process CPU time divided by five seconds of wall time and the logical processor count, following 2.5 seconds of settling. Memory is the Python process working set, excluding media and other child helpers. Variation measures repeatability only.

**Acceptance criteria**

- [x] Every v1.1 UI surface mapped to code.
- [x] Visual-value table with file and line references for the active UI.
- [x] Runtime asset audit with definite and conditional 2× shortfalls.
- [x] Saved 32 verified baseline PNGs in `docs/screens/T0/` under session Artifacts, the approved destination.
- [x] No source files modified.

**Requests for other agents**

- UI lead: define fallback/light colors, control-state fills, artwork and result icon sizes, and any responsive title/display roles. Specify how user overrides and old saved radii/opacities should coexist with per-surface defaults.
- Platform owner: expose resolved font weight, requested image size per monitor and consistent per-surface rim/backdrop geometry to the UI. Keep Windows high-contrast and material fallback behavior.

**Risks / things I'm unsure about**

- At 150%, a second partial track appears beneath several Settings switches, including Clock and Widget gallery. The 36×20 Tk image and its element layout are investigation points. The screenshot alone cannot identify which layer duplicates the image.
- Window-level captures check surface rendering and layout. They do not establish wallpaper blur fidelity. The taskbar/startup controls are restricted by the isolated settings path. A transient search-shortcut collision was visible on the second instance.
- The icon-size findings compare requested image-list sizes against logical display dimensions. Actual source detail depends on the installed app or current media session.

### Surface map

| Surface | Renderer and code location |
|---|---|
| Dock, search affordance, clock and running markers | `src/v08_dock.py:23` geometry, `Dock.paint` at 230. items and paging in `src/v08.py:277`. |
| Auto-hide reveal strip | `src/v08_dock.py:115` Dock.place and `Dock.paint_handle` at 162. |
| Dock app-window previews | `src/v08_dock.py:468` Dock.show_previews, `Dock.paint_previews` at 497 and DWM surface registration in `src/v08_shell.py:161`. |
| Dock menus and window chooser | `src/v08_dock.py:291` Dock.popup. Dock.context at 314, Dock.controls at 333. secondary window menu at `src/v08.py:389`. |
| Pin library / browse file / website / review similar pins | `src/v08_dock.py:414` Dock.library, choose_file at 444, choose_website at 450. Dock.review_pins at 372 owns list, empty case, information and confirmation dialogs. |
| Island, compact/expanded, media, meters and notices | `src/v08_island.py:46` Island.dimensions, Island.paint at 156, expanded media at 187, status body at 224. Notification_list at 123. |
| Clock | `src/v08_widgets.py:212` Widgets.clock, analog or digital and compact/expanded. Renderer dispatch at 187. |
| Date | `src/v08_widgets.py:197` Widgets.paint date branch. |
| Calendar | `src/v08_widgets.py:242` Widgets.calendar. Month navigation/animation at 266/277. |
| Battery | `src/v08_widgets.py:313` Widgets.system, battery body at 337, shared heading at 190. |
| Performance | `src/v08_widgets.py:317` Widgets.system performance branch, history strokes at 334. |
| Network | `src/v08_widgets.py:351` Widgets.system network branch, status text/action at 357. |
| Music | `src/v08_widgets.py:288` Widgets.music, track hit handling at 126. Shared media session with Island. |
| Widget context menu, drag grip and resize | `src/v08_widgets.py:177` Widgets.menu. Event at 120 and grip drawing at 207. |
| Universal search / native edit / results / context menu | `src/v09_search.py:30` SearchPanel.__init__, position at 94, paint at 228, context at 274. |
| Recovery handle, tray icon and menu | `src/v08.py:433` Desktop.paint_recovery. tray_action / menu at 446/449. `src/v08_native.py:601` Surface.add_tray. The Windows taskbar itself is managed through `src/v09_taskbar.py:287`, drawn by Explorer. |
| Settings shell, sidebar, cards and status | `src/v08.py:541` Desktop.open_settings, footer at 694. `src/settings_view.py:25` SettingsPages, select at 69, card at 81, theme at 115. |
| Appearance | `src/v08.py:599` Desktop.open_settings preview and controls. `src/settings_view.py:171` paint_preview. color chooser at `src/v08.py:804`. |
| Dock & Island (Placement) | `src/v08.py:615` Desktop.open_settings. Pin dialogs routed to Dock methods above. |
| Widget gallery (Widgets) | `src/v08.py:637` Desktop.open_settings. `src/settings_view.py:198` miniature. size dialog at `src/v08.py:705`. |
| Clock settings | `src/v08.py:655` Desktop.open_settings, time and calendar card. |
| Startup & Recovery | `src/v08.py:664` Desktop.open_settings. Reset confirmation at 720 and startup shortcut at 779. |
| Search & Taskbar | `src/v08.py:682` Desktop.open_settings, taskbar and universal-search cards. Recovery command error dialog at `src/v09.py:23`. |

The legacy `Start-GlassDesk.cmd` opens `src/glassdesk.py`. Its Tk Panel, dock, general overlays, library, Settings and Clock Settings start at lines 25, 239, 277, 464, 521 and 563. The active v1.1 runtime does not call these renderers.

### Settings persistence and live application

`config.config_path` (`src/config.py:13`) resolves the Windows per-user directory. The v1.1 edition uses `%LOCALAPPDATA%\GlassDesk\settings-v09.json` (`src/v09_settings.py:14`). It normalizes schema version 9 over the v8 and v7 schemas. These cover core visibility, layout, pins, appearance, materials, keyboard controls and the widget layout dictionary keyed by widget name with optional x/y/w/h/show. V9 adds taskbar mode, search shortcut, recent items and web search. Invalid values fall back or clamp. A missing default profile can import v8, then legacy settings. A custom settings path bypasses that migration. `src/v09_settings.py:34`, `src/v08_settings.py:52`, `src/v08_settings.py:93`.

`Desktop.change` updates memory, saves normalized JSON through a same-directory temporary file and `os.replace`, then applies layout and repaints the preview. UI changes apply in the running instance. Search settings rebuild results, shortcuts re-register, monitor changes reselect the display and taskbar mode uses its manager. Sliders debounce for 36 ms. Failed disk writes set a status message while memory can still update. It reads the profile on construction. there is no external JSON file watcher. Startup shortcut enable/disable calls a separate worker and affects a later sign-in. `src/v08.py:76`, `src/v08.py:505`, `src/v08.py:594`, `src/v08.py:795`, `src/v09_settings.py:46`, `src/v08_settings.py:126`.

### Icon audit

| Source / format | Draw target, provenance and 2× assessment |
|---|---|
| Installed browser, Files, Terminal, pinned apps / shortcuts, search results. Shell HICON | `src/v08_shell.py:53` requests SHIL_EXTRALARGE (nominally 48×48). `get_icon` at 71 resolves a path or shell PIDL. Dock uses `src/v08_dock.py:259` and scaled DrawIconEx at `src/v08_native.py:456`. **Below 2×** above 24 DIP: default 30 needs 60. uncapped default hover 37 needs 74. DESIGN 40 needs 80. The 25-DIP search result needs 50 (`src/v09_search.py:246`). At 150% a 30-DIP image has a 45-pixel destination, while a 37-DIP hover has roughly 56. Source quality of an individual app can be lower than the shell slot. |
| Dock/search fallbacks and island/widget transport. Segoe Fluent Icons font | Browser, folder, terminal, web/file, magnifier, music, home, previous/play/pause/next, telemetry and system glyphs are drawn from a font, with size determined at draw time. `src/v08.py:42`, `src/v08_dock.py:257`, `src/v09_search.py:248`, `src/v08_island.py:170`, `src/v08_widgets.py:190`, `src/v08_native.py:417`. No fixed raster resolution. Island expand/collapse and close are ordinary Unicode ⌃/⌄/× at lines 181–182. calendar arrows at `src/v08_widgets.py:249` are also text. |
| Settings sidebar, preview and gallery. MDL2, Symbol, text and vector primitives | Six sidebar glyphs at `src/settings_view.py:10` use 12-point MDL2 at 58. mock search, clock and gear at 194–195 use 13-point MDL2. Music miniature uses Segoe UI Symbol at 218. other miniatures are Tk text, shapes and lines. Gallery canvas is 72×39 at `src/v08.py:646`. Font glyphs and primitives have no inherent 2× raster ceiling. |
| Track artwork. Provider-supplied encoded image decoded by GDI+ | Stream capped at 2 MiB, with dimensions/format dependent on media provider (`src/v08_media.ps1:20`, `src/v08_native.py:459`). Compact island at 22 DIP needs ≥44×44. Expanded at 57 needs ≥114×114 (`src/v08_island.py:167`, 187). Music at 52 needs ≥104×104 (`src/v08_widgets.py:293`). **Conditional** shortfall if either source dimension is below target. Captures show the fallback music glyph. |
| Settings control rasters. Tk PhotoImage | Switch 36×20 needs 72×40 for a nominal 36×20 DIP allocation. slider tile/thumb 14×14 needs 28×28 for 14×14 DIP. **Single-resolution** assets, regenerated for color but unkeyed by DPI. Card and button nine-slice skins 96×96 and 32×32 have fixed 12/9-pixel borders. compare corner detail separately from stretchable centers. `src/settings_view.py:89`, `src/settings_view.py:132`, `src/v08.py:755`. |
| Tray and app previews | Win32 stock IDI_APPLICATION (32512) at `src/v08_native.py:605`. shell chooses tray rendering size, underlying image dimensions are unverified. DWM thumbnails at `src/v08_shell.py:161` are live window previews and depend on source window dimensions. |
| Repository files and legacy fallback | No tracked PNG, ICO, SVG, BMP, GIF, JPEG, WebP or bundled icon font was found. `src/windows_icons.py:15` creates a base64 PNG from the shell icon in the v0.7 Tk path. the buffer is 32×32, below 2× for display above 16 DIP. See `src/glassdesk.py:357` and 419. |

### Shared component proposals

| Duplicate work and evidence | Proposed ownership and behavior |
|---|---|
| Native rounded plates/rims, Tk button skins and scanline preview separately compute corners. `src/v08_native.py:347`, `src/settings_view.py:105`, `src/settings_view.py:171`. | Define a shared surface specification for radius, border, tint, opacity and shadow with separate native and Tk renderers. Use it for preview and actual surfaces. Preserve DWM and high-contrast fallbacks. |
| Island and Music repeat artwork fallback, metadata, three controls and progress bar. `src/v08_island.py:187`, `src/v08_widgets.py:293`. | Share an artwork tile, transport row and progress-track layout, with compact/expanded sizes and opt-in seek. Preserve capability checks and each surface’s interaction behavior. |
| Calendar, island, dock and search pair custom drawing and hit rectangles. `src/v08.py:425`, `src/v08_widgets.py:249`, `src/v08_island.py:201`, `src/v09_search.py:241`. | Extend the existing Desktop.button pattern with an icon-button renderer that owns glyph, bounds and enabled/hover state. Keep selection and keyboard navigation on the owning surface. |
| Dock preview and search independently place flyouts on four screen edges and clamp to work area. `src/v08_dock.py:468`, `src/v09_search.py:16`. | Reuse an anchored-flyout placement helper with consistent gap, physical-pixel conversion and work-area clamping. |
| Tk gallery thumbnails reproduce artwork from all seven widgets. `src/settings_view.py:198`, `src/v08_widgets.py:187`. | Share widget display roles, colors and simplified geometry for static previews. Keep gallery samples deterministic and independent of live media and telemetry. |
| Dock hover, island expansion, calendar shift and surface open/close implement separate timing rules. `src/v08_dock.py:200`, `src/v08_island.py:144`, `src/v08_widgets.py:275`, `src/v08_native.py:677`. | Use one motion timing function for hover 120 ms and open/close 180 ms with the DESIGN ease-out, speed scaling and zero-motion handling. Preserve compositor scheduling differences. |

### Hardcoded-value table

Native drawing values are logical pixels before `Canvas.px`. positive Tk font sizes are points. Tk image dimensions and raw canvas coordinates are pixels. Keep those units explicit in migration. Each row lists distinct literals in source order for one site. Coordinates and adjacent math constants are included to help reconstruct geometry. Pixel conversion, counts, Win32 flags, clock arithmetic, polling and input debounce retain their own semantics. Where DESIGN.md supplies no metric, the proposed column describes the decision needed.

The Settings opacity slider shows 100 by default. The renderer combines it with intensity and dock transparency before passing alpha to the compositor. With default intensity 76 the palette computes round(76 × 100 / 170) = 45. default extra dock transparency reduces that to 24. `Surface.style` then converts percent to the compositor alpha byte. DESIGN.md’s 0.55/0.62 target should be applied to effective surface tint after accounting for this transfer.


#### v08_dock.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `54` | `src/v08_dock.py:20` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `30, 12` | `src/v08_dock.py:23` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `7` | `src/v08_dock.py:25` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `4` | `src/v08_dock.py:30` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `8` | `src/v08_dock.py:31` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `66` | `src/v08_dock.py:32` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `5, 10` | `src/v08_dock.py:33` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `5, 10` | `src/v08_dock.py:34` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `7` | `src/v08_dock.py:36` · dock thickness / slots | Dock icon 40, dock padding 8, icon gap 6. Keep hit boxes derived from icon and spacing. |
| `8, 58` | `src/v08_dock.py:127` · reveal handle | 4px grid. Handle size needs a component metric. |
| `2` | `src/v08_dock.py:128` · reveal handle | 4px grid. Handle size needs a component metric. |
| `350` | `src/v08_dock.py:134` · autohide delay | Interaction delay. Separate from hover motion. |
| `10` | `src/v08_dock.py:143` · pointer slop | Hit margin. Derive from dock padding. |
| `0, 4` | `src/v08_dock.py:163` · reveal rim | glass.border / radius.control |
| `1, 2, 6` | `src/v08_dock.py:175` · drag threshold | Interaction threshold. Retain independently. |
| `.016` | `src/v08_dock.py:193` · frame step | Hover 120ms. Elapsed-time animation. |
| `.001, .080` | `src/v08_dock.py:212` · hover interpolation | Hover 120ms, scale 1.08, Animation speed. Derive frame progress. |
| `1, .72, 60, 100` | `src/v08_dock.py:215` · hover interpolation | Hover 120ms, scale 1.08, Animation speed. Derive frame progress. |
| `0` | `src/v08_dock.py:219` · hover interpolation | Hover 120ms, scale 1.08, Animation speed. Derive frame progress. |
| `.035` | `src/v08_dock.py:220` · hover interpolation | Hover 120ms, scale 1.08, Animation speed. Derive frame progress. |
| `16` | `src/v08_dock.py:228` · hover interpolation | Hover 120ms, scale 1.08, Animation speed. Derive frame progress. |
| `16, 22, 1.2, .6, 135` | `src/v08_dock.py:237` · divider | glass.border. Dock padding 8 |
| `17, 1.2, 20, .6, 135` | `src/v08_dock.py:239` · divider | glass.border. Dock padding 8 |
| `2, 4, 11, 160` | `src/v08_dock.py:246` · hover tile | radius.control. Hover-state fill needs a token. |
| `2, 18, 22, 11, 12, 14` | `src/v08_dock.py:250` · dock clock | Body 13/400. Caption 11/500. Text.primary / text.secondary. |
| `600` | `src/v08_dock.py:251` · dock clock | Body 13/400. Caption 11/500. Text.primary / text.secondary. |
| `2, 3, 13, 9` | `src/v08_dock.py:252` · dock clock | Body 13/400. Caption 11/500. Text.primary / text.secondary. |
| `9` | `src/v08_dock.py:254` · search button | 4px grid. Icon 16. Derive circle radius from bounds. |
| `2` | `src/v08_dock.py:255` · search button | 4px grid. Icon 16. Derive circle radius from bounds. |
| `2, 100, 70` | `src/v08_dock.py:256` · search button | 4px grid. Icon 16. Derive circle radius from bounds. |
| `1, 16, 500` | `src/v08_dock.py:257` · search button | 4px grid. Icon 16. Derive circle radius from bounds. |
| `7, 3, 2` | `src/v08_dock.py:259` · icon scale & lift | Dock icon 40, hover scale 1.08. Derive center. |
| `2, 1` | `src/v08_dock.py:260` · icon scale & lift | Dock icon 40, hover scale 1.08. Derive center. |
| `1, 19, 3, 500` | `src/v08_dock.py:264` · fallback glyph | Dock icon size. Preserve glyph-font selection separately. |
| `1, 0xE000` | `src/v08_dock.py:265` · fallback glyph | Dock icon size. Preserve glyph-font selection separately. |
| `13, 1, 7` | `src/v08_dock.py:267` · running markers | accent. Indicator dimensions need a token. |
| `1, 2, 2.6, 1.3, 235` | `src/v08_dock.py:269` · running markers | accent. Indicator dimensions need a token. |
| `2, 2.6, 1.3, 235` | `src/v08_dock.py:271` · running markers | accent. Indicator dimensions need a token. |
| `Segoe UI, 10` | `src/v08_dock.py:293` · context menu type | Body 13, Segoe UI Variable → Segoe UI fallback. |
| `90` | `src/v08_dock.py:325` · window menu line length | Text elision metric. Independent of type tokens. |
| `16` | `src/v08_dock.py:390` · pin review | Widget padding 16, 4px grid. Keep dialog text/list sizing as component metrics. |
| `440` | `src/v08_dock.py:393` · pin review | Widget padding 16, 4px grid. Keep dialog text/list sizing as component metrics. |
| `66, 12` | `src/v08_dock.py:394` · pin review | Widget padding 16, 4px grid. Keep dialog text/list sizing as component metrics. |
| `8` | `src/v08_dock.py:395` · pin review | Widget padding 16, 4px grid. Keep dialog text/list sizing as component metrics. |
| `420, 335` | `src/v08_dock.py:420` · pin library | Widget padding 16 / 4px grid. Minimum window size is a layout constraint. |
| `16` | `src/v08_dock.py:421` · pin library | Widget padding 16 / 4px grid. Minimum window size is a layout constraint. |
| `0, 8` | `src/v08_dock.py:425` · pin library | Widget padding 16 / 4px grid. Minimum window size is a layout constraint. |
| `4` | `src/v08_dock.py:429` · pin library | Widget padding 16 / 4px grid. Minimum window size is a layout constraint. |
| `6, 0` | `src/v08_dock.py:459` · pin actions | 4px grid |
| `5` | `src/v08_dock.py:462` · pin actions | 4px grid |
| `90, 184, 20` | `src/v08_dock.py:472` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `1, 4, 20` | `src/v08_dock.py:473` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `12, 132` | `src/v08_dock.py:475` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `8` | `src/v08_dock.py:479` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `2` | `src/v08_dock.py:480` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `2` | `src/v08_dock.py:484` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `10, 8` | `src/v08_dock.py:490` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `2, 100` | `src/v08_dock.py:491` · thumbnail flyout | 4px grid. Thumbnail aspect and max cards are layout constraints. |
| `12` | `src/v08_dock.py:501` · thumbnail title / hit box | 4px grid / Body 13 / text.primary. |
| `6` | `src/v08_dock.py:503` · thumbnail title / hit box | 4px grid / Body 13 / text.primary. |
| `6, 101, 12, 24` | `src/v08_dock.py:504` · thumbnail title / hit box | 4px grid / Body 13 / text.primary. |
| `600` | `src/v08_dock.py:505` · thumbnail title / hit box | 4px grid / Body 13 / text.primary. |
| `5, 122` | `src/v08_dock.py:506` · thumbnail title / hit box | 4px grid / Body 13 / text.primary. |

#### v08_island.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `206, 40` | `src/v08_island.py:15` · collapsed / expanded | radius.island, 4px grid. Pill dimensions need a component metric. |
| `416, 202` | `src/v08_island.py:16` · collapsed / expanded | radius.island, 4px grid. Pill dimensions need a component metric. |
| `0.0, 38` | `src/v08_island.py:42` · meter sample count / polling | Chart resolution and polling cadence. Preserve separately from motion. |
| `650` | `src/v08_island.py:43` · meter sample count / polling | Chart resolution and polling cadence. Preserve separately from motion. |
| `140` | `src/v08_island.py:44` · meter sample count / polling | Chart resolution and polling cadence. Preserve separately from motion. |
| `1100` | `src/v08_island.py:97` · media / telemetry refresh | Data cadence. Keep separate from motion. |
| `0.0, 38` | `src/v08_island.py:114` · meter rendering | Meter sample count / refresh cadence. |
| `110, 350` | `src/v08_island.py:115` · meter rendering | Meter sample count / refresh cadence. |
| `.6, .23, 100, 0` | `src/v08_island.py:147` · expand / collapse | Open/close 180ms. DESIGN ease-out and Animation speed. |
| `1.0` | `src/v08_island.py:148` · expand / collapse | Open/close 180ms. DESIGN ease-out and Animation speed. |
| `3, 2` | `src/v08_island.py:149` · expand / collapse | Open/close 180ms. DESIGN ease-out and Animation speed. |
| `1` | `src/v08_island.py:152` · expand / collapse | Open/close 180ms. DESIGN ease-out and Animation speed. |
| `10, 1` | `src/v08_island.py:154` · expand / collapse | Open/close 180ms. DESIGN ease-out and Animation speed. |
| `106` | `src/v08_island.py:163` · expanded layout breakpoint | Derive from layout extents. |
| `10, 9, 22, 5` | `src/v08_island.py:167` · compact artwork / fallback | 4px grid. Art size and clipping radius need media tokens. Icon 16. |
| `10, 9, 22, 7, 130` | `src/v08_island.py:169` · compact artwork / fallback | 4px grid. Art size and clipping radius need media tokens. Icon 16. |
| `10, 9, 22` | `src/v08_island.py:170` · compact artwork / fallback | 4px grid. Art size and clipping radius need media tokens. Icon 16. |
| `12, 400` | `src/v08_island.py:171` · compact artwork / fallback | 4px grid. Art size and clipping radius need media tokens. Icon 16. |
| `46, 12, 35` | `src/v08_island.py:173` · header text / clock | Body 13, Caption 11, primary/secondary text and 4px grid. |
| `52` | `src/v08_island.py:174` · header text / clock | Body 13, Caption 11, primary/secondary text and 4px grid. |
| `39, 0, 41, 99, 40, 12` | `src/v08_island.py:175` · header text / clock | Body 13, Caption 11, primary/secondary text and 4px grid. |
| `600` | `src/v08_island.py:176` · header text / clock | Body 13, Caption 11, primary/secondary text and 4px grid. |
| `0, 40, 10, 12, 11` | `src/v08_island.py:179` · header text / clock | Body 13, Caption 11, primary/secondary text and 4px grid. |
| `55, 5, 25, 30` | `src/v08_island.py:181` · header actions | 16px island glyphs. Radius.control. Derive hit boxes from layout. |
| `29, 5, 21, 30` | `src/v08_island.py:182` · header actions | 16px island glyphs. Radius.control. Derive hit boxes from layout. |
| `0, 56, 40` | `src/v08_island.py:183` · header actions | 16px island glyphs. Radius.control. Derive hit boxes from layout. |
| `17, 43, 57, 11` | `src/v08_island.py:187` · large artwork / fallback | Media artwork size and clipping. 4px grid. |
| `17, 43, 57, 11, 155` | `src/v08_island.py:188` · large artwork / fallback | Media artwork size and clipping. 4px grid. |
| `17, 43, 57, 21, 400` | `src/v08_island.py:189` · large artwork / fallback | Media artwork size and clipping. 4px grid. |
| `86, 46, 219, 27` | `src/v08_island.py:190` · track and artist | Widget title 15/600, Body 13 or Caption 11. Widget padding 16. |
| `19, 600` | `src/v08_island.py:191` · track and artist | Widget title 15/600, Body 13 or Caption 11. Widget padding 16. |
| `87, 73, 221, 20, 12` | `src/v08_island.py:193` · track and artist | Widget title 15/600, Body 13 or Caption 11. Widget padding 16. |
| `128, 37` | `src/v08_island.py:197` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `1` | `src/v08_island.py:200` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `1, 52, 34, 17, 210, 100` | `src/v08_island.py:201` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `1, 52, 34, 17, 120` | `src/v08_island.py:203` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `52, 36, 34, 17, 500` | `src/v08_island.py:204` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `52, 36, 34` | `src/v08_island.py:206` · transport controls | 16px island glyphs, radius.control or derived circular radius. Control state fills need tokens. |
| `140` | `src/v08_island.py:207` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `17, 113` | `src/v08_island.py:209` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `2.4, 1.2, 150` | `src/v08_island.py:210` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `2.4, 1.2, 235` | `src/v08_island.py:213` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `.025` | `src/v08_island.py:216` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `3, 11, 1` | `src/v08_island.py:218` · progress track & meter | accent / glass.border. Media track, stroke, sampling and layout need component metrics. |
| `117, 49, 17, 10` | `src/v08_island.py:220` · elapsed / duration | Caption 11 / text.secondary. Widget padding 16. |
| `35, 117, 17, 10` | `src/v08_island.py:221` · elapsed / duration | Caption 11 / text.secondary. Widget padding 16. |
| `190` | `src/v08_island.py:222` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `139, 35, 10, 90` | `src/v08_island.py:225` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `4` | `src/v08_island.py:227` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `9` | `src/v08_island.py:228` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `140, 11, 12, 9` | `src/v08_island.py:229` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `153, 11, 19, 3` | `src/v08_island.py:231` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `13, 600` | `src/v08_island.py:232` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `178, 138, 18, 10` | `src/v08_island.py:234` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |
| `101, 175, 88, 23` | `src/v08_island.py:236` · status strip / footer | 4px grid, Caption 11, Body 13, radius.control. Status strip fill needs a token. |

#### v08_widgets.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `218, 112, 212, 104, 268` | `src/v08_widgets.py:17` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `228, 152, 204, 106` | `src/v08_widgets.py:18` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `278, 146` | `src/v08_widgets.py:19` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `156, 480` | `src/v08_widgets.py:25` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `100, 420` | `src/v08_widgets.py:26` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `0` | `src/v08_widgets.py:28` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `0` | `src/v08_widgets.py:29` · widget dimensions / limits | 4px grid, widget padding 16, widget gap 12. Keep resize constraints separately. |
| `36` | `src/v08_widgets.py:50` · chart history | Chart window length. Separate from styling. |
| `88, 0, 20` | `src/v08_widgets.py:73` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `0, 1` | `src/v08_widgets.py:77` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `88, 72` | `src/v08_widgets.py:78` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `12` | `src/v08_widgets.py:79` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `88, 0` | `src/v08_widgets.py:80` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `12` | `src/v08_widgets.py:84` · column layout | Widget gap 12, widget padding 16. Outer insets need layout decisions. |
| `17, 54, 39` | `src/v08_widgets.py:130` · seek hit area | Derive from media track geometry, widget padding 16. |
| `17, 1, 34` | `src/v08_widgets.py:136` · seek hit area | Derive from media track geometry, widget padding 16. |
| `22` | `src/v08_widgets.py:148` · resize / move affordance | 4px grid. Retain a usable target independent of visual grip. |
| `0, 28, 2, 1, 3` | `src/v08_widgets.py:149` · resize / move affordance | 4px grid. Retain a usable target independent of visual grip. |
| `15, 6, 17, 19, 12, 400` | `src/v08_widgets.py:192` · headers | Widget title 15/600, text.primary and accent. 4px grid. |
| `36, 5, 55, 21, 11, 600` | `src/v08_widgets.py:193` · headers | Widget title 15/600, text.primary and accent. 4px grid. |
| `14, 27, 28, 34, 23, 600` | `src/v08_widgets.py:198` · Date | Widget title / Body 13. Date display size needs a role. Widget padding 16. |
| `15, 64, 30, 26, 14` | `src/v08_widgets.py:200` · Date | Widget title / Body 13. Date display size needs a role. Widget padding 16. |
| `7` | `src/v08_widgets.py:208` · resize grip | glass.border / 4px grid. |
| `4, 8, 12` | `src/v08_widgets.py:209` · resize grip | glass.border / 4px grid. |
| `.24, 52, 34, 2` | `src/v08_widgets.py:217` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `2, 27` | `src/v08_widgets.py:218` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `2, 169` | `src/v08_widgets.py:219` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `12` | `src/v08_widgets.py:220` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `6` | `src/v08_widgets.py:221` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `5` | `src/v08_widgets.py:222` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `1, 2` | `src/v08_widgets.py:223` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `5, 12, .46, 3` | `src/v08_widgets.py:225` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `60, .69, 2` | `src/v08_widgets.py:226` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `.79, 1` | `src/v08_widgets.py:228` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `30` | `src/v08_widgets.py:230` · analog dial | 4px grid / text.primary / text.secondary. Proportions are dial geometry. |
| `44, 18, 24, 7, 5` | `src/v08_widgets.py:234` · digital clock & date | Clock 40/600 tabular, Caption 11/500, widget padding 16. Keep fit-to-width fallback. |
| `13, 8, 26, 35, 16` | `src/v08_widgets.py:236` · digital clock & date | Clock 40/600 tabular, Caption 11/500, widget padding 16. Keep fit-to-width fallback. |
| `600` | `src/v08_widgets.py:237` · digital clock & date | Clock 40/600 tabular, Caption 11/500, widget padding 16. Keep fit-to-width fallback. |
| `9, 28, 18, 22` | `src/v08_widgets.py:239` · digital clock & date | Clock 40/600 tabular, Caption 11/500, widget padding 16. Keep fit-to-width fallback. |
| `11` | `src/v08_widgets.py:240` · digital clock & date | Clock 40/600 tabular, Caption 11/500, widget padding 16. Keep fit-to-width fallback. |
| `22, 7` | `src/v08_widgets.py:246` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `58, 6` | `src/v08_widgets.py:247` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `15, 13, 90, 31, 18, 600` | `src/v08_widgets.py:248` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `68, 20, 26, 27, 1` | `src/v08_widgets.py:249` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `38, 20, 26, 27, 1` | `src/v08_widgets.py:250` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `11, 45, 14, 9` | `src/v08_widgets.py:253` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `11, 58` | `src/v08_widgets.py:258` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `3, 1, 6, 2, 10, 235` | `src/v08_widgets.py:261` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `11, 13, 8` | `src/v08_widgets.py:262` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `700, 400` | `src/v08_widgets.py:263` · month grid & navigation | Widget title 15, Caption 11, radius.control, accent. Keep seven columns / six rows. |
| `7, .15, 100` | `src/v08_widgets.py:275` · month slide | Open/close 180ms, ease-out and Animation speed. Frame callback is scheduling. |
| `1` | `src/v08_widgets.py:278` · month slide | Open/close 180ms, ease-out and Animation speed. Frame callback is scheduling. |
| `1, 3` | `src/v08_widgets.py:279` · month slide | Open/close 180ms, ease-out and Animation speed. Frame callback is scheduling. |
| `16` | `src/v08_widgets.py:281` · month slide | Open/close 180ms, ease-out and Animation speed. Frame callback is scheduling. |
| `1` | `src/v08_widgets.py:282` · month slide | Open/close 180ms, ease-out and Animation speed. Frame callback is scheduling. |
| `14, 52, 9` | `src/v08_widgets.py:293` · artwork & fallback | Widget padding 16. Artwork size and clip are component metrics. |
| `14, 52, 9, 145` | `src/v08_widgets.py:294` · artwork & fallback | Widget padding 16. Artwork size and clip are component metrics. |
| `14, 52, 22, 500` | `src/v08_widgets.py:295` · artwork & fallback | Widget padding 16. Artwork size and clip are component metrics. |
| `77, 14, 88, 27` | `src/v08_widgets.py:296` · title / artist | Widget title 15/600, Caption 11/500, widget padding 16. |
| `16, 600` | `src/v08_widgets.py:297` · title / artist | Widget title 15/600, Caption 11/500, widget padding 16. |
| `77, 42, 88, 20, 11` | `src/v08_widgets.py:299` · title / artist | Widget title 15/600, Caption 11/500, widget padding 16. |
| `40` | `src/v08_widgets.py:302` · transport & progress | accent, radius.control, widget padding 16. Share track / transport metrics with island. |
| `17, 7, 34, 3, 1, 125` | `src/v08_widgets.py:303` · transport & progress | accent, radius.control, widget padding 16. Share track / transport metrics with island. |
| `17, 7, 34` | `src/v08_widgets.py:305` · transport & progress | accent, radius.control, widget padding 16. Share track / transport metrics with island. |
| `2, 1, 228` | `src/v08_widgets.py:306` · transport & progress | accent, radius.control, widget padding 16. Share track / transport metrics with island. |
| `2, 45, 30, 27` | `src/v08_widgets.py:310` · transport & progress | accent, radius.control, widget padding 16. Share track / transport metrics with island. |
| `30` | `src/v08_widgets.py:316` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `37, 3` | `src/v08_widgets.py:318` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `26` | `src/v08_widgets.py:320` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `15, 50, 17, 11, 600` | `src/v08_widgets.py:321` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `55, 40, 17` | `src/v08_widgets.py:322` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `11` | `src/v08_widgets.py:323` · telemetry rows | Caption 11, Body 13, widget padding 16 and 4px grid. |
| `0, 2, 1` | `src/v08_widgets.py:324` · history traces | chart.cpu / chart.gpu / chart.ram. Chart plot and stroke keep component-specific geometry. |
| `72, 134, 1` | `src/v08_widgets.py:331` · history traces | chart.cpu / chart.gpu / chart.ram. Chart plot and stroke keep component-specific geometry. |
| `5, 9, 100` | `src/v08_widgets.py:332` · history traces | chart.cpu / chart.gpu / chart.ram. Chart plot and stroke keep component-specific geometry. |
| `#84cfe6, #b7a4ec, #8dd3aa, 1.6` | `src/v08_widgets.py:334` · history traces | chart.cpu / chart.gpu / chart.ram. Chart plot and stroke keep component-specific geometry. |
| `65` | `src/v08_widgets.py:341` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `37, 42, 19, 5, 170` | `src/v08_widgets.py:342` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `43, 42, 3, 9, 1, 170` | `src/v08_widgets.py:343` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `#a5deb3` | `src/v08_widgets.py:345` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `36, 100` | `src/v08_widgets.py:346` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `3, 40, 13, 226` | `src/v08_widgets.py:347` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `6` | `src/v08_widgets.py:348` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `5, 4` | `src/v08_widgets.py:349` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `3, 5, 41, 11, #ffffff, 2, 140` | `src/v08_widgets.py:350` · battery gauge | accent. Charging, gauge outline/fill and glint need semantic/component roles. |
| `3` | `src/v08_widgets.py:354` · network and status | accent, text.primary, Body 13, widget padding 16. Bar shape is component geometry. |
| `44, 8, 53, 6, 5` | `src/v08_widgets.py:355` · network and status | accent, text.primary, Body 13, widget padding 16. Bar shape is component geometry. |
| `2, 205` | `src/v08_widgets.py:356` · network and status | accent, text.primary, Body 13, widget padding 16. Bar shape is component geometry. |
| `15, 25, 82, 37, 19, 600` | `src/v08_widgets.py:357` · network and status | accent, text.primary, Body 13, widget padding 16. Bar shape is component geometry. |
| `13, 64, 24` | `src/v08_widgets.py:358` · network and status | accent, text.primary, Body 13, widget padding 16. Bar shape is component geometry. |

#### settings_view.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `#eaf0f8, #172238, #111827, #f5f8ff` | `src/settings_view.py:20` · caption/titlebar palettes | glass.tint / text.primary. Light & high-contrast equivalents require design. |
| `12, 19` | `src/settings_view.py:30` · sidebar and brand | 4px grid. Segoe UI Variable. Brand/title scale needs an explicit role. |
| `Segoe UI Variable Display, 20` | `src/settings_view.py:32` · sidebar and brand | 4px grid. Segoe UI Variable. Brand/title scale needs an explicit role. |
| `7, 0, 22` | `src/settings_view.py:33` · sidebar and brand | 4px grid. Segoe UI Variable. Brand/title scale needs an explicit role. |
| `0` | `src/settings_view.py:34` · sidebar and brand | 4px grid. Segoe UI Variable. Brand/title scale needs an explicit role. |
| `18` | `src/settings_view.py:39` · viewport/content | Widget padding 16. 4px grid. Scroll step is a UI metric. |
| `17, 16, 12` | `src/settings_view.py:40` · viewport/content | Widget padding 16. 4px grid. Scroll step is a UI metric. |
| `0` | `src/settings_view.py:41` · viewport/content | Widget padding 16. 4px grid. Scroll step is a UI metric. |
| `Segoe UI Variable Display, 19` | `src/settings_view.py:53` · page header/navigation | Segoe UI Variable, widget title 15/600, 4px grid. Keep MDL2 glyph family for symbols. |
| `0, 10` | `src/settings_view.py:54` · page header/navigation | Segoe UI Variable, widget title 15/600, 4px grid. Keep MDL2 glyph family for symbols. |
| `2` | `src/settings_view.py:56` · page header/navigation | Segoe UI Variable, widget title 15/600, 4px grid. Keep MDL2 glyph family for symbols. |
| `Segoe MDL2 Assets, 12` | `src/settings_view.py:57` · page header/navigation | Segoe UI Variable, widget title 15/600, 4px grid. Keep MDL2 glyph family for symbols. |
| `10, 0` | `src/settings_view.py:58` · page header/navigation | Segoe UI Variable, widget title 15/600, 4px grid. Keep MDL2 glyph family for symbols. |
| `120, 3` | `src/settings_view.py:67` · wheel scrolling | Scroll increments and Win32 wheel delta. Separate from design tokens. |
| `14, 10` | `src/settings_view.py:82` · card layout | Widget padding 16, widget gap 12, 4px grid. |
| `0, 8` | `src/settings_view.py:83` · card layout | Widget padding 16, widget gap 12, 4px grid. |
| `0, 5` | `src/settings_view.py:84` · card layout | Widget padding 16, widget gap 12, 4px grid. |
| `36, 20` | `src/settings_view.py:89` · switch raster and startup colors | accent / neutral off-state. Size and track shape need control spec. |
| `#81c8ed, #63728b` | `src/settings_view.py:90` · switch raster and startup colors | accent / neutral off-state. Size and track shape need control spec. |
| `1, 19` | `src/settings_view.py:96` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `0, 9, 2, 9.5, .5` | `src/settings_view.py:97` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `10, 26, 1` | `src/settings_view.py:98` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `3, 17` | `src/settings_view.py:99` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `0, 7, 2, 9.5, .5` | `src/settings_view.py:100` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `25, 11` | `src/settings_view.py:101` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `#192637, #ffffff, 1` | `src/settings_view.py:102` · switch scanlines / thumb | radius.control / accent / contrast-aware thumb. Derive geometry from control size. |
| `0` | `src/settings_view.py:108` · rounded skin | radius.control / radius.widget by role. Retain raster sampling math. |
| `0, .5` | `src/settings_view.py:110` · rounded skin | radius.control / radius.widget by role. Retain raster sampling math. |
| `0, 2` | `src/settings_view.py:111` · rounded skin | radius.control / radius.widget by role. Retain raster sampling math. |
| `1` | `src/settings_view.py:112` · rounded skin | radius.control / radius.widget by role. Retain raster sampling math. |
| `Segoe UI Semibold, 11` | `src/settings_view.py:121` · card heading & segmented control | Widget title 15/600, radius.control, accent / 4px grid. |
| `9, 4, 0` | `src/settings_view.py:123` · card heading & segmented control | Widget title 15/600, radius.control, accent / 4px grid. |
| `8, 0` | `src/settings_view.py:128` · scrollbar | 4px grid. Scrollbar thumb needs an explicit metric. |
| `96, 32` | `src/settings_view.py:132` · raster skins / nine-slice borders | radius.widget / radius.control. Generate at actual target DPI. |
| `12` | `src/settings_view.py:134` · raster skins / nine-slice borders | radius.widget / radius.control. Generate at actual target DPI. |
| `9` | `src/settings_view.py:136` · raster skins / nine-slice borders | radius.widget / radius.control. Generate at actual target DPI. |
| `12` | `src/settings_view.py:141` · skin radii & actions | radius.widget / radius.control, 4px grid. |
| `8` | `src/settings_view.py:142` · skin radii & actions | radius.widget / radius.control, 4px grid. |
| `8` | `src/settings_view.py:143` · skin radii & actions | radius.widget / radius.control, 4px grid. |
| `12, 5, 0` | `src/settings_view.py:145` · skin radii & actions | radius.widget / radius.control, 4px grid. |
| `0, 4` | `src/settings_view.py:156` · switch inset | 4px grid |
| `100, 90` | `src/settings_view.py:175` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `19, 14, 76` | `src/settings_view.py:176` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `29` | `src/settings_view.py:177` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `0, 2` | `src/settings_view.py:178` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `#405987, #63949f, 1, 7, 1.1, 2` | `src/settings_view.py:180` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `#9c85b4, 2` | `src/settings_view.py:181` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `0, 2` | `src/settings_view.py:182` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `0` | `src/settings_view.py:184` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `0` | `src/settings_view.py:185` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `100` | `src/settings_view.py:186` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `3, 2, #0d192b, .28` | `src/settings_view.py:187` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `2` | `src/settings_view.py:188` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `2, #ffffff, .47` | `src/settings_view.py:189` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `#ffffff` | `src/settings_view.py:190` · live glass preview | glass.tint / glass.tint.opacity / glass.border / glass.shadow. Preview backdrop colors are illustrative. |
| `40, 36` | `src/settings_view.py:191` · preview text & glyphs | Widget title 15/600, Caption 11/500, 16px glyphs. 4px grid. |
| `Segoe UI Semibold, 14` | `src/settings_view.py:192` · preview text & glyphs | Widget title 15/600, Caption 11/500, 16px glyphs. 4px grid. |
| `41, 57, Segoe UI, 9` | `src/settings_view.py:193` · preview text & glyphs | Widget title 15/600, Caption 11/500, 16px glyphs. 4px grid. |
| `98, 31, 45, Segoe MDL2 Assets, 13` | `src/settings_view.py:195` · preview text & glyphs | Widget title 15/600, Caption 11/500, 16px glyphs. 4px grid. |
| `36, 19, 10, 08, Segoe UI Semibold, 13` | `src/settings_view.py:203` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `36, 12, Segoe UI, 6` | `src/settings_view.py:205` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `36, 26, 18, Segoe UI Semibold, 13` | `src/settings_view.py:206` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `14` | `src/settings_view.py:208` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `9, 7, 8, 12, 10` | `src/settings_view.py:209` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `4, 8` | `src/settings_view.py:210` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `7, 29, 16, 24, 23, 26, 30, 10, 37, 21, 43, 51, 18, 64, 9, 2` | `src/settings_view.py:212` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `15, 12, 54, 26` | `src/settings_view.py:214` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `18, 15, 44, 23` | `src/settings_view.py:215` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `55, 16, 58, 22` | `src/settings_view.py:216` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `19, 20, Segoe UI Symbol, 15` | `src/settings_view.py:218` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `16, 58, 22, 50` | `src/settings_view.py:219` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `34, 2` | `src/settings_view.py:220` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `4` | `src/settings_view.py:222` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `19, 9` | `src/settings_view.py:223` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |
| `24, 5, 29` | `src/settings_view.py:224` · widget thumbnails | Miniature artwork geometry. Use scaled widget render specs, chart roles, type family and 4px grid. |

#### v09_search.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `8` | `src/v09_search.py:19` · flyout anchor | 4px grid, derive from anchor / edge. |
| `2` | `src/v09_search.py:21` · flyout anchor | 4px grid, derive from anchor / edge. |
| `2` | `src/v09_search.py:25` · flyout anchor | 4px grid, derive from anchor / edge. |
| `7` | `src/v09_search.py:75` · page size | Result count. Component layout constraint. |
| `524, 16` | `src/v09_search.py:98` · panel and result rows | 4px grid. Results per page and panel width are component metrics. |
| `6, 2` | `src/v09_search.py:99` · panel and result rows | 4px grid. Results per page and panel width are component metrics. |
| `91, 44, 16` | `src/v09_search.py:100` · panel and result rows | 4px grid. Results per page and panel width are component metrics. |
| `1, 88, 44` | `src/v09_search.py:101` · panel and result rows | 4px grid. Results per page and panel width are component metrics. |
| `2` | `src/v09_search.py:105` · anchor fallback | 4px grid, derive alignment. |
| `2` | `src/v09_search.py:106` · anchor fallback | 4px grid, derive alignment. |
| `0` | `src/v09_search.py:107` · anchor fallback | 4px grid, derive alignment. |
| `53, 22, 77` | `src/v09_search.py:110` · native edit | Segoe UI Variable / Body 13 and 4px grid. Input height needs a role. |
| `27, 0x14` | `src/v09_search.py:111` · native edit | Segoe UI Variable / Body 13 and 4px grid. Input height needs a role. |
| `0x30, 21, 400, Segoe UI, 1` | `src/v09_search.py:112` · native edit | Segoe UI Variable / Body 13 and 4px grid. Input height needs a role. |
| `13, 12, 26, 45, 11, 255` | `src/v09_search.py:233` · search header & empty state | radius.control, accent, Body 13, text.secondary. 4px grid. |
| `20, 12, 28, 45, 19, 400` | `src/v09_search.py:234` · search header & empty state | radius.control, accent, Body 13, text.secondary. 4px grid. |
| `23, 70, 46, 34, 14` | `src/v09_search.py:237` · search header & empty state | radius.control, accent, Body 13, text.secondary. 4px grid. |
| `65, 44` | `src/v09_search.py:239` · row, highlight & marker | radius.control, accent. Selected/hover fills need tokens. |
| `13, 26, 41, 9, 178, 104` | `src/v09_search.py:241` · row, highlight & marker | radius.control, accent. Selected/hover fills need tokens. |
| `15, 13, 2, 1, 220` | `src/v09_search.py:243` · row, highlight & marker | radius.control, accent. Selected/hover fills need tokens. |
| `26, 8, 25` | `src/v09_search.py:246` · result image, name & kind | Body 13, Caption 11, text.primary / text.secondary. Define result icon size. |
| `21, 35, 41, 17, 400` | `src/v09_search.py:249` · result image, name & kind | Body 13, Caption 11, text.primary / text.secondary. Define result icon size. |
| `120, .28` | `src/v09_search.py:250` · result image, name & kind | Body 13, Caption 11, text.primary / text.secondary. Define result icon size. |
| `63, 70, 41, 14, 600` | `src/v09_search.py:251` · result image, name & kind | Body 13, Caption 11, text.primary / text.secondary. Define result icon size. |
| `12, 6, 41, 10` | `src/v09_search.py:252` · result image, name & kind | Body 13, Caption 11, text.primary / text.secondary. Define result icon size. |
| `13, 26, 41` | `src/v09_search.py:253` · row target / footer | 4px grid, Caption 11/500. |
| `18, 25, 36, 19, 10` | `src/v09_search.py:256` · row target / footer | 4px grid, Caption 11/500. |

#### v08.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `#111827, #34415b, #f5f8ff, #bdc9df` | `src/v08.py:35` · dark and light semantic palette | solid/field → glass.tint or fallback. Text/muted → text.primary/secondary. Rim/highlight/line → glass.border. Accent → accent. Tile and light-mode colors need roles. |
| `#8a9cb9, #e0ecff, #a3dbfa, #657894, #222e42` | `src/v08.py:36` · dark and light semantic palette | solid/field → glass.tint or fallback. Text/muted → text.primary/secondary. Rim/highlight/line → glass.border. Accent → accent. Tile and light-mode colors need roles. |
| `#eaf0f8, #c7d7eb, #172238, #314763` | `src/v08.py:37` · dark and light semantic palette | solid/field → glass.tint or fallback. Text/muted → text.primary/secondary. Rim/highlight/line → glass.border. Accent → accent. Tile and light-mode colors need roles. |
| `#5e7697, #ffffff, #205c82, #8da1bd, #e1eaf6` | `src/v08.py:38` · dark and light semantic palette | solid/field → glass.tint or fallback. Text/muted → text.primary/secondary. Rim/highlight/line → glass.border. Accent → accent. Tile and light-mode colors need roles. |
| `#222c42, #d9e6f9, #153746, #c5efec` | `src/v08.py:40` · preset tints | glass.tint, with palette variants. |
| `#382b4a, #e5dcfa` | `src/v08.py:41` · preset tints | glass.tint, with palette variants. |
| `12` | `src/v08.py:62` · edge insets / alignment | 4px grid. Edge offsets need layout metrics. |
| `2` | `src/v08.py:65` · edge insets / alignment | 4px grid. Edge offsets need layout metrics. |
| `2` | `src/v08.py:66` · edge insets / alignment | 4px grid. Edge offsets need layout metrics. |
| `5, 15, 8` | `src/v08.py:210` · OS high-contrast palette | Use system accessibility colors. |
| `1, 170` | `src/v08.py:217` · combined tint | glass.tint.opacity. Keep control transfer and normalized units explicit. |
| `1, 2, 100` | `src/v08.py:228` · dock extra transparency and startup speed | glass.tint.opacity. Animation speed. Preserve independent dock override. |
| `2, 3` | `src/v08.py:229` · dock extra transparency and startup speed | glass.tint.opacity. Animation speed. Preserve independent dock override. |
| `200, 40` | `src/v08.py:231` · dock extra transparency and startup speed | glass.tint.opacity. Animation speed. Preserve independent dock override. |
| `44, 22, 8` | `src/v08.py:251` · recovery window | 4px grid, radius.control. Handle dimensions need a component spec. |
| `44, 22` | `src/v08.py:252` · recovery window | 4px grid, radius.control. Handle dimensions need a component spec. |
| `22, 12` | `src/v08.py:258` · island docking insets | Widget gap 12 / 4px grid. Clamp for available work area. |
| `180, 2, 0` | `src/v08.py:259` · island docking insets | Widget gap 12 / 4px grid. Clamp for available work area. |
| `12` | `src/v08.py:263` · island docking insets | Widget gap 12 / 4px grid. Clamp for available work area. |
| `2, 1` | `src/v08.py:283` · dock capacity | Dock icon 40, icon gap 6, dock padding 8. Preserve overflow control. |
| `2, 13, 40, 50, 30, 12` | `src/v08.py:284` · dock capacity | Dock icon 40, icon gap 6, dock padding 8. Preserve overflow control. |
| `0, #000000` | `src/v08.py:415` · background & outer rim | glass.tint / glass.border. Radius.dock / radius.island / radius.widget. Black compositor fill is backend-specific. |
| `0` | `src/v08.py:417` · background & outer rim | glass.tint / glass.border. Radius.dock / radius.island / radius.widget. Black compositor fill is backend-specific. |
| `4, 15, 8` | `src/v08.py:418` · background & outer rim | glass.tint / glass.border. Radius.dock / radius.island / radius.widget. Black compositor fill is backend-specific. |
| `2` | `src/v08.py:419` · background & outer rim | glass.tint / glass.border. Radius.dock / radius.island / radius.widget. Black compositor fill is backend-specific. |
| `1, 2` | `src/v08.py:421` · background & outer rim | glass.tint / glass.border. Radius.dock / radius.island / radius.widget. Black compositor fill is backend-specific. |
| `1, 2, 8, 180` | `src/v08.py:428` · shared button | radius.control, Body 13, text.primary, 16px island icons. Control hover fill. |
| `2, 4, 19, 13, 600` | `src/v08.py:429` · shared button | radius.control, Body 13, text.primary, 16px island icons. Control hover fill. |
| `2, 1, 40, 20` | `src/v08.py:435` · recovery action | 4px grid / Body 13 |
| `685, 420` | `src/v08.py:548` · Settings window | 4px grid. Window minimum and opening dimensions need separate responsive metrics. |
| `830x635` | `src/v08.py:549` · Settings window | 4px grid. Window minimum and opening dimensions need separate responsive metrics. |
| `4` | `src/v08.py:561` · option and segments | radius.control / 4px grid. Count and text width decide segment versus combo. |
| `4, 26` | `src/v08.py:564` · option and segments | radius.control / 4px grid. Count and text width decide segment versus combo. |
| `1` | `src/v08.py:570` · option and segments | radius.control / 4px grid. Count and text width decide segment versus combo. |
| `21, 32` | `src/v08.py:573` · option and segments | radius.control / 4px grid. Count and text width decide segment versus combo. |
| `1` | `src/v08.py:580` · switch row | 4px grid. |
| `4` | `src/v08.py:584` · slider row | 4px grid. Debounce 36ms is input scheduling. Slider length needs a component metric. |
| `4` | `src/v08.py:587` · slider row | 4px grid. Debounce 36ms is input scheduling. Slider length needs a component metric. |
| `36` | `src/v08.py:594` · slider row | 4px grid. Debounce 36ms is input scheduling. Slider length needs a component metric. |
| `148` | `src/v08.py:596` · slider row | 4px grid. Debounce 36ms is input scheduling. Slider length needs a component metric. |
| `0, 6` | `src/v08.py:597` · slider row | 4px grid. Debounce 36ms is input scheduling. Slider length needs a component metric. |
| `90, 0` | `src/v08.py:599` · appearance preview | 4px grid. Preview viewport is a component metric. |
| `0, 9` | `src/v08.py:600` · appearance preview | 4px grid. Preview viewport is a component metric. |
| `10, 100` | `src/v08.py:604` · appearance ranges | glass.tint.opacity / radius by surface. Preserve valid persisted range. |
| `40, 95` | `src/v08.py:605` · appearance ranges | glass.tint.opacity / radius by surface. Preserve valid persisted range. |
| `4, 40` | `src/v08.py:606` · appearance ranges | glass.tint.opacity / radius by surface. Preserve valid persisted range. |
| `4` | `src/v08.py:611` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `6` | `src/v08.py:613` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `0, 200` | `src/v08.py:614` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `44, 86` | `src/v08.py:616` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `20, 48` | `src/v08.py:617` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `4, 26` | `src/v08.py:618` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `0, 90` | `src/v08.py:619` · tint and dock controls | 4px grid, dock icon 40, icon gap 6, Animation speed. Keep slider ranges separate. |
| `4` | `src/v08.py:627` · manage pins | 4px grid |
| `5` | `src/v08.py:641` · widget gallery | Widget padding 16, widget gap 12. Size thumbnails by DPI and aspect. |
| `3` | `src/v08.py:645` · widget gallery | Widget padding 16, widget gap 12. Size thumbnails by DPI and aspect. |
| `72, 39, 0` | `src/v08.py:646` · widget gallery | Widget padding 16, widget gap 12. Size thumbnails by DPI and aspect. |
| `0, 12` | `src/v08.py:647` · widget gallery | Widget padding 16, widget gap 12. Size thumbnails by DPI and aspect. |
| `8, 0` | `src/v08.py:654` · widget size action | 4px grid |
| `3` | `src/v08.py:674` · startup toggle | 4px grid |
| `8` | `src/v08.py:680` · recovery action | 4px grid |
| `4, 12` | `src/v08.py:688` · restore action | 4px grid |
| `620, 16` | `src/v08.py:694` · footer | Widget padding 16, 4px grid. Use available width for wrapping. |
| `156, 480, 100, 420` | `src/v08.py:713` · size dialog validation | Resize constraints. Share with settings normalization. |
| `Segoe UI, 10` | `src/v08.py:733` · Settings ttk defaults | Segoe UI Variable / Body 13, text.primary/secondary, 4px grid, radius.control and glass.border. |
| `12, 7, 1` | `src/v08.py:737` · Settings ttk defaults | Segoe UI Variable / Body 13, text.primary/secondary, 4px grid, radius.control and glass.border. |
| `11, 9, 0` | `src/v08.py:739` · Settings ttk defaults | Segoe UI Variable / Body 13, text.primary/secondary, 4px grid, radius.control and glass.border. |
| `0, 1` | `src/v08.py:743` · Settings ttk defaults | Segoe UI Variable / Body 13, text.primary/secondary, 4px grid, radius.control and glass.border. |
| `14, 2` | `src/v08.py:755` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `0` | `src/v08.py:757` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `0` | `src/v08.py:758` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `0, 6, 14, 8` | `src/v08.py:765` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `2, 12` | `src/v08.py:766` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `25, 6.5, 2, .5` | `src/v08.py:767` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |
| `7, 1` | `src/v08.py:768` · slider image geometry | accent, glass.border, radius.control. Derive raster from actual DPI. |

#### v08_native.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `255` | `src/v08_native.py:200` · default color alpha | text.primary / text.secondary for labels. Keep native byte conversion. |
| `4` | `src/v08_native.py:314` · smoothing and text-render mode | Renderer choices for anti-aliasing / crisp type. Keep explicit. |
| `3` | `src/v08_native.py:315` · smoothing and text-render mode | Renderer choices for anti-aliasing / crisp type. Keep explicit. |
| `0` | `src/v08_native.py:329` · square box default | Use surface-specific radius when required. |
| `0, 1` | `src/v08_native.py:335` · fallback stroke | glass.border width 1 |
| `8, 180` | `src/v08_native.py:359` · default plate radius/alpha | radius.control. Opacity depends on the surface role. |
| `1, 2` | `src/v08_native.py:375` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `1, 2` | `src/v08_native.py:377` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `0, 1, 2` | `src/v08_native.py:380` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `3, 158, 65, 98` | `src/v08_native.py:381` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `3, 0, .47, 1` | `src/v08_native.py:382` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `0, 2` | `src/v08_native.py:384` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `1, .8, 2` | `src/v08_native.py:386` · glass rim & gradient | glass.border 1px, white 10%, top 16%. Preserve gradient math. |
| `1` | `src/v08_native.py:395` · stroke default | glass.border width 1. Chart stroke is a distinct metric. |
| `400` | `src/v08_native.py:411` · default text weight | Body 13/400 |
| `Segoe Fluent Icons, Segoe UI` | `src/v08_native.py:417` · native text & symbol font | Segoe UI Variable → Segoe UI fallback. Preserve Fluent Icons for glyphs. |
| `600, 2` | `src/v08_native.py:421` · font weight threshold | Use actual 400/500/600 weights. GDI+ style reduces weight to a bold flag. |
| `Segoe Fluent Icons, Segoe UI` | `src/v08_native.py:450` · GDI fallback font | Segoe UI Variable → Segoe UI. Preserve glyph family. |
| `0` | `src/v08_native.py:459` · art clipping | Derive artwork clip radius from media component. |
| `0, 2.55, 24` | `src/v08_native.py:621` · compositor alpha | glass.tint.opacity. Byte conversion is implementation math. |
| `1, 3, 15, 2` | `src/v08_native.py:631` · native corner threshold | radius.widget / radius.dock / radius.island, constrained by DWM corner choices. |
| `3, 2` | `src/v08_native.py:644` · solid region size | Surface radius. Coordinate and diameter conversion remains geometric. |
| `0, 1` | `src/v08_native.py:645` · solid region size | Surface radius. Coordinate and diameter conversion remains geometric. |
| `140, 0x40004` | `src/v08_native.py:662` · show | Open 180ms and Animation speed. |
| `120, 0x00050008` | `src/v08_native.py:672` · hide | Close 180ms and Animation speed. |
| `320, 100` | `src/v08_native.py:679` · animation cap | Animation speed with reduced-motion bypass. Cap requires an explicit motion decision. |

#### v08_settings.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `76` | `src/v08_settings.py:18` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `54` | `src/v08_settings.py:19` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `30` | `src/v08_settings.py:20` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `12` | `src/v08_settings.py:21` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `46` | `src/v08_settings.py:22` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `20` | `src/v08_settings.py:23` · profile appearance defaults | glass.tint.opacity, radius by surface. Dock icon 40 / gap 6 / padding 8. Preserve old profile values. |
| `100` | `src/v08_settings.py:30` · default animation speed | Animation speed 100% |
| `4, 40, 95, 0, 200` | `src/v08_settings.py:78` · validated UI ranges | Persisted limits for radius, tint, animation, dock dimensions and spacing. Keep separate from default design values. |
| `44, 86, 20, 48` | `src/v08_settings.py:79` · validated UI ranges | Persisted limits for radius, tint, animation, dock dimensions and spacing. Keep separate from default design values. |
| `4, 26, 0, 90, 10, 100` | `src/v08_settings.py:80` · validated UI ranges | Persisted limits for radius, tint, animation, dock dimensions and spacing. Keep separate from default design values. |
| `0, 10000, 156, 480, 100, 420` | `src/v08_settings.py:99` · widget bounds | Widget sizing constraints / 4px grid. |

#### config.py

| Value | Where used (file:line) | Proposed DESIGN.md token or treatment |
|---|---|---|
| `7, 100, 24` | `src/config.py:6` · inherited opacity default | glass.tint.opacity 0.55 dock/island, 0.62 widgets. Preserve old profile values. |
| `80, 100` | `src/config.py:24` · legacy opacity clamp | Legacy profile normalization. Version-specific constraints. |
| `5, 6, 7, 100` | `src/config.py:25` · legacy opacity clamp | Legacy profile normalization. Version-specific constraints. |

