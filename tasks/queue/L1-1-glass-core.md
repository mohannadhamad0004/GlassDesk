# L1-1: Glass core for every overlay surface (lane L1, rendering core)

**Model:** gpt-6.2-astra, High (lane L1 rule, D5). **Time box:** 2h30. **Branch:** `agent/l1-glass-core`.

## Goal
Make the S1-A composition host-backdrop glass the **default** for every native overlay surface (dock, island, each widget, search, recovery handle). The surfaces get exact token radii and the full depth recipe at the surface level, so the content lanes only draw content.

## Owns
`src/v08_native.py`, `src/v08.py`, `src/v08_settings.py`, `src/v09_settings.py`, `src/config.py`, `tests/test_glass_core.py` (new)

## Do
1. Promote the S1-A path from clock-only (`GLASSDESK_SPIKE_CLOCK`) to all `Surface`s. Each surface declares a role (`dock`, `island`, `widget`, `search`, `recovery`). Radius comes from `contracts/tokens.json`: dock 22, island 18, widget 20; search uses the widget radius.
2. Surface-level depth recipe from tokens: effective tint per role (dock/island 0.55, widget 0.62), 1px gradient border, top sheen, 2-layer shadow. Remove the S1 hardcoded token dict.
3. **Tint default fix:** effective tint = token value, with no `intensity × opacity / 170` transfer (`src/v08.py:217`) and no extra `dock_transparency` math. Settings `opacity` now means the effective tint %, clamped to 55–65 for new profiles. One-time migration: a profile still on the old defaults (opacity 100 and intensity 76) moves to the token defaults. Keep other explicit values.
4. **Fallbacks stay intact:** safe mode, high contrast, Windows transparency off, Solid material, and composition failure render a solid surface with AA corners (no 1-bit region stair-steps). Expose the active backend/fallback reason in the log.
5. `Desktop.background` (`src/v08.py`) stops painting rims and corners that the surface now owns. Content lanes paint only content.
6. Dragging and resizing a widget moves glass, shadow and content together in one commit per frame (no drift, no flicker).

## Done when
- [ ] Every overlay surface uses the composition glass path by default. The env var is removed.
- [ ] Off-screen PNGs at scale 1.0/1.5/2.0 of a dock-, island- and widget-role surface in `docs/evidence/L1-1/`
- [ ] Unit tests: radius per role, tint per role, the migration (old default → new, explicit value kept), fallback selection
- [ ] `python -m unittest discover -s tests` passes. The app starts with `src/v11.py` and shows all surfaces (run it briefly off the main display or minimised; take no screenshots)
- [ ] Idle CPU of the app at 100% stays under 1% (measure with your own process sampler, no display changes)
