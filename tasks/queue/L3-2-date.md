# L3-2: Date widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l3-date`. **Start after:** L3-1 merged (reuse its `widget_header()` / padding helper).

## Owns
`src/v08_widgets.py` (the date branch of `Widgets.paint` only, plus the shared helpers), `tests/test_widget_date.py` (new)

## Do
Tokens only, padding 16. Weekday as a caption (11/500 UPPERCASE, secondary), the day number large (clock style 40/300), month/year as body. Every date format (full/short/iso) and the week-start setting work. Repaint on the minute change only. A Fluent calendar glyph through `Canvas.icon` if L1-2 has merged, otherwise the glyph text path.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 for all 3 formats in `docs/evidence/L3-2/`
- [ ] Unit tests: formats, padding 16, repaint cadence. No hardcoded visual literals in the date path.
- [ ] `python -m unittest discover -s tests` passes
