# L2-4 verification

Branch `agent/l2-pin-dialogs`

- [x] The dock source contains zero references to `Toplevel`, `ttk`, `messagebox`, `filedialog`, or `simpledialog`. Verified with `rg -n 'Toplevel|ttk|messagebox|filedialog|simpledialog' src/v08_dock.py`.
- [x] Both dock menus pass `--page dock --section pins`, and Review similar pins adds `--review`. The test checks the full launch command and confirms that repeat actions reuse the child. See `test_pin_menu_actions_pass_launch_flags_and_reuse_settings_process`.
- [x] An off-screen Qt subprocess opened review from the cold launch flags and switched to the pin manager after consuming a request from the existing recovery window. See `test_cold_settings_review_and_warm_pin_manager_offscreen`.
- [x] A pin saved through `SettingsStore` sent `GlassDesk.SettingsChanged` to a hidden Win32 recovery window. The deferred receiver reloaded the profile, added the pin to the dock model, and invoked dock surface placement. See `test_store_change_reaches_dock_model_and_surface_layout`.
- [x] `python -m unittest discover -s tests` passed all 145 tests in 14.4 seconds. `git diff --check` passed.

Display QA should try both dock commands with Settings closed, open on a different page, and minimized. Add an installed app, a file, and a website, then review similar pins and confirm the dock repaints after each save. Native foreground behavior and display presentation remain open QA checks. No on-screen screenshots were taken, and display scaling and wallpaper were untouched.
