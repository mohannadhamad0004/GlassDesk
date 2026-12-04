# SET-1: Settings on PySide6 + QML (shell + Appearance page)

**Lane:** L2 or L3, whichever frees up first. **Model:** gpt-6.2-sol, Medium. **Time box:** 3h. **Branch:** `agent/set-qt-shell`.

## Goal
Criterion 9: Settings feels like a modern Windows 11 app. It's off Tkinter, with no dotted focus rectangles, no broken toggles at 150%/200%, and no raw dropdowns. This task builds the app shell and the Appearance page. SET-2 adds the remaining pages, and SET-3 wires it into the overlay process.

## Owns
`src/settings_qt/**` (new), `requirements-settings.txt` (new), `tests/test_settings_qt.py` (new). Reference: branch `agent/s1-b`, `spike/qml/` (copy what you need, don't import from `spike/`).

## Do
1. `python -m settings_qt [--settings <path>]` opens a frameless Windows 11 style window: Mica backdrop (`contracts/tokens.json` `glass.settings_backdrop`), a custom title bar with native-looking caption buttons, and a left navigation rail for the 6 pages (Appearance, Dock & Island, Widget gallery, Clock, Startup & Recovery, Search & Taskbar). Per-Monitor-V2. QML Controls with the token styling: toggles, sliders, segmented controls (radius `control`, accent fill), combo boxes with a styled popup, and a visible focus ring (not dotted).
2. **Appearance page** with full parity to Tk: backdrop (Acrylic/Blur/Solid), tint opacity (55–65 effective, per DESIGN), corner radius, color mode, palette, custom tint, animation speed and the anti-aliased "Live appearance" preview.
3. Data: load and normalize through `src/v09_settings.py` (`load` / `normalize`, imported read-only) and save atomically (temp file + `os.replace`, as `Desktop.change` does). After every save, broadcast a registered window message `GlassDesk.SettingsChanged` (`RegisterWindowMessageW`) with `HWND_BROADCAST`, or post it to the GlassDesk window found by class name. SET-3 adds the receiver.
4. Cold start under 1s (lazy-load pages other than Appearance).

## Done when
- [ ] `python -m settings_qt` runs from a fresh venv created from `requirements-settings.txt`
- [ ] Off-screen grabs (`QQuickWindow.grabWindow`) of the Appearance page at device pixel ratio 1.0/1.5/2.0, with a toggle in both states, a focused control and an open combo popup, in `docs/evidence/SET-1/`
- [ ] Unit tests: load/normalize round-trip, atomic save, message registration, every Appearance control maps to the right key
- [ ] `python -m unittest discover -s tests` passes (skip the Qt tests cleanly if PySide6 is absent)
