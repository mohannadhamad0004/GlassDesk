# I1b: Volume and brightness popups (panel; system_levels.py comes from I1a) (B-Island lane, GOAL I1, criterion 5)

**Time box:** 1h. **Branch:** `agent/v3-i1-levels`. **Start after:** A2 and I1a merged.

## Contracts
`contracts/island_panels.md` (`Panel`, `host.show/poke`), `contracts/system_levels.md` (**import only**: I1a implements it).

## Owns
`src/island_panels/levels.py` (new, exposes `create(host)`), `src/island_host.py` and `src/v08_island.py` (**only** the panel auto-discovery + close() hook from `contracts/island_panels.md` 'Panel discovery'; added 14:12), `tests/test_levels.py` (new)

## Do
A `LevelsPanel` (transient, `hide_after_ms` 1500): a wide pill with a Fluent speaker glyph (mute/low/high variants) or sun glyph, plus a smooth AA level bar (accent fill, eased 120 ms). Register it with the host. Subscribe to `system_levels`: any volume or brightness change shows or pokes the panel. Measure and document how the **Windows volume flyout** behaves (it still appears; GOAL only requires documenting it) in `docs/evidence/I1b/flyout.md`.

## Done when
- [ ] Tests: a fake endpoint callback, then the panel shows within 150 ms (simulated clock), the bar equals the level, it hides after 1.5 s of inactivity, poke resets the timer, brightness None means no brightness popup
- [ ] Off-screen PNGs (volume 0/45/100/muted, brightness 60) light and dark at 1×/2× in `docs/evidence/I1b/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).


