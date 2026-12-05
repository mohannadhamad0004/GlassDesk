# QA-T: Restore the hidden Windows taskbar + rerun recovery (C13), PRIORITY (user's desktop)

**Time box:** 45m. **Branch:** `agent/v3-qa-t`.

## Evidence
QA-R (`docs/qa/v3-baseline-a2748dc/summary.md` C13): a **pre-existing GlassDesk recovery journal** was present and **Explorer reported the taskbar already hidden** on this machine. Mohannad's real desktop may currently have no visible taskbar.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. Check the current state: the taskbar's visibility/auto-hide (`SHAppBarMessage ABM_GETSTATE`, `Shell_TrayWnd` visible), and the journal file contents and path.
2. Restore it using **GlassDesk's own recovery path**, in order: the restore command/shortcut (`Restore-GlassDesk-Taskbar.cmd` / the v09 taskbar restore entry point), which replays the journal. Don't hand-edit the registry unless the recovery path fails. If you do, record the exact before/after values.
3. Verify the taskbar is visible and its original auto-hide state matches what the journal recorded. Remove the stale journal only through the recovery code path.
4. Find which run left the journal (timestamps vs the QA logs in `docs/qa/`) and why its cleanup didn't run (for example a crash or a killed harness). Report it.
5. Rerun v2 criterion C13 (safe mode, taskbar restore, reset appearance) on the current `agent/integration` head.
6. Restore 100% + the Spotlight wallpaper.

## Done when
- [ ] Taskbar visible (state values in the report) and the journal gone
- [ ] The root cause of the stale journal in the report. If it's a harness bug, fix the harness so it always restores (`finally`/atexit), with a test
- [ ] C13 result committed under `docs/qa/v3-c13-<sha>/`
- [ ] `tasks/v3/README.md` §6 (scope check)
