# L3-7: Network widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l3-network`. **Start after:** L3-6 merged.

## Owns
`src/v08_widgets.py` (network branch of `Widgets.system` and its status action only, plus the shared helpers), `tests/test_widget_network.py` (new)

## Do
Tokens only, padding 16. The connection name as the title, with a Fluent wifi/ethernet glyph that shows signal bars. Down/up throughput as tabular body text with Fluent arrow glyphs, the status as a caption, and the action ("Network settings") as a token-styled button with hover lift and press scale. A disconnected state with its own glyph. Repaint only on a value change.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (wifi strong, ethernet, disconnected, hover on the action) in `docs/evidence/L3-7/`
- [ ] Unit tests: glyph per state, throughput formatting, hit rect of the action, no letter glyphs
- [ ] `python -m unittest discover -s tests` passes

## Quality bar (Mohannad feedback, D16, PRIORITY)
Today this widget looks less glassy and pixelated than clock/date/calendar. Match them exactly: **no opaque fills** inside the widget (the wallpaper blur must show through everywhere except small controls); every shape (bars, tracks, sparklines, glyph backgrounds) drawn anti-aliased with GDI+ paths at device pixels; glyphs through the Fluent icon path; same header/padding helpers as the clock. Compare your 200% off-screen PNG side by side with `docs/evidence/L3-3/calendar-current-200.png` and include that comparison PNG in your evidence.

