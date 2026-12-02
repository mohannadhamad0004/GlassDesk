# GlassDesk v0.8

Run `Start-GlassDesk-v08.cmd` on Windows 11 with Python and Tcl/Tk from the Python installer. Close other GlassDesk versions first. Use the **GD** edge button or the GlassDesk tray icon to show or hide the overlays. Right-click either to open Settings, control individual surfaces, or exit. The default keyboard shortcut is Ctrl+Alt+G.

GlassDesk v0.8 uses a separate `%LOCALAPPDATA%\GlassDesk\settings-v08.json` file. On first launch it reads v0.7 preferences and pins from `settings.json`. Imported pins keep their order. The v0.7 launchers still read their original file.

The dock, island, and widgets each render their contents into their own Win32 window. Acrylic is optional. It uses a Windows accent policy that can change between Windows releases. GlassDesk falls back to solid when the API is unavailable or rejected, Windows transparency is disabled, high contrast is active, or safe mode is selected. Windows chooses the acrylic corner shape. The full radius setting is available in solid mode.

Use `Start-GlassDesk-v08-Safe.cmd` to start with solid surfaces and open Settings. Use `--settings <path>` with either v0.8 launcher for a disposable profile.

Run the regression suite with `py -3 -B -m unittest discover -s tests -v`.

## M1 Windows validation

The default acrylic renderer remains the Win32 Accent Acrylic policy, with an opaque solid surface used when acrylic is unavailable or disabled. On the Windows 11 test host (build 26300, 1920x1080 at 96 DPI), GDI+ rendered the actual foreground text while GDI drew the surface controls over an owned synthetic backdrop. A pixel-edge comparison on the same static stripe pattern reduced mean one-pixel edge contrast from about 10.4-11.0 to 1.15-1.36 (about 88-90%); the 90th-percentile contrast fell from about 29 to 2-3. The captured surface remained readable, rounded, tinted, and clickable.

The documented DWM Desktop Acrylic experiment (`DwmExtendFrameIntoClientArea` plus `DWMWA_SYSTEMBACKDROP_TYPE=DWMSBT_TRANSIENTWINDOW`) returned success but rendered a uniform gray panel (RGB 84, zero measured row variance) over the same backdrop. It is not treated as a verified blur or as the production renderer on this host. Solid mode remained the opaque reference. The accent policy uses the less-stable `SetWindowCompositionAttribute` API, so Windows updates may change or remove it; the solid fallback remains necessary.

Live checks used a disposable v0.8 profile and synthetic windows only: GDI+ text, the seven-pin dock at top and bottom, island expand/collapse, and the two-window switch menu. A later review found stale outlines during animated HWND resizing. The resize tween has been removed: changed geometry is applied in one `SetWindowPos` call, while show/hide retains the short `AnimateWindow` transition. This avoids repeated resize frames but means repositioning/resizing itself is not animated; a fresh visual confirmation of this change is still outstanding. In the solid-mode check, the Windows taskbar state was `1` before and after the app run (auto-hide unchanged). An idle sample was about 47.6 MiB working set and 0.078 CPU seconds over four seconds; this is a single-host spot measurement, not a performance benchmark.

The 28 original regression tests were included in three consecutive full-suite runs; each run passed all 32 tests (the original 28 plus four v0.8 migration/settings tests). The compatibility test round-trips the 22 legacy schema entries with the version advanced to 8, and verifies all seven pins remain ordered. Packaged-app matching is covered by an Application User Model ID test. The Microsoft Store was found on the host but was not launched; no packaged Store window was available for a live activation check.

The supplied 17.2-second, 30 fps reference video was compared visually: it features a blue/cyan music island with track metadata and playback controls over a photographic blurred background. M1 validates the glass surface, dock, time display, settings compatibility, and shell interactions; it does not implement media-session data or playback controls and does not reuse the reference's assets or branding. The synthetic reference, Accent Acrylic, DWM, solid-mode, and window-switch captures are the validated comparison evidence. The expanded-dock, bottom-dock, and resize-GIF artifact paths are currently sanitized placeholders, not fresh application captures; new crop-safe captures remain outstanding.

The Win-key tap state machine and ordinary chord-modifier handling have automated tests only. Physical standalone Win taps and Win chords were not validated on this host. DPI validation was limited to the primary 1920x1080 display at 96 DPI; mixed-DPI and multi-monitor behavior remain unverified. Packaged-app window activation remains unverified.

### Boundaries and M2 plan

- `src/v08_native.py` owns HWND creation, GDI/GDI+ drawing, compositor requests, hit-testing, tray integration, and surface animation.
- `src/v08.py` owns surface layout/content, settings UI, hotkey wiring, and scheduling of window scans.
- `src/hotkeys.py` owns the standalone Windows-key tap state machine and keyboard-hook lifecycle.
- `src/window_tracker.py` owns read-only window discovery, executable/AppUserModelID matching, and guarded activation.
- `src/v08_settings.py` owns v0.8 normalization and one-way import from the v0.7 settings file; `tests/test_v08_runtime.py` and `tests/test_v08_settings.py` cover parity and schema behavior.

M2 should add a media-session model and metadata/transport controls to the island, update it from Windows media-session events, and test media state transitions and packaged-app activation without coupling media logic to the native compositor. Keep Accent rendering as a compatibility fallback unless a validated, documented replacement is available.

### References

- [DWM system backdrop types](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwm_systembackdrop_type)
- [Custom window frames using DWM](https://learn.microsoft.com/en-us/windows/win32/dwm/customframe)
- [Acrylic material](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)
