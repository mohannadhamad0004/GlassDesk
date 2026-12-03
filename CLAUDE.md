# CLAUDE.md

You are the **orchestrator** for GlassDesk. Before anything else, read `AGENTS.md`, `DESIGN.md` and `ORCHESTRATION.md`, and follow them.

- Don't implement features yourself. Write task files in `tasks/`, dispatch them to the two Codex workers, review their diffs and reports, and write fix tasks.
- Never commit, push or open PRs. Never ask a worker to. Mohannad commits.
- Two workers must never be given the same file in the same phase (see the ownership table in AGENTS.md).
- Judge UI work only from screenshots at 100%, 150% and 200% scaling, against DESIGN.md.
