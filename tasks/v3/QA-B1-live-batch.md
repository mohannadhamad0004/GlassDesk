# QA-B1: Live gate for the merged batch (QA lane, sole display owner)

**Time box:** 1h. **Branch:** `agent/v3-qa-b1`. Pin the `agent/integration` head at start (30d45dd or newer).

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do (live, on the real display)
1. **Criterion 1 (FIX-1):** the full contrast matrix with the QA-R harness: every surface × Light/Dark mode × light/dark wallpaper fixture × 100/150/175/app-2×. Report pass counts versus the baseline (65/96 failing in each mode).
2. **Criterion 2 (FIX-2):** caption buttons visible with the correct glyphs at every scale. Maximize/restore/close work. **The Snap Layouts flyout appears on maximize hover** (capture it).
3. **Criterion 5 (I1):** a volume key (`keybd_event VK_VOLUME_UP/DOWN`) → the first visible popup frame ≤ 150 ms (median of 10), the bar tracks the real level, it hides after 1.5 s idle. Document the Windows volume flyout (visible? overlap? duration). Brightness keys only if the hardware has them (this laptop reported internal brightness 76%: try `WmiSetBrightness` ±1 step and restore).
4. **Criterion 3 (Q1):** clicking each Quick-setup card → every surface restyled ≤ 300 ms (median of 5 per card). The 3 sliders change live. "Advanced settings" reaches all pages.
5. Restore Windows 100%, the Spotlight wallpaper and the original volume/brightness. Never stop the user's own GlassDesk (PID 26964; V9). Use an isolated instance/profile.

## Done when
- [ ] `docs/qa/v3-b1-<sha>/summary.md` with PASS/FAIL + numbers for criteria 1, 2, 3, 5 and per-surface contrast failures (if any) with crops
- [ ] `tasks/v3/README.md` §6 (scope check). Local commits only
