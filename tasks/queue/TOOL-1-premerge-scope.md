# TOOL-1: Pre-merge scope check

**Lane:** any free builder. **Model:** gpt-6.2-sol, Medium. **Time box:** 45m. **Branch:** `agent/tool-premerge`.

## Owns (the only files you may touch)
`tools/premerge_scope.py` (new), `tests/test_premerge_scope.py` (new)

## Do
`python tools/premerge_scope.py <branch> <task-file> [--base agent/integration]`:
1. Parse the task file's `## Owns` section: every backtick-quoted path or glob (`src/settings_qt/**`). Ignore the region notes in parentheses.
2. List the files changed on `<branch>` since its merge base with `--base` (`git diff --name-only base...branch`).
3. Always allow `docs/evidence/<task-id>/**` (the task id is the task file's name prefix, for example `L3-8`).
4. Print every out-of-scope file and exit 1, or print `scope OK (<n> files)` and exit 0.

Standard library only.

## Done when
- [ ] Tests with a temp git repo: an in-scope branch passes; an out-of-scope file fails and is listed; globs; the evidence allowance; the region note is ignored
- [ ] Before reporting done: merge the latest `agent/integration`, rerun the full suite and commit
