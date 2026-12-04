# L3-4: Music widget content (lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l3-music`. **Start after:** L3-3 merged. Reuse the island's art/transport/progress layout if L2-2 has merged (T0-B component proposal 2). Otherwise build it here and note it for later dedup.

## Owns
`src/v08_widgets.py` (`Widgets.music` and track hit handling only, plus the shared helpers), `tests/test_widget_music.py` (new)

## Do
Tokens only, padding 16. Album art (radius `control`, exact device pixels, fallback glyph), title (body, primary), artist (label at 60%), and Fluent transport icons (previous / play-pause / next) with hover lift and press scale. A thin progress track in accent. Keep the media session behaviour and hit testing.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (playing, paused, no media, long-title truncation) in `docs/evidence/L3-4/`
- [ ] Unit tests: layout at 3 scales, truncation, icon map (no letters), hit rects
- [ ] `python -m unittest discover -s tests` passes
