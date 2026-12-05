# I4b: File shelf: drag out to any app (B-Panels lane, criterion 8)

**Time box:** 1h. **Branch:** `agent/v3-i4b-dragout`. **Start after:** I4a merged.

## Owns
`src/island_panels/shelf.py`, `src/shelf_drag.py` (new: OLE `DoDragDrop` with `CF_HDROP` + `IDataObject`/`IDropSource`), `tests/test_shelf_drag.py` (new)

## Do
Dragging a tile starts a real OLE drag carrying `CF_HDROP` (+ `Shell IDList Array`), so Explorer, browser upload fields and Office accept the drop as the original files (a reference, not a copy, unless the target copies). Multi-select is optional. The drag is cancelled cleanly on Esc. No Tk calls inside OLE callbacks.

## Done when
- [ ] Tests: the `IDataObject` exposes `CF_HDROP` with the exact paths; DoDragDrop is invoked with the tile's paths (mocked); cancel works
- [ ] A manual-check list for QA (Explorer, a Chromium upload `<input type=file>` page, Word) in `docs/evidence/I4b/qa.md`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).
