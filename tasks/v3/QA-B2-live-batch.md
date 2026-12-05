# QA-B2: Live gate for I2, I3, I4a, D1 (QA lane, sole display owner)

**Time box:** 1h. **Branch:** `agent/v3-qa-b2`. Pin the current `agent/integration` head.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`

## Do (live, isolated QA instance/profile; never stop the user's PID 26964, V9)
1. **C6 (I2):** set `island_style` to notch then pill in the QA profile. The notch is flush with the work-area top, the bottom corners are AA at `radius.island` (400% crops at 100/150/175/app-2×), the switch is live.
2. **C7 (I3):** open the toggles panel. Each toggle shows the real state. Toggle Wi-Fi/Bluetooth/Dark mode **and restore immediately** (the user's state must end identical). DND/Night light open the labelled Settings pages. The volume/brightness sliders change the real levels (restore to 78% / 76%).
3. **C8 part (I4a):** drag 2 files from Explorer onto the island: the shelf shows tiles, no copies are made (path/inode), it survives an app restart, and clear works. (Drag-out is I4b, later.)
4. **C9 (D1):** create a stack by dropping a pin onto a pin, rename, reorder, delete. The fan-out opens/closes in 120–180 ms (capture the frames). Launch from a stack.
5. **V10/V11 harness update:** exclude full-colour app/file shell icons from the C1 contrast detector, and use 3:1 for chart lines. Unit tests.
6. Restore Windows 100%, Spotlight, volume, brightness and every toggle.

## Done when
- [ ] `docs/qa/v3-b2-<sha>/summary.md` with PASS/FAIL + numbers for C6, C7, C8(drop-in), C9, and the user's state restored (before/after values)
- [ ] `tasks/v3/README.md` §6 (scope check). Local commits only
