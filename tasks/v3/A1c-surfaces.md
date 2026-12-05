# A1c: Island, dock, search and tray menu colours follow the colour mode (FIX-1)

**Time box:** 1h. **Branch:** `agent/v3-a1c-surfaces`. **Start after:** A1a merged. Runs in parallel with A1b (disjoint files).

## Owns
`src/v08_island.py`, `src/v08_dock.py`, `src/v09_search.py`, `src/desktop_tray.py`, `tests/test_theme_surfaces.py` (new), `tests/test_island.py`, `tests/test_search.py`, `tests/test_dock*.py` (**only** legacy colour/alpha-value assertions → assert the theme contract; added 13:33)

## Do
Every colour on the island (compact, expanded, media, status meters, notices), the dock (labels, glyphs, running dot, page/control glyphs, previews' text), search (field, prompt, results, selection plate, native EDIT colours) and the recovery/tray painted surfaces comes from `theme.color(...)`. Repaint on `theme.on_change`. The native EDIT gets its text and background colours per mode (`WM_CTLCOLOREDIT`).

## Done when
- [ ] Test: off-screen render of each surface in light and dark mode, contrast ≥ 4.5:1 for primary text and icons over white and black backdrops
- [ ] A grep shows no direct `TOKENS['color']` reads in the owned files
- [ ] Off-screen PNGs (island compact/expanded, dock, search) light and dark at 1×/1.5×/2× in `docs/evidence/A1c/`
- [ ] `tasks/v3/README.md` §6

