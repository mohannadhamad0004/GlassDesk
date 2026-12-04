## Report — T0-codex-a

**Verdict — Yes, fix the current stack.** Keep Python and the Win32 overlay windows. The dock already runs Per-Monitor-V2, GDI+ can draw at the destination DPI, and the existing Accent Acrylic path has demonstrated real blur over a patterned background. The first rendering decision is how to preserve that blur while meeting the exact 18/20/22 DIP corner radii. Windows offers only small or regular system corners. If exact radii are essential, prototype a clipped composition visual with a backdrop brush on one widget before committing to a wider rewrite.

**Changed files:** T0-codex-a.md (audit report only). Source revision `65e567a`.

**What I did**

- Traced the v1.1 launcher, native and Tk surfaces, profile migration, and paint and fallback branches.
- Checked process-host manifests and queried an actual dock HWND for its DPI context, scale and selected renderer.
- Measured visible idle CPU, working set and startup, including the persistent media helper. Both audit launches exited.
- Compared the current renderer with two migration options and checked prior pixel measurements against the current backend selection.

### Evidence

| Issue | File:line | Cause | Fix option |
|---|---|---|---|
| Which renderer is live? | `tools/PortableLauncher.cs:15`, `src/v11.py:9`, `src/v09.py:29`, `src/v08.py:98`, `src/v08_native.py:302`, `src/v08_native.py:684` | v1.1 uses the v0.9 profile and v0.8 desktop. Dock, island and all seven widget types have native popup HWNDs. Each paints into a compatible bitmap, then copies it to the client with `BitBlt`. GDI+ draws text, paths, artwork and rims. GDI handles fills, some primitives, shell icons and fallback text. | Fix native foreground rendering in the shared canvas. |
| Other surfaces | `src/v08_dock.py:57`, `src/v08_dock.py:490`, `src/v08.py:107`, `src/v08_native.py:601`, `src/v09_search.py:36`, `src/v08.py:546`, `src/v08.py:599` | Dock handle, previews and recovery are native. Live preview content uses DWM thumbnails. The tray icon belongs to the Windows shell. Search has a native painted host and a standard Win32 EDIT child. Settings is a Tk toplevel with ttk controls and a Tk Canvas preview. | Apply the rendering change in the owning surface. Settings titlebar styling alone cannot change its client. |
| Auxiliary UI and legacy launcher | `src/v08_dock.py:319`, `src/v08_dock.py:388`, `src/v08_dock.py:418`, `src/v08_widgets.py:179`, `src/v08_island.py:125`, `src/v09_search.py:275`, `Start-GlassDesk.cmd:6`, `src/glassdesk.py:27`, `src/platform_api.py:102` | Pin library/review, context menus and Tk-invoked dialogs sit outside the overlay painter. The unversioned source launcher starts v0.7, whose Tk overlays use `-transparentcolor`, whole-window alpha and the older system-DPI-aware call. Its panel explicitly hides the backdrop and paints an opaque shape (`src/glassdesk.py:50`). | Record the launcher when reproducing jaggies or opacity. |
| DPI and soft assets | `src/v08.py:836`, `src/v08_native.py:249`, `src/v08_native.py:243`, `src/v08_native.py:597`, `src/v08.py:190`, `src/v08_native.py:318`, `src/v08_native.py:421` | Current startup requests PMv2 (−4) before Tk creates its root and ignores the return value. Native layout uses monitor DPI/96 and rasterizes scaled fonts. A DPI change schedules relayout from the selected monitor. No app-level override of Tk scaling was found. The build packages Python hosts and supplies no custom DPI manifest (`tools/build_portable.py:19`, `tools/build_portable.py:32`). Both local Python hosts' embedded manifests lacked DPI-awareness tags. Live dock confirmed PMv2 at 96 DPI. | Check effective context before creating windows. Verify geometry, text and raster assets on a real mixed-DPI move. |
| Blur at 200% | `src/v08_shell.py:53`, `src/v08_dock.py:83`, `src/v08_dock.py:258`, `src/v08_native.py:456`, `src/v08.py:755`, `src/settings_view.py:89` | The 48 px shell image is cached by target. A default 30 DIP dock icon needs 60 px at 200%, more on hover. Upsampling loses detail. Settings uses fixed-size bitmap skins and pixel geometry. Point-sized Tk text and device-sized GDI+ text have a different path. The host showed no evidence of whole-process DPI virtualization. | Request icons at or above the destination pixel size and cache by size/DPI. Regenerate Tk skins and preview geometry at the active DPI. |
| Jagged silhouettes | `src/v08_native.py:507`, `src/v08_native.py:631`, `src/v08_native.py:637`, `src/v08_native.py:700` | v1.1 uses ordinary HWNDs. It supplies neither a color key nor a per-pixel window alpha buffer. In solid mode `CreateRoundRectRgn` / `SetWindowRgn` gives each pixel binary coverage. Internal GDI+ smoothing cannot soften the silhouette. On successful glass it clears the region and requests DWM corners. The hint and the matching 4/8 DIP painted rim cannot express design-token radii (`src/v08.py:418`). | Keep the glass HWND region-free for system corners. For exact AA solid corners, use a premultiplied 32-bit BGRA DIB, a layered window and `UpdateLayeredWindow` with source alpha. This replaces the existing blit and adds pixel transfer on repaint. Layer alpha alone supplies no background blur. DWM's corner policy excludes per-pixel layered and region-shaped windows. Validate a composition clip + backdrop together for exact-radius glass. [Microsoft on window corners](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-rounded-corners) |
| Jagged preview and opaque Settings | `src/settings_view.py:19`, `src/settings_view.py:158`, `src/settings_view.py:175`, `src/settings_view.py:185`, `src/v08.py:751` | The preview simulates a tint using two-pixel-wide vertical strips. Their endpoints create stepped curves independently of the overlay window region. Settings paints solid client backgrounds. Caption styling does not install a client backdrop. | Draw the preview with coverage AA at the target DPI. A translucent Settings client needs a backdrop host and controls that let it through. |
| Real glass versus solid fallback | `src/v08.py:216`, `src/v08.py:222`, `src/v08_native.py:616`, `src/v08_native.py:205`, `src/v08.py:413` | Default Acrylic requests `SetWindowCompositionAttribute` policy 19, state 4 (Blur uses 3). Safe mode, high contrast, disabled Windows transparency, Solid, or a failed request lead to a full solid client fill. Glass uses a black GDI base and relies on composition. The diagnostic desktop path extends the frame and requests DWM attribute 38, value 3. An earlier stripe test measured 88–90% lower edge contrast with Accent, while desktop Acrylic returned success but painted uniform gray, RGB 84 (`README-v08.md:68`, `README-v08.md:70`). | Expose the effective backend/fallback reason. Keep accessibility fallbacks. Require backdrop pixels to respond to a controlled background before promoting an alternative backend. [DWM backdrop types](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwm_systembackdrop_type) |
| Tint default and clamp | `src/config.py:6`, `src/config.py:24`, `src/v08_settings.py:59`, `src/v08_settings.py:80`, `src/v08_settings.py:92`, `src/v09_settings.py:20`, `src/v08.py:217`, `src/v08.py:228`, `src/v08_native.py:621` | Fresh opacity is 100. Legacy normalization clamps 80–100. Current v8/v9 normalization reapplies explicitly saved integers at 10–100. Legacy import can select Solid. Default strength 76 gives round(76 × 100 / 170) = 45, then the dock's 46% extra transparency gives 24. These are accent tint percentages. A value of 100 on the slider alone does not prove an opaque window. Diagnostic desktop Acrylic receives no custom tint intensity. | Give tint opacity a direct, documented relationship to coverage, with 55% dock/island and 62% widget defaults. Preserve explicit settings and migration intent. |

