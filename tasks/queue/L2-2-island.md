# L2-2: Island content (lane L2)

**Model:** gpt-6.2-sol, Medium. **Time box:** 2h. **Branch:** `agent/l2-island`. **Start after:** L2-1 done (same lane). Use `Canvas.icon` once L1-2 is merged. Until then, draw Fluent glyphs with the existing glyph text path.

## Goal
The island is a pill with album art, title and artist, and has real icons. It meets DESIGN.md. Glass and corners (radius 18) come from L1.

## Owns
`src/v08_island.py`, `tests/test_island.py` (new)

## Do
1. Load `contracts/tokens.json`. Replace every hardcoded visual value in `v08_island.py` (see the T0-B table).
2. Compact: a pill with album art (radius `control`) plus title (body 13/400, text_primary) and artist (label at 60%). Expanded: art, title, artist, the transport row, the progress bar, the status meters and notices. Padding 16.
3. Replace ⌃ ⌄ × and every letter glyph with Fluent icons at 16 DIP.
4. Hover lift and press scale on the controls (120ms, token easing, speed-scaled).
5. Artwork: request or scale to exact device pixels for 22/57 DIP at the current scale, and use the fallback glyph when no art is available.
6. Keep media controls, notices, the expand/collapse behaviour and the hotkeys working.

## Done when
- [ ] No hardcoded visual literals left in `v08_island.py`
- [ ] Off-screen PNGs of compact, expanded, playing/paused and no-media at scale 1.0/1.5/2.0 in `docs/evidence/L2-2/`
- [ ] Unit tests: layout at 3 scales, text truncation with an ellipsis, art sizing, icon map (no letters)
- [ ] `python -m unittest discover -s tests` passes
