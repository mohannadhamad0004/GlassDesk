# QA-F2b: Final re-run on the fixed head + docs/final/criteria.md (QA lane). C1 Search/C4/C3b are pre-checked by QA-F2a; re-run only if their files changed

**Time box:** 2h (includes the 30-min soak). **Branch:** `agent/v3-qa-final2`. **Start after:** LEAK-2, SRCH-2, W1c merged and QA-V2 done. Pin the head.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`

## Do (V9/V14; restore everything)
1. Re-run **C1** (at least the 16 Search cells plus a full-matrix spot check at 100% and app-2×, both modes/fixtures), **C4** (Match wallpaper on the light/dark fixtures), the **C11 30-min visible soak** + **v2 gate** (with QA-V2's corrected observers) + the full suite, and **C12** (idle CPU, RAM, warm hotkey median of 10).
2. Carry the passing evidence for C2, C3, C5–C10 from QA-F (`docs/final/v3-68ee7c8/`) unless the changed files touch them (LEAK-2 touches island/dock/levels: re-run C5/C6/C9/C10 quick probes).
3. Write the final `docs/final/criteria.md`: criteria 1–12, PASS/FAIL, the measured value, the evidence link and the **judgement calls** column (V10, V11, V13b, V16, D4, D20-like tolerances if any).

## Done when
- [ ] `docs/final/criteria.md` committed. The done report has the full table
- [ ] `tasks/v3/README.md` §6


## Added 23:10 (final head ff19808: LEAK-2 + DOCK-T + W1d merged)
- LEAK-2 changed every surface's upload path (reused staging/drawing surfaces, skipped identical frames), so re-run the **full C1 matrix** (all 12 surfaces × modes × fixtures × 4 scales), not just a spot check.
- **v2 C3 dock transmission** (V2-DOCK-GLASS): it must now be 7–80% (DOCK-T private: ~23%) at Windows 100% on both fixtures; also check a **vertical dock** and an **open stack fan**.
- **C4** with W1d: the light/dark fixtures, island clock ≥ 4.5:1 live, updates ≤ 2 s, the manual tint override isolated.
- **C11 soak gate** = QA's harness gate (rss slope ≤ 0.5 MiB/min, both halves) on the visible 30-min run; also report steady RSS vs the C12 limit 181 MiB.
- When everything is done and `docs/final/criteria.md` is committed: report done. **PKG-3** (v3.0 portable ZIP) runs after you, so leave the display restored.
