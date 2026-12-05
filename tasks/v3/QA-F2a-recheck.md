# QA-F2a: Re-check C1 Search, C4 and v2 C3b Mica on the current head (QA lane)

**Time box:** 1h. **Branch:** `agent/v3-qa-f2a`. Pin the current `agent/integration` head (it includes SRCH-2, W1c, SET-C2).

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`

## Do (V9/V14; restore everything)
1. **C1:** the 16 Search cells (Light/Dark mode × light/dark fixture × 100/150/175/app-2×), using the uninstrumented v11 launcher for one cell as well, plus a spot check of Settings and one widget per scale.
2. **C4:** Match wallpaper on the light and dark fixtures: the island clock and every text role ≥ 4.5:1 (V16), palette updates ≤ 2 s, the manual override disables only that setting.
3. **v2 C3b:** Settings Mica active with ≥ 2 RGB shift between real wallpaper changes, with the window foreground, in both modes and at every scale.
4. Commit `docs/final/v3-<sha>/f2a/summary.md`.

## Done when
- [ ] PASS/FAIL + numbers for C1 (192 cells or the Search 16 + spot checks), C4 and v2 C3b
- [ ] `tasks/v3/README.md` §6
