# L3-3: Calendar widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l3-calendar`. **Start after:** L3-2 merged.

## Owns
`src/v08_widgets.py` (`Widgets.calendar` and month navigation/animation only, plus the shared helpers), `tests/test_widget_calendar.py` (new)

## Do
Tokens only, padding 16. The month title as a widget title (15/600), weekday initials as captions, days as body with tabular numbers, today as an accent-filled circle (AA) and other-month days in the label colour. Replace the text arrows with Fluent chevron icons, add hover lift and press scale on them, and slide the month change over 180ms with the token easing (speed-scaled). The week-start setting works.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (current month, hover on a chevron, mid-transition frame) in `docs/evidence/L3-3/`
- [ ] Unit tests: grid math for week start Sunday/Monday, the today highlight, transition easing endpoints, and no letter glyphs
- [ ] `python -m unittest discover -s tests` passes
