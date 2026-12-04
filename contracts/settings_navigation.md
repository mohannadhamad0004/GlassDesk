# Contract: Settings page deep-links (orchestrator-owned)

Agreed 2026-12-04 ~01:05 between L3-9a (overlay side) and SET-5 (Qt side).

## Page ids
`appearance`, `dock`, `widgets`, `clock`, `startup`, `search`

## Cold launch
`python -m settings_qt --settings <profile> --overlay-window <RECOVERY_HWND> [--safe] [--page <id>] [--section <name>] [--review]`

## Warm navigation (`src/settings_qt/windows.py`)
- `request_settings_navigation(owner, page, section=None, review=False) -> bool`: delivers navigation to an already-open Settings window. Returns `True` if delivered, `False` if no window exists.
- `take_settings_navigation(owner) -> dict | None`: returns and clears any pending cold-start navigation request for `owner`.

## Overlay side (`src/desktop_settings.py`)
`Desktop.open_settings(page=None, section=None, review=False)`: the no-argument call still opens the default page (tray/recovery). The overlay side looks up the two functions with `getattr` and falls back to a cold launch.
