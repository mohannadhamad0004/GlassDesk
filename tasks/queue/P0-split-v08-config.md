# P0: Split `v08.py` and `config.py` into per-surface modules (Phase 0, single agent)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h (report at the limit; a follow-up P0b finishes anything left). **Branch:** `agent/p0-split`.
**Runs alone:** no other builder runs while P0 is open (ORCHESTRATION.md "Conflict prevention" §1). It starts only after every in-flight branch has merged.

## Goal
Remove the merge hot spot. Today `src/v08.py` (677 lines, one `Desktop` god class) is edited by almost every lane. Behaviour is **unchanged**: this is a pure move refactor.

## Owns (the only files you may touch)
`src/v08.py`, `src/config.py`, the new modules listed below, `tests/test_phase0_split.py` (new). Update imports in other files **only** where a moved name is no longer reachable through the `v08` / `config` shims (there should be none).

## Target layout
| New module | Takes from `v08.py` |
|---|---|
| `src/app_startup.py` | `main()`, DPI awareness / process setup, root creation, `Desktop(...)` construction |
| `src/desktop_core.py` | `class Desktop(...)` composed from the mixins below, plus `__init__`, `defer`, `surface_event`, `display_changed`, `select_display`, `palette`, `layout`, `place`, `tick`, `close`, and `personalize` / `high_contrast` / `edge_position` |
| `src/desktop_dock.py` | `DockMixin`: `entries`, `dock_items`, `place_dock` |
| `src/desktop_island.py` | `IslandMixin`: `place_island` |
| `src/desktop_windows.py` | `WindowsMixin`: `app_windows`, `scan_windows`, `poll_windows`, `show_windows`, `focus_window`, `launch` |
| `src/desktop_hotkeys.py` | `HotkeyMixin`: `refresh_hotkey`, `poll_hotkeys`, `toggle`, `open_search` |
| `src/desktop_tray.py` | `TrayMixin`: `place_recovery`, `paint_recovery`, `background`, `button`, `tray_action`, `menu`, `reset_appearance` |
| `src/desktop_taskbar.py` | `TaskbarMixin`: `apply_taskbar`, `restore_taskbar` |
| `src/desktop_settings.py` | `SettingsMixin`: `change`, `apply_settings`, `settings_receiver`, `reload_settings`, `refresh_settings_hotkeys`, `write_settings_runtime`, `open_settings`, `sync_widget_controls` |
| `src/config_paths.py` | `config_path` |
| `src/config_legacy.py` | v7 `DEFAULT`, `THEMES`, `normalize`, `load`, and save |

(Adjust which mixin holds a method if the current code says otherwise; one responsibility per module is the rule.)

- `src/v08.py` becomes a **shim**: `from desktop_core import *`, `from app_startup import main`, plus any name tests or `v09.py` use (`Desktop`, `main`, `PALETTES`, `TINTS`, …). Keep `python src/v11.py` working.
- `src/config.py` becomes a shim that re-exports the same public names.
- Shared module-level state (constants, `PALETTES`, `TINTS`, imports such as `native`, `settings`) lives in `desktop_core.py` or a small `desktop_common.py`. No circular imports: the mixins import only `desktop_common` and leaf modules.

## Done when
- [ ] Every module listed exists, and none of them is over ~200 lines. `v08.py` and `config.py` are shims under 30 lines each
- [ ] `tests/test_phase0_split.py`: every previously public name is still importable from `v08` and `config`; `Desktop`'s MRO contains each mixin; no method is defined twice; `python -c "import v11"` works from `src/`
- [ ] **The full suite passes** (`python -m unittest discover -s tests`), with the same test count as before plus the new test
- [ ] `git diff --stat` shows moves only (no behaviour edits). List any line you had to change beyond imports, and why
- [ ] Before reporting done: merge the latest `agent/integration`, rerun the full suite and commit
