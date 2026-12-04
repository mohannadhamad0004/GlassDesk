# S1 — Codex B: Clock spike in PySide6 + QML (time-boxed)

**Goal:** build the GlassDesk clock widget as a standalone PySide6 + QML app, at the same visual target as Codex A's GDI+ build (`tasks/S1-codex-a.md`), so the two can be compared side by side. This decides whether a migration is worth it.

**Time-box:** 3 hours. At the limit, stop and report whatever you have.

## Scope
- Create everything under a new `spike/qml/` folder: `main.py`, `Clock.qml`, `tokens.json` or `.qml`, `requirements.txt` and a short `README.md` covering how to run it.
- **Do not edit anything in `src/`.** Reuse the existing Python clock logic (time/date formatting, 12/24h, seconds, date format) by importing it from `src/` read-only. If something can't be imported cleanly, copy the minimum and note it.
- Install PySide6 (and anything else you need) into a venv at `spike/qml/.venv`. List versions in the report.

## Target (DESIGN.md tokens, defined once in the spike's token file)
- Frameless, tool-window style (no taskbar button), stays on the desktop
- Real **Acrylic** backdrop behind the window (DWM `DWMWA_SYSTEMBACKDROP_TYPE` = transient window, or `SetWindowCompositionAttribute` accent), tint `#141A24` at 0.62
- 20px **anti-aliased** corners, crisp at 100/150/200%, Per-Monitor-V2 DPI
- Drop shadow `0 8px 32px rgba(0,0,0,0.35)`. 1px border `rgba(255,255,255,0.10)` plus top highlight `rgba(255,255,255,0.16)`.
- Clock: Segoe UI Variable 40/600 with tabular numbers. Caption 11/500 at `rgba(255,255,255,0.62)`. Padding 16.
- Hover: 120ms with ease-out `cubic-bezier(0.2,0,0,1)`, animating opacity/scale only
- Update once per second (or per minute when seconds are off), not by polling faster

## The key question to answer
Can Qt give **real blur and AA 20px corners (plus shadow) together** on Windows? If the acrylic stays rectangular behind a rounded QML rectangle, say so and show the best workaround you found.

## Display lock (shared screen with Codex A)
Before you change Windows display scaling or the wallpaper, run `ao report --needs-input "S1-B needs display lock"` and wait for the orchestrator's "go". When you finish, restore 100% scaling and the original wallpaper, then report "display released".

## Evidence
- Screenshots at 100/150/200% scaling, on a light wallpaper and a dark one (6 PNGs), plus a zoomed crop of one corner at 200%. Save them in your session Artifacts as `S1-B-qml-<scale>-<light|dark>.png`.
- Perf, measured the same way as Codex A: launch the spike, wait 6s, then sample 20s. Report idle CPU % (process CPU time ÷ wall time ÷ logical CPUs), RAM (summed working set of all spike processes, MiB) and time to first visible frame (ms). Also report the venv size on disk.

## Output
Report in the AGENTS.md format, saved in Artifacts as `S1-codex-b.md` and registered with `ao artifact add`. Include the coexistence verdict, a migration-effort estimate for dock, island, 7 widgets and Settings, and the perf table. Code stays **uncommitted** in your worktree.

## Rules
No commits, pushes, branches or PRs. Don't touch `src/` or `tests/`. Close every process you start.
