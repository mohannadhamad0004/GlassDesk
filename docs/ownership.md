# File ownership (orchestrator-maintained)

One owner per file at a time. A task may edit only its "Owns" list. `contracts/` is orchestrator-only. Evidence under `docs/evidence/<task-id>/` is always allowed. Before every merge, `tools/premerge_scope.py <branch> <task-file>` must pass (TOOL-1 merged db5c9d4).

## Module map after Phase 0 (d94a3e9)
| Area | Modules |
|---|---|
| App startup | `src/app_startup.py` (`main`, DPI, root). `src/v11.py` / `src/v09.py` / `src/v10.py` are entry points |
| Desktop core | `src/desktop_core.py` (`Desktop`, layout, palette, tick, close), `src/desktop_common.py` (shared constants/helpers) |
| Dock | `src/desktop_dock.py` (dock items/placement), `src/v08_dock.py` (dock surface, menus, previews), `src/v08_shell.py` (shell icons) |
| Island | `src/desktop_island.py` (placement), `src/v08_island.py` (surface) |
| Widgets | `src/v08_widgets.py` |
| Windows/apps | `src/desktop_windows.py`, `src/window_tracker.py` |
| Hotkeys | `src/desktop_hotkeys.py`, `src/hotkeys.py` |
| Tray/recovery | `src/desktop_tray.py` |
| Taskbar | `src/desktop_taskbar.py`, `src/v09_taskbar.py` |
| Settings bridge | `src/desktop_settings.py` (launch, receiver, runtime sidecar), `src/settings_qt/**` (Qt app), `src/v08_settings.py` / `src/v09_settings.py` (schema/normalize) |
| Config (legacy v7) | `src/config.py` (shim), `src/config_paths.py`, `src/config_legacy.py` |
| Rendering core | `src/v08_native.py`, `src/windows_icons.py` |
| Media | `src/v08_media.py` |
| Search | `src/v09_search.py` |
| Compat shims | `src/v08.py`, `src/config.py`: re-exports only, never edited by lanes |

## Running (batch 9, from ~00:05)
| Task (session) | Owns |
|---|---|
| L4-3 QA (`-32`) | `tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**` |
| BUG-6 | `src/desktop_hotkeys.py`, `src/v09_search.py`, `src/v08_dock.py` (`popup` only), `src/v08_native.py` (WNDPROC dispatch guard only), `tests/test_popup_reentry.py` |
| SET-4 | `src/settings_qt/**`, `tests/test_settings_qt_icons.py` |
| L3-9a widget controls | `src/v08_widgets.py`, `src/desktop_tray.py` (tray menu), `src/desktop_settings.py` (`open_settings` page forwarding), `tests/test_widget_controls.py` |
| SET-5 Mica + page deep-links | `src/settings_qt/**`, `tests/test_settings_qt_mica.py` |
| orchestrator | `contracts/**`, `docs/**` (except `docs/qa`, `docs/evidence`), `tasks/**`, root `*.md` |

## Queued (start only when no running task overlaps)
| Task | Owns | Blocked by |
|---|---|---|
| L3-9b dock 'Show widget' | `src/v08_dock.py` (context menu), `tests/test_dock_show_widget.py` | BUG-6, L3-9a |
| BUG-4 GDI trend | `src/v08_native.py` (Canvas/buffer lifetime), `src/v08_shell.py`, `tests/test_gdi_lifetime.py` | BUG-6 (`v08_native.py`); re-measure after BUG-6 |
| MENU-1 glass menus | `src/v08_native.py`, `src/desktop_tray.py`, `src/v08_dock.py`, `src/v08_widgets.py`, `tests/test_popup_menu.py` | BUG-6, L3-9, BUG-4 |



