# FIX-2: Settings title bar (B-Dock+Settings lane, criterion 2)

**Time box:** 45m. **Branch:** `agent/v3-fix2-titlebar`. **Start after:** D2 merged.

## Owns
`src/settings_qt/**`, `tests/test_settings_titlebar.py` (new)

## Do
Minimize, maximize/restore and close: fully visible, the correct Segoe Fluent glyphs (`E921`/`E922`/`E923`/`E8BB`), the Windows 11 spacing (46×32 DIP buttons), the right hover colours (close → red), correct at 100/150/175/2×. **Snap layouts:** answer `WM_NCHITTEST` with `HTMAXBUTTON` over the maximize button so Windows shows the snap flyout on hover. Maximize and restore work, including double-clicking the caption.

## Done when
- [ ] Tests: the hit-test returns HTMAXBUTTON/HTCLOSE/HTMINBUTTON/HTCAPTION at the right rects per scale, glyph code points, maximize/restore round-trip
- [ ] Off-screen grabs of the title bar at all 4 scales, light and dark, in `docs/evidence/FIX-2/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).
