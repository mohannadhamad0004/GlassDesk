# L4-5: 30-minute acceptance soak + full matrix (QA, display owner)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l4-soak`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. **Criterion 12:** a 30-minute visible soak on the current `agent/integration` head (it includes BUG-1 and BUG-6). Exercise: dock hover, calendar/music hover and seek, search `Ctrl+Alt+F` → typing → row hover → context menu open/dismiss, overlay hotkey toggles, and widget drag. Report crash yes/no, the slopes (RSS/GDI/USER/threads/windows) and orphan windows.
2. Then a full matrix (rows 1–15) on the same head with the L4-4 corrected harness. Commit it under `docs/qa/run-<sha>/`.
3. Restore 100% + the original Spotlight wallpaper.

## Done when
- [ ] The soak verdict and the matrix summary are in the done report
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/l4-soak tasks/queue/L4-5-soak.md`
