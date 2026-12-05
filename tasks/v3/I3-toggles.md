# I3: Quick toggles panel (B-Panels lane, criterion 7)

**Time box:** 1h. **Branch:** `agent/v3-i3-toggles`. **Start after:** Phase A merged.

## Contracts
`contracts/island_panels.md`. `contracts/system_levels.md` (**import only**: `src/system_levels.py` belongs to I1. If I1 isn't merged yet, use `getattr` fallbacks and test against a fake).

## Owns
`src/system_controls.py` (new), `src/island_panels/toggles.py` (new), `tests/test_toggles.py` (new), `requirements.txt` (**only** add `winrt-Windows.Devices.Radios==4!10.0.28000.2957`; added 14:27)

## Do
`TogglesPanel`: round glass toggles for Wi-Fi, Bluetooth, Do Not Disturb, Dark mode and Night light, plus volume and brightness sliders. `system_controls.py` reads and changes the real state where Windows allows it (Wi-Fi/Bluetooth via `Windows.Devices.Radios`, Dark mode via `AppsUseLightTheme`/`SystemUsesLightTheme` + broadcast, DND via Focus/quiet-hours if accessible). Otherwise open the matching `ms-settings:` page and **label the toggle "Opens Settings"**. Open the panel from a hotkey or an island click (document which). The sliders use `system_levels`.

## Done when
- [ ] Tests: each toggle's state read/write path with fakes, the "Opens Settings" fallback labelled, the sliders call `set_volume`/`set_brightness`
- [ ] `docs/evidence/I3/capabilities.md`: per toggle, direct vs "Opens Settings" on this machine
- [ ] Off-screen PNGs light and dark at 1×/2× in `docs/evidence/I3/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).

