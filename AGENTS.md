# AGENTS.md — rules for every agent on GlassDesk

Read this file and DESIGN.md before every task. If a task conflicts with these rules, stop and report.

## Roles
| Agent | Role | Owns (may edit) | Never edits |
|---|---|---|---|
| Claude | Orchestrator, architect, UI lead, reviewer | `docs/`, `DESIGN.md`, `contracts/`, task files | — (reviews everything) |
| Codex A | Platform / rendering / system layer | `src/v08_native.py`, `src/native_glass.py`, `src/platform_api.py`, `src/v08_shell.py`, `src/v08_telemetry.py`, `src/v08_media.*`, `src/hotkeys.py`, `src/window_tracker.py`, `src/windows_icons.py` | UI surface files |
| Codex B | UI surfaces / widgets / tests | `src/v08_dock.py`, `src/v08_island.py`, `src/v08_widgets.py`, `src/settings_view.py`, `src/v08_settings.py`, `src/v09_search.py`, `src/v09_taskbar.py`, `tests/` | platform files |
| Shared (Claude only) | Entry points, config, contracts | `src/v08.py`, `src/v09.py`, `src/v10.py`, `src/v11.py`, `src/config.py` | — |

If you need a change in a file you don't own, put it under "Requests" in your report.

## Hard rules
1. **No git commits, pushes or PRs.** Ever. This overrides any Orchestrator worker profile that says to push, open PRs or fix CI by pushing. Leave all changes uncommitted in your worktree. Mohannad commits.
   Report progress with `ao report --checkpoint` / `--needs-input` / `--done` instead.
2. **Stay in your folders.** If you need a change outside them, write it under "Requests" in your report. Don't make the change yourself.
3. **Contracts are frozen.** `contracts/` (data shapes, events, settings schema) changes only through Claude.
4. **One task = one small, verifiable change.** No drive-by refactors. No new features that aren't in the task.
5. **No magic numbers in UI.** Every color, radius, spacing, blur, duration comes from DESIGN.md tokens.
6. **Visual proof is required.** Every UI-affecting task ends with screenshots at 100%, 150% and 200% Windows scaling, on a light wallpaper and a dark one.
7. **Performance proof is required.** Report idle CPU %, RAM (MB) and time to open, measured before and after.

## Report format (end every task with this)
```
## Report — <task id>
Changed files:
What I did (3–6 bullets):
Screenshots: <paths>
Perf before → after: CPU idle __% → __% | RAM __MB → __MB | open __ms → __ms
Acceptance criteria: [x]/[ ] each one
Requests for other agents:
Risks / things I'm unsure about:
```