### Baseline

**Perf before → after:** CPU idle **0.150% → N/A**, RAM **166.9 MB (159.2 MiB) → N/A**, open **636 ms → N/A**. Read-only audit, with a single measured configuration.

| Process | CPU (% of 16 logical processors) | Mean working set |
|---|---:|---:|
| GlassDesk Python host | 0.082% | 60.1 MiB |
| GlassDesk media PowerShell helper | 0.068% | 99.1 MiB |

Windows build 26300, Python 3.14.7, Tk 9.0.4, 96 DPI (100%), Tk scaling 1.333 pixels/point. GDI+ active, Accent selected. Normal v1.1 startup with fresh settings, on-demand and Win-key capture disabled in memory, profile writes disabled. Dock, collapsed island, clock and recovery were visible. Settings and Performance widget were closed. Startup was process creation to first Tk idle callback plus `DwmFlush`, with bytecode writes off. After 6 s settling, 21 samples spanned 20.14 s. CPU is the kernel-plus-user time delta divided by wall time and processor count. Summed working sets can count shared pages twice. The run finished before the coordination notice announcing Codex B’s 150% switch. No overlap with that announced switch was observed. DPI was queried at startup only. Another GlassDesk PID (9556) was present. Its counters were excluded, but scheduling and compositor contention could affect timing. Measured host 19948 and helper 16600 were gone after shutdown.

