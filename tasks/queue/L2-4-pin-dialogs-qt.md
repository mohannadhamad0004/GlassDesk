# L2-4: Retire the Tk pin dialogs from the dock (lane L2)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l2-pin-dialogs`. **Start after:** L2-2 merged.

## Goal
No Tk-styled window is visible to the user. The dock's "Pin library", "Browse…", "Add a website" and "Review similar pins" are Tk `Toplevel`/`ttk`/`messagebox`/`filedialog`/`simpledialog` windows (`src/v08_dock.py` ~583–680). The Qt Settings Dock & Island page already has `PinManager.qml` / `PinFileDialog.qml` for the same operations (SET-2).

## Owns
`src/v08_dock.py` (the library/review/choose_file/choose_website code only), `src/settings_qt/**` (only if the Dock page needs a deep-link argument), `tests/test_dock_pins_qt.py` (new)

## Do
1. "Pin library…" / "Review similar pins…" in the dock context menu open the Qt Settings at the Dock & Island page's pin manager. Use the SET-3 launch path (`Desktop.open_settings`), plus a `--page dock --section pins [--review]` argument handled in `settings_qt`.
2. Delete the Tk dialog code and the `tkinter` `filedialog`/`simpledialog`/`ttk`/`messagebox` imports from `v08_dock.py`.
3. The pin changes made in Qt apply live through the SET-3 receiver. The dock repaints with the new pins.

## Done when
- [ ] A grep of `v08_dock.py` shows no `Toplevel`, `ttk`, `messagebox`, `filedialog` or `simpledialog`
- [ ] Tests: the menu action launches Settings with the right page arguments, and a pin added through `settings_qt.store` plus the SettingsChanged message shows up in the dock model
- [ ] `python -m unittest discover -s tests` passes
