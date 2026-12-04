# S1 — Codex A: Clock spike in the current GDI+ stack (time-boxed)

**Goal:** show the best clock widget the current Python + Win32 + GDI+ stack can produce. It will be compared side by side with Codex B's PySide6/QML build of the same widget (`tasks/S1-codex-b.md`). This is a spike: polish over architecture, but keep the rest of the app working.

**Time-box:** 3 hours. At the limit, stop and report whatever you have.

## Scope (this spike only)
Codex B works only in `spike/qml/`, so for S1 you may edit:
- `src/v08_native.py` (window, corners, shadow, composition)
- `src/v08_widgets.py`: the clock branch only (`Widgets.clock`, around line 212)
- `src/v08.py`: `Desktop.background` (around line 413) only if the clock needs it

Gate every change behind the clock surface (or an env var such as `GLASSDESK_SPIKE_CLOCK=1`) so the dock, island and other widgets render exactly as before.

## Target (DESIGN.md tokens; hardcode them in one local dict marked `# S1 spike tokens`)
- 20px **anti-aliased** outer corners, crisp at 100/150/200%
- Real wallpaper blur behind the widget (Acrylic), tint `#141A24` at 0.62
- Layered drop shadow `0 8px 32px rgba(0,0,0,0.35)`
- 1px border `rgba(255,255,255,0.10)` plus a top highlight `rgba(255,255,255,0.16)`
- Clock text: Segoe UI Variable 40/600 with tabular numbers. Caption 11/500 `text.secondary`. Padding 16.
- Smooth hover: 120ms with ease-out `cubic-bezier(0.2,0,0,1)`, animating opacity/transform only, scaled by Animation speed

## The key question to answer
Can **real blur and AA 20px corners (plus shadow) coexist** on one Win32 window in this stack? Options to try, in order:
1. Accent/DWM backdrop with region-free composition + a per-pixel AA mask (for example, a composition/DirectComposition clip with a backdrop brush)
2. A layered window (`UpdateLayeredWindow`, premultiplied 32-bit BGRA) for AA corners and shadow, with blur from a separate backdrop window behind it, clipped to match
3. Your own better idea

If they cannot coexist, deliver the two best variants (A1: real blur + system 8px corners, A2: AA 20px + shadow + no or fake blur) and say exactly why.

## Display lock (shared screen with Codex B)
Before you change Windows display scaling or the wallpaper, run `ao report --needs-input "S1-A needs display lock"` and wait for the orchestrator's "go". When you finish, restore 100% scaling and the original wallpaper, then report "display released".

## Evidence
- Screenshots at 100/150/200% scaling, on a light wallpaper and a dark one (6 PNGs minimum per variant), including a zoomed crop of one corner at 200%. Save them in your session Artifacts as `S1-A-<variant>-<scale>-<light|dark>.png`.
- Perf, measured the same way as Codex B: launch the app with **only the clock widget visible** (dock, island and other widgets hidden through in-memory settings). Wait 6s, then sample 20s. Report idle CPU % (process CPU time ÷ wall time ÷ logical CPUs), RAM (summed working set of all app processes, MiB) and time to first visible paint (ms). Give numbers before your change and after it.

## Output
Report in the AGENTS.md format, saved in Artifacts as `S1-codex-a.md` and registered with `ao artifact add`. Include the coexistence verdict, the approach used, the files changed, and the perf table. Code stays **uncommitted** in your worktree.

## Rules
No commits, pushes, branches or PRs. Libraries may be installed if they help (list them with versions). Close every GlassDesk instance you start.
