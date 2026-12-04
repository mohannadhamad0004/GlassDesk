# SET-8: Settings control radius wrong at 2× (criterion 5), DEADLINE 11:40

**Model:** gpt-6.2-sol, Medium. **Time box:** 20m. **Branch:** `agent/set-radius`.

## Evidence
`docs/final/criteria.md` C5: at Settings app-2×, the fitted control radius is **4 DIP** against the requested 8 (`radius.control`). All other 23/24 groups pass.

## Owns
`src/settings_qt/**`, `tests/test_settings_qt_radius.py` (new)

## Do
Find where the control radius is applied in device pixels or divided by the DPR (`ControlFrame.qml`, `Theme.qml`, `SettingsButton`, `SegmentedControl`, `SettingsCombo`, the cards). It must be `radius.control` = 8 **DIP** at every scale. Change nothing else.

## Done when
- [ ] An off-screen grab at DPR 1.0 and 2.0 measures a corner radius of 8 DIP ± 1 (a test)
- [ ] Merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/set-radius tasks/queue/SET-8-settings-radius.md`, report done **by 11:40**
