# GlassDesk v0.8

Run `Start-GlassDesk-v08.cmd` on Windows 11 with Python and Tcl/Tk from the Python installer. Close other GlassDesk versions first. Use the **GD** edge button or the GlassDesk tray icon to show or hide the overlays. Right-click either to open Settings, control individual surfaces, or exit. The default keyboard shortcut is Ctrl+Alt+G.

GlassDesk v0.8 uses a separate `%LOCALAPPDATA%\GlassDesk\settings-v08.json` file. On first launch it reads v0.7 preferences and pins from `settings.json`. Imported pins keep their order. The v0.7 launchers still read their original file.

The dock, island, and widgets each render their contents into their own Win32 window. Acrylic is optional. It uses a Windows accent policy that can change between Windows releases. GlassDesk falls back to solid when the API is unavailable or rejected, Windows transparency is disabled, high contrast is active, or safe mode is selected. Windows chooses the acrylic corner shape. The full radius setting is available in solid mode.

Use `Start-GlassDesk-v08-Safe.cmd` to start with solid surfaces and open Settings. Use `--settings <path>` with either v0.8 launcher for a disposable profile.

Run the regression suite with `py -3 -B -m unittest discover -s tests -v`.

## Floating Dock

The dock uses Windows shell icons for installed applications and marks running pins with a thin indicator. Click a running pin to switch to its window. A pin with several windows opens live previews. Its right-click menu lists all tracked windows and offers an option to start a new instance.

Drop an executable, Windows shortcut, or Internet shortcut onto the dock to pin it. Drag a pin to another pin to move it. Use **Add apps and websites** from the dock menu to search installed apps, browse for a file, or enter a website. The clock opens volume, network, battery, and GlassDesk settings controls.

Set the dock edge, icon magnification, or auto-hide in **Settings > Placement**. Overflow uses a page control so pins stay reachable. Auto-hide leaves a small reveal handle on the selected edge and does not change Windows taskbar settings.

PID-scoped Windows checks at 96 DPI covered all four dock edges, native icon rendering, simulated mouse hover, drag reorder and profile persistence, auto-hide and reveal, and two live thumbnails sourced from owned synthetic windows. Acrylic remained active over the synthetic backdrop. Store activation and launching applications or links were excluded from these isolated checks.

## Dynamic Island

Click the island header or its plus button to expand the media card. The card shows artwork, progress, supported transport controls, and audio output levels on devices with peak meters. It also shows CPU, GPU, RAM, battery, and whether Codex or Claude processes are running. The **Notices** button shows GlassDesk status messages. Windows notifications from other apps require notification-listener permission and are currently outside GlassDesk's scope.

The island's edge, alignment, and Windows media access are independent of the dock. Close the island with **×** and restore it from the GlassDesk tray menu or Settings. GlassDesk suppresses the island when it detects a fullscreen foreground window on the same monitor.

The isolated Windows recording used owned synthetic artwork and a track fixture in the running Windows interface. It exercised 12 distinct expansion and collapse sizes and verified island-only hiding. The installed Windows media-session API and telemetry adapters responded on the host. Live transport actions against another application were excluded.

## Widgets and appearance

Enable individual widgets in **Settings > Widgets**. Unlock widgets to move a card by its title strip or resize it from its marked lower-right corner. Moving and resizing saves the card's position and size. **Reset widget positions** restores the default arrangement and retains selections.

Choose a digital or analog clock, optional seconds, 12- or 24-hour time, and a date format in **Clock**. The calendar supports month navigation and day selection. Music shares the island's media session. Performance, Battery, and Network use local system data.

In **Appearance**, choose Acrylic, Blur, or Solid, and adjust the tint, opacity, corner radius, and animation speed. Windows controls the blur radius for each glass material. Appearance changes update visible overlays immediately. **Startup & Recovery** includes optional launch at Windows sign-in. It creates a single GlassDesk shortcut in the current user's Startup folder only when enabled, and removes it when disabled. Startup changes are disabled for alternate settings profiles and during safe mode.

The Windows checks used a synthetic music fixture, actual telemetry, and a disposable widget layout. Moving and resizing the analog clock persisted, the calendar moved to the next month, and the Appearance tab and Blur material rendered. Startup shortcut creation, replacement, and removal were exercised in a temporary folder.

## M1 Windows validation

