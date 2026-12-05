# QA-B3: Live gate for C7 pages, C8 drag in/out, C10 badges (QA lane, sole display owner)

**Time box:** 1h. **Branch:** `agent/v3-qa-b3`. Pin the current `agent/integration` head (merge D2 too if it has landed; otherwise run C10 last on the newer head).

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do (isolated QA instance; never stop the user's PID 26964, V9; **never ask Mohannad anything**, V14)
1. **C7:** the DND / Night light toggles open their Windows Settings pages. Bring Settings to the foreground yourself (`AllowSetForegroundWindow`/`SetForegroundWindow`/the Alt trick) and capture the landing page. Restore Windows Settings closed.
2. **C8 drag-in:** a real Explorer → island drag of 2 files using **synthetic `SendInput`** mouse down/move/up, which counts as real (V14). The tiles appear and no copies are made.
3. **C8 drag-out (I4b):** drag a shelf tile with `SendInput` to (a) an Explorer folder window (the file is a reference/link or the target's own copy semantics; record it), (b) a Chromium `<input type=file>` page (a local HTML fixture; the upload field shows the file name), (c) Word or WordPad/an Office app if installed (the file opens or inserts). Then clear the shelf.
4. **C10 (D2) if merged:** dock badges show real counts for apps with notifications (record which). The running dot is correct for running pinned apps.
5. Restore everything (Windows 100%, Spotlight, levels, toggles, closed windows), and verify.

## Done when
- [ ] `docs/qa/v3-b3-<sha>/summary.md` with PASS/FAIL + evidence for C7 pages, C8 in/out (per target app), C10
- [ ] `tasks/v3/README.md` §6 (scope check). Local commits only
