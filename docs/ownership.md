# File ownership (orchestrator-maintained), SESSION v3

One owner per file at a time. A task edits only its "Owns" list (`tasks/v3/<task>.md`). `contracts/**` is orchestrator-only. Evidence under `docs/evidence/<task-id>/` is always allowed. Before every merge, `tools/premerge_scope.py <branch> tasks/v3/<task>.md` must pass.

## Running (from 14:11)
| Task (session) | Owns |
|---|---|
| A3 dock items (-69) | `src/dock_items.py`, `src/desktop_dock.py`, `src/v08_dock.py`, `tests/test_dock_items.py` |
| I1b levels panel (-70) | `src/island_panels/levels.py`, `tests/test_levels.py` |
| Q1 Quick setup (-71) | `src/settings_qt/**`, `tests/test_quick_setup.py` |
| QA-R (-63) | `tools/qa/**` (except `premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**` |
| orchestrator | `contracts/**`, `docs/**` (except `docs/qa`, `docs/evidence`, `docs/final`), `tasks/**`, root `*.md` |

Merged: A1a, A1b, A1c, A2, I1a, FIX-2.

## Queued (Phase A serial: A1a → A1b ∥ A1c → A2 → A3)
| Task | Owns |
|---|---|
| A1b widget colours | `src/v08_widgets.py`, `tests/test_theme_widgets.py` |
| A1c island/dock/search/tray colours | `src/v08_island.py`, `src/v08_dock.py`, `src/v09_search.py`, `src/desktop_tray.py`, `tests/test_theme_surfaces.py` |
| A2 island panel host | `src/island_host.py`, `src/v08_island.py`, `src/desktop_island.py`, `src/v09_settings.py` (keys `island_style`, `dock_stacks` only), `src/island_panels/__init__.py`, `tests/test_island_host.py` |
| A3 dock item model | `src/desktop_dock.py`, `src/v08_dock.py`, `src/dock_items.py` (new), `tests/test_dock_items.py` |

## Phase B lanes (after Phase A, per ORCHESTRATION.md "Session v3")
| Lane | Owns |
|---|---|
| B-Island | `src/island_panels/levels.py`, `src/island_style.py`, the island-style region of `src/island_host.py` (I2) |
| B-Panels | `src/island_panels/toggles.py`, `src/island_panels/shelf.py`, `src/system_controls.py`, `src/shelf_store.py` |
| B-Dock+Settings | `src/dock_stacks.py`, `src/dock_badges.py`, `src/settings_qt/**`, `src/wallpaper_theme.py` |



