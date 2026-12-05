# SRCH-M: Search must not keep ~110 MiB or console processes after use

**Time box:** 1h. **Branch:** `agent/v3-srch-m`. Read `tasks/v3/README.md` first.

## Finding (QA-F2b soak, `docs/final/v3-865ce8e/soak/README.md`)
The GlassDesk process-tree working set rose from **158.8 to 266.3 MiB** in the first interaction interval, which opened Search, and stayed at a **276.7 MiB** median for the rest of the 30-min soak (no leak: second-half slope +0.039 MiB/min). The process tree contains the app's **PowerShell Search indexer and its console (conhost) processes**. Idle without Search = 151 MiB (C12 passes). The v3.0 portable build also must never show a console window (PKG-3).

## Owns
`src/v09_search_model.py`, `src/app_catalog.py` (only the indexer launch, if it lives there), `tests/test_search_memory.py` (new). Don't edit the dock, theme, settings or island files (other builders own them). Evidence: `docs/evidence/SRCH-M/**`.

## Do
1. Measure what holds the memory after Search opens and closes: the PowerShell child(ren) + conhost vs the Python process (icon caches, bitmaps, the index). Use a private-desktop run: start, open Search, type, close, wait 60 s, read the per-process working set.
2. Fix the main holder with the least code: e.g. the indexer child exits as soon as the index is returned (no long-lived PowerShell); launch it with `CREATE_NO_WINDOW` so **no conhost/console window** exists; drop or bound caches when Search closes. If PowerShell can be replaced by an already-used API (shell/WinRT) in a few lines, do that.
3. Target: the process-tree working set <= **181 MiB** (C12 reference) 60 s after Search closes, and no PowerShell/conhost process left in the tree. Search results and speed stay the same.

## Done when
- [ ] A before/after per-process working-set table in `docs/evidence/SRCH-M/`
- [ ] A regression test: the indexer child is short-lived and created with no console window
- [ ] Merge `agent/integration`, the full suite passes, the README §6 scope check. Local commits only
