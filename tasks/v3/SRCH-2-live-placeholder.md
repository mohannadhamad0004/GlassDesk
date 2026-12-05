# SRCH-2: Search placeholder visible LIVE (criterion 1)

**Time box:** 45m. **Branch:** `agent/v3-srch2-live`.

## Evidence
QA-F: the placeholder is **not drawn on the live display**, including in the uninstrumented v11 launcher (`docs/final/v3-68ee7c8/search-retest/empty-search.png`). Typing a space and clearing changes fewer than three pixels. SRCH-1 only proved it off-screen. Likely cause: the native EDIT child HWND paints over SRCH-1's parent-painted prompt in the composition/DWM path.

## Owns
`src/v09_search.py`, `tests/test_search.py`

## Do
Make the cue visible **in the EDIT itself**: `EM_SETCUEBANNER` with `wParam=TRUE` (show while focused) plus the EDIT text colour/background per theme (`WM_CTLCOLOREDIT`), or subclass the EDIT `WM_PAINT` to draw the cue in `theme.color('label')` when the text is empty. Verify on a **private desktop with a real composited readback** (`PrintWindow(PW_RENDERFULLCONTENT)` of the search surface), not an off-screen canvas.

## Done when
- [ ] A private composited readback: placeholder pixels present when empty (focused and unfocused), gone after typing, back after clearing; V16 ≥ 4.5:1 in both modes
- [ ] `tasks/v3/README.md` §6
