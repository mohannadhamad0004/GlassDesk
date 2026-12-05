# LV-1: Brightness setter WMI NULL error (criteria 5, 7)

**Time box:** 30m. **Branch:** `agent/v3-lv1-brightness`.

## Evidence
QA-B1: the WMI setter "raises on return despite applying". QA-B2: "brightness WMI logs NULL pointer access".

## Owns
`src/system_levels.py`, `tests/test_system_levels.py`

## Do
Fix `set_brightness` (`WmiMonitorBrightnessMethods.WmiSetBrightness`): the correct out-param/return handling, no exception when the call succeeded, and return True/False accurately. Keep the event subscription.

## Done when
- [ ] A regression test with a fake WMI method that returns a NULL out-param. A live read-only probe plus a single ±1 step that is restored, in `docs/evidence/LV-1/`
- [ ] `tasks/v3/README.md` §6
