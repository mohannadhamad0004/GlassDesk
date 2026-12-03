# ORCHESTRATION.md — how Claude + 2 Codex run GlassDesk

## Setup (once)
1. Put `AGENTS.md`, `DESIGN.md`, `ORCHESTRATION.md` and `tasks/` in the repo root.
2. In the Orchestrator app, create **one worktree per agent**: `wt-claude`, `wt-codex-a`, `wt-codex-b`, all branched from the same base.
3. Set the base instructions for each agent to: "Read AGENTS.md and DESIGN.md first. Follow them strictly."
4. Fix the Codex credits ("workspace is out of credits") before starting. A run that dies mid-task leaves half-done worktrees.

## The loop (repeat for every phase)
```
Claude: write task files (one per Codex, no overlapping folders)
   ↓
Codex A ‖ Codex B  (in parallel, own worktrees)
   ↓
Each Codex: report (AGENTS.md format) + screenshots + perf numbers
   ↓
Claude: review the diff against acceptance criteria and DESIGN.md
   → pass: Mohannad merges and commits
   → fail: Claude writes a short fix task, with a reason for each item
```

## Phases
| Phase | Codex A (platform) | Codex B (UI) | Exit criteria |
|---|---|---|---|
| **T0 Audit** | Map the rendering stack: DPI awareness, how windows are made transparent, how corners are drawn, where blur comes from | Map the UI code: where styles live, hardcoded values, component list | Claude decides: fix the current stack, or migrate |
| **T1 Foundation** | Per-Monitor-V2 DPI, per-pixel alpha windows, native acrylic, DWM rounded corners | Token file wired in, all hardcoded values replaced | Crisp at 200%, smooth corners, see-through glass |
| **T2 Surfaces** | Media session + system stats pushed on change (no UI polling) | Dock, island and widgets rebuilt on the tokens | Matches DESIGN.md per-surface notes |
| **T3 Polish & perf** | Idle CPU under 1%, open under 100ms | Motion, hover states, settings restyle | Before/after screenshots approved |

## Prompt to give Claude (orchestrator) at the start of each phase
> You are the orchestrator for GlassDesk. Read AGENTS.md, DESIGN.md and the reports in `docs/reports/`. Write `tasks/<phase>-codex-a.md` and `tasks/<phase>-codex-b.md`. Each task needs a goal, the exact files in scope, steps, acceptance criteria, and the screenshots and perf numbers to collect. The two tasks must not touch the same files. Do not write implementation code yourself unless it's in `contracts/`.

## Why last run underdelivered (avoid these)
- **"Final visual polish" was one big vague task.** Split it into one surface per task, with measurable criteria.
- **No shared tokens.** Each agent guessed the values.
- **Nobody checked screenshots at high DPI.** That's where blur and jagged corners show up.
- **The root cause is likely the rendering method, not styling.** No amount of polish fixes a non-DPI-aware window or color-key transparency. T0 has to find this first.
