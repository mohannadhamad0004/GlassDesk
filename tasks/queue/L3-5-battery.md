# L3-5: Battery widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l3-battery`. **Start after:** L3-4 merged.

## Owns
`src/v08_widgets.py` (battery body of `Widgets.system` only, plus the shared helpers), `tests/test_widget_battery.py` (new)

## Do
Tokens only, padding 16. The title through the shared header with a Fluent battery glyph that reflects the level and charging state. The percentage large (40/300 tabular), the status and time remaining as a caption (UPPERCASE 11/500 secondary). A level bar with an AA rounded track, accent fill, and a warning colour at ≤ 15%. Handle desktops without a battery: hide the widget or show "No battery", and say which. Repaint only when the value changes.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (charging 80%, discharging 12%, no battery) in `docs/evidence/L3-5/`
- [ ] Unit tests: glyph per level and state, the low threshold, no-battery path, padding 16, no letter glyphs
- [ ] `python -m unittest discover -s tests` passes

## Quality bar (Mohannad feedback, D16, PRIORITY)
Today this widget looks less glassy and pixelated than clock/date/calendar. Match them exactly: **no opaque fills** inside the widget (the wallpaper blur must show through everywhere except small controls); every shape (bars, tracks, sparklines, glyph backgrounds) drawn anti-aliased with GDI+ paths at device pixels; glyphs through the Fluent icon path; same header/padding helpers as the clock. Compare your 200% off-screen PNG side by side with `docs/evidence/L3-3/calendar-current-200.png` and include that comparison PNG in your evidence.

