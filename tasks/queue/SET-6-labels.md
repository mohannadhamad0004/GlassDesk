# SET-6: Human-readable option labels in Qt Settings (criterion 9 polish)

**Model:** gpt-6.2-sol, Medium. **Time box:** 30m. **Branch:** `agent/set-labels`.

## Evidence
`docs/qa/run-9a920e2/captures/app2x-win100-dark-settings-page-1.png`: the Dock edge combo shows the raw value **"bottom"**. Other combos/segments may also show raw profile values (`top`, `center`, `start`, `24`, `iso`, hotkey ids, taskbar modes).

## Owns
`src/settings_qt/**`, `tests/test_settings_qt_labels.py` (new)

## Do
Map every combo/segmented option to a display label (for example `bottom` → "Bottom", `center` → "Center", `24` → "24-hour", `iso` → "ISO (2026-12-04)"). Keep the stored values unchanged. Use one label table, not per-page strings.

## Done when
- [ ] A test: every option of every combo/segment has a display label that differs from a raw lowercase id (or is an explicit proper noun), and stored values round-trip unchanged
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/set-labels tasks/queue/SET-6-labels.md`
