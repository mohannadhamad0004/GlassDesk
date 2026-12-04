# L3-6: Performance widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l3-performance`. **Start after:** L3-5 merged.

## Owns
`src/v08_widgets.py` (performance branch of `Widgets.system` and its history strokes only, plus the shared helpers), `tests/test_widget_performance.py` (new)

## Do
Tokens only, padding 16. Three rows (CPU, GPU, RAM), each with a Fluent glyph, a label at 60%, a tabular value, and an AA sparkline in `chart.cpu/gpu/ram` with a soft gradient fill under the line. Sparklines are drawn as GDI+ paths with round joins, never as pixel stair-steps. Repaint only on a new sample (the existing 1.1s cadence while visible), with no repaint while hidden.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (calm and spiky history) in `docs/evidence/L3-6/`
- [ ] Unit tests: sparkline path scaling, value formatting, chart colours from tokens, no repaint when hidden
- [ ] `python -m unittest discover -s tests` passes

## Quality bar (Mohannad feedback, D16, PRIORITY)
Today this widget looks less glassy and pixelated than clock/date/calendar. Match them exactly: **no opaque fills** inside the widget (the wallpaper blur must show through everywhere except small controls); every shape (bars, tracks, sparklines, glyph backgrounds) drawn anti-aliased with GDI+ paths at device pixels; glyphs through the Fluent icon path; same header/padding helpers as the clock. Compare your 200% off-screen PNG side by side with `docs/evidence/L3-3/calendar-current-200.png` and include that comparison PNG in your evidence.

