# A3: Dock item model (Phase A, serial)

**Time box:** 1h. **Branch:** `agent/v3-a3-dock-items`. **Start after:** A2 merged (A2 adds the `dock_stacks` settings key).

## Contract
`contracts/dock_items.md`. Implement it exactly.

## Owns
`src/dock_items.py` (new), `src/desktop_dock.py`, `src/v08_dock.py`, `tests/test_dock_items.py` (new)

## Do
Replace the tuples with `DockItem` (`build_items` keeps today's order, paging and controls). The painter draws `item.running` (the accent dot) and `item.badge` (a red badge: a token-sized AA circle with a tabular count, "99+" cap) and delegates registered kinds. Provide `register_decorator`, `register_kind` and `items_changed`. **No visual change** for existing items.

## Done when
- [ ] Tests: `build_items` equals today's order/paging for builtins/pins/controls; a decorator sets the badge/running and they get painted (off-screen pixel check); a registered fake kind's paint/activate/context are called; `items_changed` from a worker thread marshals to the UI queue
- [ ] The existing dock tests pass unchanged. An off-screen dock compare before and after is identical or ≤ 1 px AA
- [ ] An off-screen PNG of the dock with a badge "3" and "99+" in light and dark at 1×/2× in `docs/evidence/A3/`
- [ ] `tasks/v3/README.md` §6
