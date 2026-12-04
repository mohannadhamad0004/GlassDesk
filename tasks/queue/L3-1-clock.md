# L3-1: Clock widget content (lane L3, widgets)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l3-clock`.

## Goal
The clock widget's content matches the S1-A look and DESIGN.md, drawn from tokens. The glass, border, sheen, shadow and corners come from lane L1, so don't draw them.

## Owns
`src/v08_widgets.py` (the clock branch `Widgets.clock`, the shared widget heading/padding helpers, and the S1-A `GLASSDESK_SPIKE_CLOCK` hooks in this file), `tests/test_widget_clock.py` (new)

## Do
1. Load `contracts/tokens.json` once at module import. Clock digits are 40/300 with tabular numbers in `text_primary`. The caption is 11/500, UPPERCASE, `text_secondary`, with a Fluent calendar glyph. Padding is 16.
2. Analog face, compact/expanded modes, 12/24h, seconds and the date formats all keep working, and all of them use tokens.
3. Repaint once per second only when seconds are shown, otherwise once per minute.
4. Remove the S1 spike hooks from `v08_widgets.py`. L1-1 makes composition glass the default.
5. Add a shared `widget_header()` / padding helper used by the clock, so the next widget tasks (date, calendar, …) reuse it.

## Done when
- [ ] Off-screen PNGs of the clock (digital and analog, compact and expanded) at scale 1.0/1.5/2.0 in `docs/evidence/L3-1/`
- [ ] Unit tests: formats, repaint cadence, padding = 16 at every scale, tabular-digit width stability
- [ ] No hardcoded visual literals left in the clock code path
- [ ] `python -m unittest discover -s tests` passes
