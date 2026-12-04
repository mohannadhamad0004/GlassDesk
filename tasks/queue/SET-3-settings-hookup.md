# SET-3: Wire the Qt Settings into GlassDesk and retire the Tk Settings

**Lane:** L2 (after SET-2). **Model:** gpt-6.2-sol, Medium. **Time box:** 2h. **Branch:** `agent/set-hookup`. **Start after:** SET-2 merged.

## Owns
`src/v08.py` (**only** `Desktop.open_settings`, the Tk settings builder methods, the footer/style helpers used only by Settings, and a new settings-message receiver; don't touch the hotkey/show path, which belongs to L1-3), `src/settings_view.py` (delete it if it becomes unused), `src/settings_qt/**`, `tests/test_settings_hookup.py` (new)

## Contract defined by SET-2 (implement it exactly)
- Launch: `python -m settings_qt --settings <profile> --overlay-window <RECOVERY_HWND> [--safe]`.
- `GlassDesk.SettingsChanged` (registered message): reload the profile and apply it.
- `GlassDesk.SettingsAction` (registered message) sent to the recovery HWND: `WPARAM 1` = toggle the overlays, `2` = exit, `LPARAM 0`. Defer both to the Tk thread.
- Runtime sidecar: write `profile.with_suffix('.runtime.json')` (for example `settings-v09.runtime.json`) atomically after startup and after every apply: `{"search_hotkey": "<configured key>", "search_hotkey_collision": <bool>}`. Delete it on orderly shutdown.

## Do
1. `open_settings` (tray menu, recovery, any hotkey that opens Settings) launches `python -m settings_qt --settings <active profile path>` as a single instance: if it's already running, bring it to the front. Use the same interpreter as GlassDesk. Settings cold start < 1s.
2. Receiver: GlassDesk registers `GlassDesk.SettingsChanged` (SET-1) and, on receipt, reloads the profile through `v09_settings.load` and applies it live through the existing apply path (`Desktop.change` semantics: layout, palette, shortcuts, taskbar mode, monitor). No restart.
3. Remove the Tk Settings UI (`settings_view.py` and the Tk builders in `v08.py`). Tk may remain only as the invisible event-loop host if the overlays still need it. Nothing Tk-styled is visible to the user.
4. Runtime status: GlassDesk writes the runtime-status contract that SET-2 defined (see SET-2's done report), for example the search/overlay hotkey registration result. Write it atomically next to the profile after every apply, so the Qt pages can show collisions as an InfoBar.
5. Recovery stays: safe mode, the taskbar restore shortcut and "Reset appearance" work from the Qt app and from the tray/recovery menu.

## Done when
- [ ] A test changes a setting through `settings_qt.store`, posts the message, and asserts that GlassDesk applied it (without a display: construct the Desktop with a hidden root)
- [ ] A grep shows no remaining Tk Settings widgets (`ttk`, `Toplevel` for Settings)
- [ ] Single-instance launch tested
- [ ] `python -m unittest discover -s tests` passes. QA must check: open Settings from the tray, change tint and see the overlays update live, reset appearance, and use safe mode
