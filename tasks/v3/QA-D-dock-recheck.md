# QA-D: dock acceptance re-check after DOCK-V1 + DOCK-V2

**Time box:** 3h (extended V20, collateral re-checks added). Head to test: `09e4bf4` or later. **Branch:** `agent/v3-qa-d`. **Start after:** DOCK-V1, DOCK-V2, Q1-P, I1-P, MOT-1 and SRCH-M are merged. QA lane: the only process using the display (V9 never stop the user's GlassDesk; V14 never ask Mohannad, synthetic SendInput; restore the desktop afterwards).
There are no mockup files or videos (**don't search for them**). Judge against Mohannad's notes below and the **Depth recipe** + **Pixel gate** in `DESIGN.md`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`, `docs/evidence/QA-D/**`

## Check on the current `agent/integration` head (record the SHA)
1. **Mohannad's notes 1-4**, with screenshots at 100/150/200%, light + dark wallpaper, horizontal + vertical dock. PASS each: (1) no per-item boxes behind search/clock/glyphs, even spacing; (2) the stack is a crisp 2x2 grid of app icons at full icon size, no grey tile; (3) the clock is plain text, weight 300 time + an UPPERCASE 11 px date caption, no solid background; (4) one visible divider between apps and system items.
2. **Contrast (V19 order):** V16 contrast >= 4.5:1 for the time, the date and the search glyph on the QA wallpapers (bright, dark, busy) and with Match wallpaper on. Record which steps DOCK-V1 used (adaptive ink / soft shadow / uniform tint) and confirm any tint is uniform across the dock. Stack icons are full-colour app icons (V10: excluded from C1).
3. **Pixel gate:** 400% crops of the clock text, a glyph edge and the stack icon at 100% and 200%: no stair-stepping, fringing, bright halo or blurry upscaled icon.
4. **v2 gate rows touched by the dock:** dock transmission >= 10% (v2: 7-80%) horizontal + vertical; effective tint vs the 55-65% recipe; drag reorder; autohide; previews.
5. **C9 / C10 sanity:** the stack fan opens in 150 ms; a badge still shows on a pinned app.
6. **C12 performance:** the full C12 benchmark as in QA-F2b (idle CPU, idle process-tree RSS, 10 warm hotkey opens).
7. **Re-checks of the QA-F2b failures (added V20, after Q1-P, I1-P, MOT-1, SRCH-M merge), with the same probes and bounds as QA-F2b, no tolerance changes:**
   - **C3:** 5 cards x 5 trials, every trial <= 300 ms to all 11 windows; the sliders and Advanced pages still work.
   - **C5:** 30 volume-key presses including first-after-start, after-hide and mid-morph: every onset <= 150 ms; bar tracking and the 1.5 s hide unchanged.
   - **C11 v2 gate:** the full v2 gate again, with Clock open <= 196.7 ms estimated full duration, and the default-profile dock stripe sampled on **both** fixtures (fix the fixture placement in the QA harness if the light stripe tile is ineligible; that's a harness change, not a tolerance change).
   - **Search memory:** the process-tree working set 60 s after closing Search <= 181 MiB, and no PowerShell/conhost process remains.
   - **C11 soak:** rerun the 30-minute visible soak on this head (the product changed since QA-F2b).
   - **Collateral re-checks (files changed since QA-F2b):** Q1-P changed `settings_qt/__main__.py`/`windows.py` (Mica rebuilt in place) -> re-run **C2** (FIX-2 caption glyphs + Snap Layouts at 100/150/175% and app 2x) and the **C1 Settings cells**; I1-P changed `v08_native.invalidate_wallpaper` -> re-run **C4** Match wallpaper (light/dark fixtures + the manual override); MOT-1 changed `v08_native` fade timing for Clock open only -> confirm the island morph, the fan and hover/press timings in the v2 motion row.
8. Update `docs/final/criteria.md`: every row touched above, a new row "Mohannad dock notes 1-4", and the header pin/SHA. Evidence in `docs/evidence/QA-D/` and `docs/final/v3-<sha>/`.

## Done when
- [ ] Every item above has PASS/FAIL with evidence; any FAIL names the file and the measured value
- [ ] The desktop is restored (scaling, wallpaper, taskbar, theme). Local commits only
