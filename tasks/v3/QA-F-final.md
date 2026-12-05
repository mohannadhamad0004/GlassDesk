# QA-F: FINAL acceptance (Phase C): v3 matrix + v2 regression + 30-min soak + docs/final

**Time box:** 2h (it includes the 30-min soak; split the commits). **Branch:** `agent/v3-qa-final`. Pin the `agent/integration` head at start and record it.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`

## Do (V9: never stop the user's PID 26964; V14: never ask Mohannad; restore every state)
1. **The v3 criteria 1–12** with the current harness and decisions: V16 contrast metric (ink-peak secondary + native reference), V10/V11, the D4 scales (100/150/175 + app-2×), light/dark mode × light/dark fixture.
   - C1 contrast · C2 caption/Snap (incl. the app-2× flyout) · C3 Quick setup ≤ 300 ms per card, the live sliders incl. Roundness on the stationary dock, Advanced, descriptions · C4 Match wallpaper: a fixture wallpaper change → tint/accent/mode updated ≤ 2 s, contrast holds, a manual change disables that setting only · C5 volume/brightness popup ≤ 150 ms, bar, 1.5 s hide, flyout documented · C6 pill↔notch · C7 toggles real/labelled, sliders real · C8 shelf drag in/out (Explorer, Chromium, Word), references, restart, clear · C9 stacks create/rename/reorder/delete, fan 120–180 ms, launch · C10 badges real counts + running dot incl. Chrome Start pin · C11 the v2 regression gate (every criterion that passed in v2) · C12 perf: idle CPU < 1%, RAM within +30 MiB of 151 MiB (per-process breakdown), warm hotkey open < 300 ms (median of 10).
2. **The 30-minute visible soak** on the pinned head (no crash, no leak trend, no orphans), exercising the island panels, the shelf, stacks, badges and Settings.
3. `docs/final/criteria.md`: criteria 1–12, PASS/FAIL, the measured value, an evidence link, **and a "judgement calls" column** citing the decisions that affect the verdict (V10, V11, V16, D4, V13b). Also `docs/final/README.md` with screenshots of every surface (light/dark mode × light/dark wallpaper × scales) and the 400% crops.
4. Restore everything and verify (Windows 100%, Spotlight, volume 78%, brightness 76%, toggles, closed windows).

## Done when
- [ ] `docs/final/criteria.md` + evidence are committed. The done report includes the criteria table
- [ ] `tasks/v3/README.md` §6 (scope check). Local commits only
