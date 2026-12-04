# L2-3: Universal search panel content (lane L2)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/l2-search`. **Start after:** L1-2 merged (needs `get_icon(path, px)` and `Canvas.icon`).

## Owns
`src/v09_search.py` (paint, layout and results only; L1 already set the EDIT placement through `content_origin`, so don't change it), `tests/test_search.py` (new)

## Do
Tokens only, padding 16, glass from L1 (widget radius). A Fluent search glyph in the field, and the native EDIT styled to match: body font, `text_primary`, and a placeholder in the label colour. Result rows: an icon at the exact device px via `get_icon(path, px)`, the title as body, the path or kind as a caption, a selected row with an AA `control`-radius accent tint, and a hover lift. Keyboard navigation, the context menu, web search and recent items all keep working.

## Done when
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 (empty, typing with results, a selected row) in `docs/evidence/L2-3/`
- [ ] Unit tests: row layout at 3 scales, icon px requests, selection/keyboard nav, no letter glyphs
- [ ] `python -m unittest discover -s tests` passes
