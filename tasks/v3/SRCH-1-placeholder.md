# SRCH-1: Search placeholder always drawn (criterion 1)

**Time box:** 30m. **Branch:** `agent/v3-srch1-placeholder`.

## Evidence (`docs/qa/v3-c1-b50a105/summary.md`)
The search placeholder was **absent in 16 captures** (all modes/fixtures/scales), so the cells were unmeasured and failed C1. Likely the native EDIT cue banner hides while the field has focus (`EM_SETCUEBANNER` with `fDrawFocused=FALSE`), or the painted prompt is skipped when the EDIT has focus/empty text.

## Owns
`src/v09_search.py` (placeholder/prompt only), `tests/test_search.py`

## Do
Make the placeholder visible whenever the field is empty, focused or not: `EM_SETCUEBANNER` with `wParam=TRUE`, or a painted prompt in `theme.color('label')` aligned to the EDIT text. It must meet 4.5:1 under V16 in both modes.

## Done when
- [ ] A test: empty + focused → the placeholder is drawn (off-screen/native readback), in the theme label colour; it hides on typing
- [ ] `tasks/v3/README.md` §6
