# SET-5: Let Mica show through Qt Settings (criterion 3b / 9)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/set-mica`.

## Symptom (QA `docs/qa/run-9a920e2/`, row 3b)
The Settings HWND reports `DWMWA_SYSTEMBACKDROP_TYPE` = 2 (Mica) at every scale, but the client shows **0 RGB shift** between the light and dark wallpaper fixtures. Something opaque covers the Mica: the QML root/window background, or a full-window `Rectangle` with alpha 1.

## Owns
`src/settings_qt/**`, `tests/test_settings_qt_mica.py` (new)

## Do
1. The window's colour is transparent (`QQuickWindow.setColor(Qt.transparent)` / `color: "transparent"`), with the frame extended into the client (`DwmExtendFrameIntoClientArea` −1 margins), so the Mica backdrop reaches the client.
2. The page and navigation backgrounds are **translucent** layers over Mica (Windows 11 pattern: navigation fully clear, content cards with a low-alpha fill from tokens). Text and controls keep their contrast.
3. Keep light and dark modes readable. Keep the focus ring, toggles and combos unchanged.

## Done when
- [ ] Off-screen check: the rendered root/background pixels have alpha < 255 where the design says clear (test)
- [ ] A test asserts the window colour is transparent and the frame extension is applied
- [ ] QA re-checks row 3b (≥ 2 RGB shift between fixtures)
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit, and run `python tools/premerge_scope.py agent/set-mica tasks/queue/SET-5-settings-mica.md`

## Added 01:00
Generalise `--page` deep-links to all six pages (cold launch and warm navigation), with a test per page id. L3-9a calls `open_settings(page='widgets')`.
