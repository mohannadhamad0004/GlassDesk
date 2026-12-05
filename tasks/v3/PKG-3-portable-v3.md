# PKG-3: GlassDesk v3.0 portable ZIP + clean-extract smoke (after QA-F2b passes)

**Time box:** 1h. **Branch:** `agent/v3-pkg3`. **Start after:** QA-F2b passes **and** DOCK-V1 + DOCK-V2 are merged and QA-D passes (amended 23:42, Mohannad's dock notes, V18/V19). Build from the final `agent/integration` head (record its SHA). Runs in the QA lane slot: it launches the app visibly, so **it is the only process using the display** (V9: never stop the user's own GlassDesk; V14: never ask Mohannad; restore everything).

## Owns
`tools/build_portable.py`, `tools/PortableLauncher.cs`, `tests/test_portable_build.py`, `requirements.txt` (**only** to add any runtime dependency that is imported but missing). `.gitignore` already ignores `dist/`.

## Do
1. Add version **3.0** to the builder (`DEFAULT_VERSION` stays as-is or becomes 3.0; `--version 3.0` must work). The v3 entry point is `src/v11.py`. Compile the launcher as a **GUI-subsystem exe (`/target:winexe`)**, so no console window ever appears, and start Python with `pythonw`/`CREATE_NO_WINDOW`.
2. Bundle every pinned dependency in `requirements.txt` + `requirements-settings.txt`: the winrt projections (`Windows.Devices.Radios`, `UI.Notifications`, `UI.Notifications.Management`, `ApplicationModel`, `Media.Control`, plus any others), PySide6, `contracts/`, `src/settings_qt` QML, and every git-tracked `src/` file. Fail the build if any import in `src/` can't be resolved in the bundled environment (an import-scan test).
3. Output exactly **`dist/GlassDesk-v3.0-portable.zip`** (not committed).
4. **Clean-extract smoke:** extract to a brand-new temp folder outside the repo, launch `GlassDesk.exe` via `ShellExecute` (as a double-click would), and verify: no console window ever exists for the process tree (enumerate `ConsoleWindowClass` windows owned by the tree), and the dock, island and all 7 widgets appear (`EnumWindows` + titles/classes + one screenshot). Then open Settings from the tray/dock and verify that the Qt Settings window appears (screenshot). Close everything you started and remove the temp folder.

## Done when
- [ ] `dist/GlassDesk-v3.0-portable.zip` exists. The report gives its **absolute path and size** (bytes and MiB) and the head SHA
- [ ] The import-scan + version-3.0 + no-console tests pass, and the full suite passes
- [ ] Smoke evidence (window list, 2 screenshots) in `docs/evidence/PKG-3/`
- [ ] `tasks/v3/README.md` §6 (scope check). Local commits only
