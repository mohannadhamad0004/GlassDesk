# ORCHESTRATION.md: how Claude + the Codex workers run GlassDesk (autonomy experiment)

The goal and the definition of done are in GOAL.md. The orchestrator's authority is in CLAUDE.md. The fixed rules are in AGENTS.md.

## Loop
```
Orchestrator: plan the phase and write task files (rules, scope, "done when", time box)
   ↓
Codex workers build in parallel on their own agent/* branches
   ↓
Workers report with evidence (screenshots, 400% crops, perf numbers)
   ↓
Orchestrator reviews against GOAL.md and DESIGN.md
   → pass: merge into agent/integration
   → fail: short fix task, with a reason for each item
   ↓
Update docs/run-log.md, then start the next phase
```
Mohannad merges `agent/integration` into `main` only after his own acceptance test at the end.

## Run log (`docs/run-log.md`): the orchestrator keeps it updated
- Experiment start time, plus the start and end time of every phase
- Codex tokens and account usage per phase (from the app's account screen), and Claude usage
- Number of fix rounds per task
- GOAL.md criteria status after each phase (PASS/FAIL table)
- "Decisions": every point where you would have asked Mohannad, with what you decided and why
- Final: total wall-clock time, total tokens, total rounds, final criteria table

## Token budget (applies to every task from now on)
- **Model and effort:** workers run **`gpt-6.2-sol` at Medium** by default (`ao spawn --agent codex --model gpt-6.2-sol --effort medium`). Switch to **`gpt-6.2-astra` at High** only for hard rendering/compositor/DPI problems, and only **after Sol has failed once** on that task. Say why in the task file, and log every model switch in `docs/run-log.md` ("Model switches").
- **Scope:** **one widget or one bug per task.** Split anything bigger.
- **Screenshots:** **only one worker uses screenshots and the shared display at a time.** The orchestrator hands out the display lock. Everyone else works without captures until they get "go", and every worker restores 100% scaling and the original wallpaper before reporting "display released".
- **Every task file has** a **"Done when"** checklist (measurable, including the Depth recipe for UI tasks) and a **time box**. At the time box, the worker stops and reports what it has.
- **Fresh sessions:** start a **new worker session for each phase** (T1, T2, …). Don't carry a session from one phase into the next. Context from earlier phases comes from `docs/run-log.md`, the reports in `docs/reports/`, the task file, and the `agent/integration` branch.

## Conflict prevention (added by Mohannad 2026-12-03 ~22:30; mandatory from the next session, and applied to new work now where possible)
1. **Phase 0, a single agent before any lanes start:** split `src/v08.py` and `src/config.py` into one module per surface (dock, island, widgets, search, settings launch, tray/recovery), plus a small app-startup module. Behaviour is unchanged and **all tests must still pass**. No lane starts until Phase 0 is merged.
2. **Ownership map:** `docs/ownership.md` maps each file to its owning lane per phase. The orchestrator updates it before every phase/batch. **Every task file lists its allowed files** ("Owns").
3. **Pre-merge scope check:** `tools/premerge_scope.py <branch> <task-file>` fails if the branch changed any file outside the task's allowed list (evidence under `docs/evidence/<task-id>/` is always allowed). The orchestrator runs it before every merge, and a failure blocks the merge.
4. **Contracts:** shared interfaces (tokens, settings schema, window messages, the runtime-status sidecar, cross-module APIs) live in `contracts/`. **Only the orchestrator edits `contracts/`.** Lanes file change requests (`ao report --needs-input`).
5. **No overlap:** every queued task lists the files it will touch. **Never run two tasks with overlapping files at the same time.** The orchestrator checks the running tasks' lists before spawning.
6. **Small tasks:** each task takes **1 hour or less**. Before reporting done, the worker **merges the latest `agent/integration` into its branch, resolves conflicts and reruns the full suite**.
7. **Merge discipline:** merge **one branch at a time** and run the **full suite after each merge**. A merge that breaks the suite is reverted and goes back to its author.
8. **Regression test per task:** each task adds at least one regression test for the behaviour it built.
9. **Log it:** every conflict, out-of-scope edit and regression goes in `docs/run-log.md` ("Conflicts & scope"), with the file and the lanes involved.

## Stop rule
See GOAL.md. Stop when all criteria pass, after 12 hours, or when 3 of the 4 Codex accounts hit their weekly limit (updated by Mohannad; see run-log D2). When an account hits its limit, switch accounts and continue from the agent branch. Don't restart work from scratch.
