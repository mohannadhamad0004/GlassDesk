# I4a: File shelf: drop in, store, tiles (B-Panels lane, criterion 8)

**Time box:** 1h. **Branch:** `agent/v3-i4a-shelf`. **Start after:** I3 merged.

## Owns
`src/shelf_store.py` (new), `src/island_panels/shelf.py` (new), `tests/test_shelf.py` (new)

## Do
`ShelfPanel` (`accepts_drop`): dropping files onto the island (the host forwards the OLE drop) adds **references** (paths, never copies) to `shelf_store` (a JSON list in the settings folder, written atomically, surviving restarts). Small glass tiles with a shell icon (`get_icon(path, px)`) and the file name (ellipsised). Missing files show dimmed. A clear action (button and context menu) empties the shelf.

## Done when
- [ ] Tests: drop adds paths (no copy, checked by inode/size), dedupe, persistence round-trip, clear, missing-file state
- [ ] Off-screen PNGs with 0/3/8 items light and dark at 1×/2× in `docs/evidence/I4a/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).