**Update intervals.** Stats first checks after 650 ms, then every 1,100 ms. It submits one outstanding read when the expanded island or Performance, Battery or Network is visible. CPU/RAM/GPU come from that worker. The clock checks every 1,000 ms. The visible Clock repaints each second with seconds enabled, otherwise on minute change. Date/calendar and the dock/island clock follow minute changes. Active audio uses 110 ms and inactive checks use 350 ms. Actual callbacks can run later while Tk is busy. `src/v08_island.py:43`, `src/v08_island.py:70`, `src/v08_island.py:97`, `src/v08_island.py:115`, `src/v08_telemetry.py:116`, `src/v08_widgets.py:57`, `src/v08_widgets.py:109`, `src/v08.py:494`.

### Migration comparison

Engineering estimates for this repository. Neither alternative was benchmarked.

| Option | Effort | Visual ceiling | RAM implications |
|---|---|---|---|
| PySide6 / Qt Quick | Medium–high. Retain Python models and Windows integrations, rebuild UI and input handling. | DPI-aware scene graph, smooth paths and responsive controls. Desktop blur and precise outer window clipping still require Windows integration. [Qt high DPI](https://doc.qt.io/qt-6/highdpi.html) · [Qt Quick scene graph](https://doc.qt.io/qt-6/qtquick-visualcanvas-scenegraph.html) | Python remains resident with Qt/QML and graphics resources. The current media helper remains unless replaced. |
| WinUI 3 / Windows Composition | High. Rebuild in XAML and port or bridge Python services, tray, no-activate overlays and hotkeys. | Native DPI-aware controls and system Acrylic/Mica. Exact silhouettes still require coordinated clipping and transparent hosting. [Microsoft system backdrops](https://learn.microsoft.com/en-us/windows/apps/develop/ui/system-backdrops) | Windows App SDK/XAML and graphics resources become the baseline. A full native port could retire Python and the helper. A bridge retains their cost. |

**Screenshots:** None produced. This audit changed no UI. The live sample was at 100%. Physical 150%/200% and the light/dark wallpaper matrix remain unverified.

**Acceptance criteria**

- [x] Toolkit and effective DPI mode identified with source and runtime evidence.
- [x] Transparency and corner methods identified by active branch and launcher.
- [x] Blurry, jagged and opaque paths explained. Prior pixel measurements are distinguished from this run.
- [x] Verdict and two migration alternatives compared on effort, visual quality and RAM.
- [x] No source files modified.

**Requests for other agents:** UI owner: verify the preview and shell icons at physical 150% and 200%. Architecture owner: decide whether system corners satisfy the design or exact per-surface radii require the composition prototype.

**Risks / things I'm unsure about:** The launch path and settings of the original screenshots are unknown. This run confirmed the selected backend, not the blur contrast or exact fallback in those screenshots. PMv2 at 96 DPI establishes awareness only. It does not certify image quality at 200%.
