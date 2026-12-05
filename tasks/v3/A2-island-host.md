# A2: Island panel host (Phase A, serial)

**Time box:** 1h. **Branch:** `agent/v3-a2-island-host`. **Start after:** A1b and A1c merged.

## Contract
`contracts/island_panels.md`. Implement it exactly.

## Owns
`src/island_host.py` (new), `src/v08_island.py`, `src/desktop_island.py`, `src/v09_settings.py` (**only** add the keys `island_style` = "pill" and `dock_stacks` = [] with normalisation; A3 relies on `dock_stacks`), `src/island_panels/__init__.py` (new, empty package), `tests/test_island_host.py` (new)

## Do
Move today's compact/expanded island into a `MediaPanel` with **no visual change**. Implement `IslandHost` (register/show/hide/poke/current/set_style/style/request_redraw): the morph animation between panel sizes over `motion.open_close_ms` with the token easing (speed-scaled), the transient auto-hide timer, and the OLE drop target forwarding. Leave `set_style("notch")` storing the style and calling a `style_geometry` hook that I2 will implement. Default to the pill.

## Done when
- [ ] Tests: register/show/hide priority order, transient hide after 1.5 s and `poke` reset, morph duration endpoints, cross-thread `show` marshals to the UI queue, drop forwarding to a fake panel, settings keys normalised
- [ ] The existing island tests all pass unchanged (no visual change). An off-screen compare of the compact/expanded island before and after is pixel-identical or ≤ 1 px AA
- [ ] `tasks/v3/README.md` §6
