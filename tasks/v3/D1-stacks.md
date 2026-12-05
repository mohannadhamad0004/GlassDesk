# D1: Dock stacks (B-Dock+Settings lane, criterion 9)

**Time box:** 1h. **Branch:** `agent/v3-d1-stacks`. **Start after:** Phase A merged.

## Contract
`contracts/dock_items.md` (`register_kind("stack")`, `register_drop_hook`, the `dock_stacks` setting).

## Owns
`src/dock_stacks.py` (new), `src/settings_qt/**` (pin manager: create/rename/delete stacks, add/remove members), `tests/test_dock_stacks.py` (new), `tools/build_portable.py` (**only** the source allowlist: add `src/dock_stacks.py` and the other planned v3 modules `src/island_style.py`, `src/shelf_store.py`, `src/shelf_drag.py`, `src/dock_badges.py`, `src/wallpaper_theme.py`, so no later task edits the builder; added 14:43), `tests/test_portable_build.py` (only if it asserts the allowlist)

## Do
Create: release a pin onto another pin (`zone='onto'`) to make a stack, or use the pin manager. Rename, reorder (members and the stack's dock position) and delete. A click opens a **fan-out arc** above the dock: members on a quarter-arc, glass tiles with icons and labels, opening and closing in 120–180 ms with the token easing (speed-scaled). Launch from a member. Esc or an outside click closes it. The stack icon is a 2×2 mini-grid of the member icons.

## Done when
- [ ] Tests: create from drop/manager, rename, reorder, delete, persistence, fan-out open/close duration endpoints, launch calls activate, outside click closes
- [ ] Off-screen PNGs of the stack icon and an open fan (3 and 7 members) light and dark at 1×/2× in `docs/evidence/D1/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).

