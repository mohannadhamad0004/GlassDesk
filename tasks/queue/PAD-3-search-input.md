# PAD-3: Search input outline 16 DIP (criterion 4)

**Model:** gpt-6.2-sol, Medium. **Time box:** 30m. **Branch:** `agent/pad-3`.

## Evidence
PAD-2 found that the search input field outline reaches **15 DIP** from the card edge at 1× (alpha ≥ 16/255).

## Owns
`src/v09_search.py` (input field outline/plate inset only), `tests/test_padding_gate.py`

## Do
Inset the input outline so its AA edge starts at ≥ 16 DIP at 1×/1.5×/2×, snapped to device pixels. Keep the native EDIT aligned inside it (it uses `content_origin`).

## Done when
- [ ] Add the search input case to `tests/test_padding_gate.py` (3 scales); it passes
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/pad-3 tasks/queue/PAD-3-search-input.md`
