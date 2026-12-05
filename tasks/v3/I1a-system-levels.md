# I1a: System volume and brightness module (B-Island lane, criteria 5 and 7; no island-host dependency)

**Time box:** 1h. **Branch:** `agent/v3-i1a-system-levels`. Started early (V8): it doesn't touch any Phase A host.

## Contract
`contracts/system_levels.md`. Implement it fully.

## Owns
`src/system_levels.py` (new), `tests/test_system_levels.py` (new)

## Do
`volume()`, `set_volume`, `set_muted`, `brightness()`, `set_brightness` and `subscribe(callback)` per the contract. Core Audio `IAudioEndpointVolume` + `IAudioEndpointVolumeCallback` (and default-device changes through `IMMNotificationClient`). WMI brightness with `WmiMonitorBrightnessEvent`. Callbacks are delivered via the BUG-1 UI queue, never Tk from COM/WMI threads. `brightness()` returns `None` if there is no internal panel.

## Done when
- [ ] Tests with fakes: get/set round-trip, mute, callback marshalled to the UI queue, default-device change re-binds, brightness None path
- [ ] A live read-only probe on this machine (no level changes; restore anything touched): the current volume/mute and whether brightness is supported, in `docs/evidence/I1a/probe.md`
- [ ] `tasks/v3/README.md` §6
