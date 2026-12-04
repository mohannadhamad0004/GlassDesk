# PAD-2: 16 DIP first-ink on expanded island, search, battery, network (criterion 4)

**Model:** gpt-6.2-sol, Medium. **Time box:** 45m. **Branch:** `agent/pad-2`.

## Evidence (`docs/qa/triage-d51078f.md` C4)
The expanded island seek track, the search selected-result plate, the battery gauge and the network pill reach **15 DIP** (needs ≥ 16) under the first-ink metric (foreground alpha ≥ 16/255) at 1×.

## Owns
`src/v08_island.py` (expanded layout only), `src/v09_search.py` (selected-row plate inset only), `src/v08_widgets.py` (battery gauge and network pill insets only), `tests/test_padding_gate.py` (new)

## Do
Inset those four elements so that their anti-aliased edge (alpha ≥ 16/255) starts at ≥ 16 DIP from the card edge at 1×, 1.5× and 2×. Snap the geometry to whole device pixels so AA doesn't bleed into the 15th DIP. Don't change any other layout.

## Done when
- [ ] `tests/test_padding_gate.py` renders each surface off-screen at 3 scales and asserts the minimum foreground inset ≥ 16 DIP
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/pad-2 tasks/queue/PAD-2-padding.md`
