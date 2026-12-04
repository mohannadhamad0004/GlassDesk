# ISL-1: Compact island padding and radius (criteria 4, 5)

**Model:** gpt-6.2-sol, Medium. **Time box:** 45m. **Branch:** `agent/island-padding`.

## Evidence (`docs/qa/triage-d51078f.md`)
The compact island's artist label reaches **4 DIP** from the card's bottom edge (needs ≥ 16). The compact island's fitted radius is 20.03/20.35 against the token 18 (the other overlays match).

## Owns
`src/v08_island.py`, `tests/test_island.py`, `tests/test_v08_runtime.py` (only `test_island_geometry_and_media_progress`'s compact-height expectation; added 09:50)

## Do
Lay out the compact pill so every foreground ink (art, title, artist, icons) is ≥ 16 DIP from the card edges at 1×/1.5×/2×. If the 40 DIP height can't hold title + artist with 16 DIP vertical padding, increase the compact height per the tokens (`space.widget_padding`) or move to one line (title · artist) and say which. Check that the compact role passes radius 18 (`radius.island`). If the surface sends a different radius, report it (the surface belongs to L1).

## Done when
- [ ] A test: the minimum distance from the foreground ink to the card edge ≥ 16 DIP at 3 scales (off-screen alpha ≥ 16/255)
- [ ] Off-screen PNGs in `docs/evidence/ISL-1/`
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/island-padding tasks/queue/ISL-1-island-padding.md`

