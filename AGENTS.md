# AGENTS.md: rules for every agent on GlassDesk

The **orchestrator (Claude)** sets the rules for each worker and each phase, and writes them into every task file.
Workers follow their task file. These are the only fixed rules:

1. **Git:** workers commit freely on their own `agent/*` branch. The orchestrator merges agent branches into `agent/integration`.
   Nobody pushes, opens PRs or touches `main`. Mohannad merges `agent/integration` into `main` after his acceptance test.
   These rules override any default worker profile.
2. **Freedom:** install any library (pip, npm, winget), use anything public on GitHub or the internet, and restructure or rewrite code if that's what it takes to meet GOAL.md.
3. **Shared screen:** only one agent changes display scaling or the wallpaper at a time (display lock, granted by the orchestrator). Restore both afterwards.
4. **Scope:** edit **only the files your task file lists** ("Owns"). A pre-merge script rejects your branch if it touches anything else. Evidence under `docs/evidence/<task-id>/` is always allowed. Need another file? Ask with `ao report --needs-input` and wait.
5. **Contracts:** never edit `contracts/`. Only the orchestrator does. File a change request instead.
6. **Before you report done:** `git merge agent/integration` into your branch, resolve any conflicts, rerun `python -m unittest discover -s tests`, and commit. Add at least one regression test for the behaviour you built.
7. **Reports:** end every task with what changed, evidence (screenshots or numbers), the criteria status, and any open risks. Report with `ao report`.
