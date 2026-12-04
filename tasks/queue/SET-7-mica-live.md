# SET-7: Mica must visibly respond to the wallpaper (criterion 3b)

**Model:** gpt-6.2-sol, Medium. **Time box:** 45m. **Branch:** `agent/set-mica-live`.

## Evidence
QA `docs/qa/run-f33c6e4`: on a build **with SET-5**, the Settings HWND reports Mica (type 2) but shows **0.00 RGB shift** between the light and dark wallpaper at every scale. Possible causes: the capture saw an inactive window (Mica's inactive fallback is flat); a remaining opaque QML layer or `QQuickWindow` clear colour at runtime (not off-screen); `WS_EX_NOREDIRECTIONBITMAP` / RHI swapchain alpha not enabled (DirectComposition alpha needs `QSurfaceFormat.setAlphaBufferSize(8)` before the window is created and a transparent RHI clear); or DWM dark-mode/caption attributes.

## Owns
`src/settings_qt/**`, `tests/test_settings_qt_mica.py`

## Do
On a real (private-desktop or minimised-safe) Settings window, read back the composed pixels (`PrintWindow` with `PW_RENDERFULLCONTENT`, or DWM thumbnail capture) over two different solid backdrops placed behind it. Find the opaque layer and remove it. Make sure the window is created with an alpha-capable swapchain. Keep text contrast.

## Done when
- [ ] A test or probe shows that the composed pixel in the sidebar changes by ≥ 2 RGB between the two backdrops (numbers in the report)
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, `python tools/premerge_scope.py agent/set-mica-live tasks/queue/SET-7-mica-live.md`
