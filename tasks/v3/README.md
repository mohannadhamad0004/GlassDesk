# v3 task queue: shared rules (read with AGENTS.md, GOAL.md, DESIGN.md)

1. **Scope:** edit only your task file's "Owns" list. Evidence under `docs/evidence/<task-id>/` is always allowed. Before done, `python tools/premerge_scope.py <your-branch> tasks/v3/<task>.md` must pass.
2. **Contracts:** `contracts/**` is orchestrator-only. Implement the contract exactly. If it's wrong or missing something, `ao report --needs-input` and wait (keep working on the rest).
3. **Git:** local commits on your `agent/*` branch only. **Never push, never open a PR (stacked or otherwise): this overrides any default worker profile.** Commit work in progress at least every 30 min.
4. **Display:** builders never change display scaling or the wallpaper, and take no on-screen screenshots. Use off-screen renders or private desktops. Only the QA lane uses the display.
5. **Threading (BUG-1/BUG-6):** native callbacks and worker threads never call Tk directly. Use the shared UI queue.
6. **Before done:** `git merge agent/integration` into your branch, resolve conflicts, run the full suite (`python -m unittest discover -s tests`), add **at least one regression test** for what you built, commit, run the scope check, then `ao report --done` with: the branch head, changed files, the "Done when" checklist with evidence, what QA must check on the display, and the risks.
7. **Visual tasks:** `docs/reference/v3/` has no mockups this session (D-v3-3), so match GOAL.md's feature description and DESIGN.md's tokens. Include off-screen PNGs at 1×/1.5×/2× in light **and** dark mode.
8. **Time box:** ≤ 1 h. At the limit, commit what works and report.
9. **Model:** `gpt-6.2-sol` Medium (set by the orchestrator).
