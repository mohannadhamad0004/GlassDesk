# PKG-2: Rebuild the portable ZIP on the current head and smoke-test it

**Model:** gpt-6.2-sol, Medium. **Time box:** 30m. **Branch:** `agent/pkg-2`.

## Owns
`tools/build_portable.py` (fixes only if the build breaks), `tests/test_portable_build.py`, `docs/evidence/PKG-2/**`

## Do
Run `python tools/build_portable.py` on the current `agent/integration`. Extract the ZIP into a clean temp folder and confirm it contains every Phase-0 module (`app_startup`, `desktop_*`, `config_*`), `settings_qt`, `contracts/tokens.json` and the WinRT media projection, and **not** `v08_media.ps1`. Run `GlassDesk.exe --help` and a headless import of `v11`. If anything is missing, fix the builder and add a test assertion for it.

## Done when
- [ ] `docs/evidence/PKG-2/verification.md`: the ZIP path, its size, the file checklist, and the smoke results
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/pkg-2 tasks/queue/PKG-2-rebuild.md`
