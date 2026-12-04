# L4-3: Automate the "requires review" criteria (lane L4)

**Model:** gpt-6.2-sol, Medium. **Time box:** 2h30. **Branch:** `agent/l4-automate`. **Start after:** L4-2 merged.

## Goal
Baseline criteria 4, 5, 6, 7, 8 and 13 say "requires visual/manual review". Turn each one into a measured PASS/FAIL so the orchestrator reads numbers, not screenshots.

## Owns
`tools/qa/**`, `tests/test_qa_tools.py`, `docs/qa/**`

## Do
1. **C4 depth recipe:** on a flat mid-grey fixture, measure per surface: the border alpha at the top versus the bottom edge (0.18 → 0.04 ± 0.03), the sheen gradient in the top 40%, the shadow presence (contact within 2px plus ambient ≥ 24px falloff below the surface), and the padding (first ink ≥ 16 DIP from the content edge). Use the font-weight check from L3's tests for type contrast.
2. **C5 radii:** fit the corner arc and compare it with the tokens (dock 22, island 18, widgets 20, Settings controls 8) within ±1 DIP at 100% and 2×.
3. **C6 icons:** take the icon inventory from the UI's glyph/icon calls (a runtime hook or log) and fail any letter or Unicode stand-in. Reuse the L4-2 fringe/sharpness checks.
4. **C7 motion:** use high-rate frame capture (DXGI desktop duplication or DWM frame timing) while hovering, pressing, and opening/closing with the hotkey. Measure the durations (120–180ms) and dropped frames (stutter = any frame gap > 2× the refresh interval during an animation).
5. **C8 drag/resize:** drag and resize a widget with synthetic input and check every captured frame: the glass, shadow and content bounding boxes stay aligned within 1px.
6. **C13 recovery:** launch safe mode (`Start-GlassDesk-v11-Safe.cmd` equivalent), run the taskbar-restore shortcut, and trigger reset appearance through Settings. Check each outcome from the profile and window state.

## Done when
- [ ] Every one of C4–C8 and C13 has numeric PASS/FAIL rows in `summary.md`
- [ ] Detector unit tests with synthetic good/bad inputs
- [ ] A full run on the current `agent/integration` head is committed in `docs/qa/run-<short-sha>/`
- [ ] The display is restored (100% + the Spotlight wallpaper)
