# DRIFT-1: 2 px card outline drift during widget resize (criterion 8)

**Model:** gpt-6.2-astra, High. **Time box:** 45m. **Branch:** `agent/resize-drift`. **Start after:** OPEN-1 merged (shares `v08_native.py`).

## Evidence (`docs/qa/triage-d51078f.md` C7/C8)
Drag passes (1 px raster). Resize peaks at **2 px** late in the gesture at the **raster card outline**, while the face, texture and both shadow casters stay aligned in the scene (0 px). Likely the HWND/swap-chain size and the composition clip/rim size update in different frames.

## Owns
`src/v08_native.py` (resize/commit path only), `tests/test_resize_alignment.py` (new)

## Do
Make the window bounds, the clip, the rim and the content texture size change in one composition commit per resize step (for example `SetWindowPos` with `SWP_NOREDRAW` plus the composition update in the same batch, or a deferred window resize after the commit). No intermediate frame may show the outline offset.

## Done when
- [ ] A private-desktop test: a resize gesture over 30 steps has a max outline-vs-scene offset ≤ 1 px on every captured frame
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/resize-drift tasks/queue/DRIFT-1-resize-drift.md`
