# SET-3 verification

Branch `agent/set-hookup`

- [x] A Qt store write posted `GlassDesk.SettingsChanged` to the real recovery HWND in the test. The hidden Tk root dispatched the message and the desktop applied the tint, monitor, fullscreen behavior, taskbar mode, and search shortcut on the queued callback. The test also verified collision status and tray appearance reset. See `test_store_edit_is_deferred_and_applies_live`.
- [x] `rg -n 'ttk|Toplevel|settings_view' src/v08.py src/settings_qt` returned no matches. The Tk Settings page builder and `src/settings_view.py` were removed. The dock menu has a separately owned Tk app library that remains reachable from `src/v08_dock.py`.
- [x] Repeated opens reused the same child. The test checked the request to restore and focus the running child, relaunch after exit, and exact recovery HWND and safe mode arguments. A second test launched the real Qt module off-screen and verified clean exit after the recovery window closed. See `test_single_instance_focuses_running_child_and_relaunches_after_exit` and `test_settings_process_exits_when_recovery_window_closes`.
- [x] `python -m unittest discover -s tests` passed 112 tests. Coverage includes deferred toggle and exit, taskbar restore via the recovery hotkey handler, and Qt writes to the standard v0.8 profile.

Five fresh Python processes reached the first Qt frame in **655, 615, 630, 928, and 697 ms**, measured from process creation to Qt's `frameSwapped` signal. The median was **655 ms**, and the maximum was **928 ms**. The probe followed the app's window creation path with `QT_QPA_PLATFORM=offscreen` and `QT_QUICK_BACKEND=software`, using temporary profiles. Native Windows presentation timing remains a QA check.

Display QA should open Settings from the tray and confirm that a second request restores and focuses the minimized window. Change the tint and verify the overlays update while Settings stays open. Check Reset appearance in Qt and the tray, the Ctrl+Alt+Shift+G taskbar restore shortcut, and launch with the safe launcher. No desktop screenshots were captured.
