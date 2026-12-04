# PERF-1: Replace the PowerShell media helper (≈99 MiB) with in-process WinRT

**Lane:** L1 or any free builder. **Model:** gpt-6.2-sol, Medium. **Time box:** 2h. **Branch:** `agent/perf-media`. **Start after:** BUG-1 merged (threading rules).

## Why
QA baseline: 243.1 MiB working set. The persistent `v08_media.ps1` PowerShell helper alone used ~99 MiB at T0. GOAL criterion 10 requires RAM to be justified, and a whole PowerShell host for media metadata isn't. L1-1 already ships WinRT projection packages.

## Owns
`src/v08_media.py`, `src/v08_media.ps1` (delete it if unused), `tests/test_media.py` (new)

## Do
Use `winrt` `Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager` in-process: current session, title, artist, thumbnail stream (cap 2 MiB, as before), playback state, timeline, and play/pause/next/previous/seek. Session and property change events replace polling, with a fallback poll only if events aren't available. Follow BUG-1's threading rule: WinRT callbacks never touch Tk, and they hand results over through the shared safe queue. Keep the public API that the island and music widget use.

## Done when
- [ ] The app process tree has no PowerShell media helper. RAM before → after is reported (same method as QA)
- [ ] Unit tests with a fake session manager: metadata, controls, seek, session switch, no session
- [ ] Idle CPU is unchanged or lower. `python -m unittest discover -s tests` passes