The default acrylic renderer remains the Win32 Accent Acrylic policy, with an opaque solid surface used when acrylic is unavailable or disabled. On the Windows 11 test host (build 26300, 1920x1080 at 96 DPI), GDI+ rendered the actual foreground text while GDI drew the surface controls over an owned synthetic backdrop. A pixel-edge comparison on the same static stripe pattern reduced mean one-pixel edge contrast from about 10.4-11.0 to 1.15-1.36 (about 88-90%); the 90th-percentile contrast fell from about 29 to 2-3. The captured surface remained readable, rounded, tinted, and clickable.

The documented DWM Desktop Acrylic experiment (`DwmExtendFrameIntoClientArea` plus `DWMWA_SYSTEMBACKDROP_TYPE=DWMSBT_TRANSIENTWINDOW`) returned success but rendered a uniform gray panel (RGB 84, zero measured row variance) over the same backdrop. It is not treated as a verified blur or as the production renderer on this host. Solid mode remained the opaque reference. The accent policy uses the less-stable `SetWindowCompositionAttribute` API, so Windows updates may change or remove it; the solid fallback remains necessary.

Live checks used a disposable v0.8 profile and synthetic windows. The earlier checks exercised GDI+ and the two-window switch menu. The PID-scoped recapture verified the seven-pin dock with all three built-ins at both edges and the island resizing from 240×44 to 322×152 and back at 96 DPI. Position and size change in one `SetWindowPos` call. Discarding the old resize pixels, painting into an off-screen buffer, and flushing the resize paint removed the stale outlines in the sampled frames. Show/hide retains the short `AnimateWindow` transition. Both owned processes exited normally in each recapture, all test HWNDs were gone, and taskbar auto-hide was enabled before and after. The earlier idle sample was about 47.6 MiB working set and 0.078 CPU seconds over four seconds on this host.

All 32 tests passed from a clean export of `0830bbb`. The follow-up adds a dock pagination regression test for all seven pins with built-ins enabled and for the maximum pin count on a constrained work area. The compatibility test round-trips the 22 legacy schema entries with the version advanced to 8 and verifies the seven imported pins keep their order. Packaged-app matching is covered by an Application User Model ID test. The Microsoft Store was found on the host. Live Store activation remains pending.

The supplied 17.2-second, 30 fps reference video shows a blue/cyan music island with track metadata and playback controls over a blurred photographic background. The GlassDesk island shows the time and desktop controls. The recapture artifacts are `m1-top-dock.png`, `m1-bottom-dock.png`, `m1-expanded-island.png`, `m1-island-resize.gif`, and `m1-resize-backdrop-reference.png`. Each crop lies inside the owned synthetic backdrop. In an area of the expanded island without controls, the same backdrop pattern remained visible with mean one-pixel edge contrast dropping from 22.49 to 1.22 (94.6%).

The Win-key tap state machine and ordinary chord-modifier handling have automated tests only. Physical standalone Win taps and Win chords were not validated on this host. DPI validation was limited to the primary 1920x1080 display at 96 DPI; mixed-DPI and multi-monitor behavior remain unverified. Packaged-app window activation remains unverified.

### Module boundaries

- `src/v08_native.py` owns HWND creation, GDI/GDI+ drawing, compositor requests, hit-testing, tray integration, and surface animation.
- `src/v08.py` owns surface layout/content, settings UI, hotkey wiring, and scheduling of window scans.
- `src/v08_dock.py` owns dock rendering, pin interactions, auto-hide, and preview lifetime.
- `src/v08_shell.py` owns shell icon handles, file-drop decoding, DWM thumbnail registration, and shell queries.
- `src/v08_island.py` owns island presentation, animation, and local notices. `src/v08_media.py` and `src/v08_media.ps1` own Windows media sessions. `src/v08_telemetry.py` owns system and audio-level sampling.
- `src/v08_widgets.py` owns widget rendering, geometry, visibility, and input. `src/v08_startup.py` and `src/v08_startup.ps1` own the optional sign-in shortcut.
- `src/hotkeys.py` owns the standalone Windows-key tap state machine and keyboard-hook lifecycle.
- `src/window_tracker.py` owns read-only window discovery, executable/AppUserModelID matching, and guarded activation.
- `src/v08_settings.py` owns v0.8 normalization and one-way import from the v0.7 settings file; `tests/test_v08_runtime.py` and `tests/test_v08_settings.py` cover parity and schema behavior.

### References

- [DWM system backdrop types](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwm_systembackdrop_type)
- [Custom window frames using DWM](https://learn.microsoft.com/en-us/windows/win32/dwm/customframe)
- [Acrylic material](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)
