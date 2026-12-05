# FIX-2b: Settings caption duplicate glyphs + Snap Layouts at 2× (criterion 2)

**Time box:** 45m. **Branch:** `agent/v3-fix2b-caption`. **Start after:** I2-UI merged.

## Evidence (`docs/qa/v3-b1-72d2765/summary.md` C2)
Duplicate caption glyphs at every scale (the native caption buttons drawn under the QML ones, a side effect of SET-7 keeping the native caption style for Mica activation). At app 2×, the extra glyphs are smaller and offset. Snap Layouts appear at 100/150/175% but **not at app 2×**.

## Owns
`src/settings_qt/titlebar.py`, `src/settings_qt/__main__.py`, `src/settings_qt/qml/SettingsWindow.qml`, `tests/test_settings_titlebar.py`

## Do
Keep the DWM activation/Mica behaviour (SET-7) but suppress the native caption button **painting** (`WM_NCCALCSIZE` client = full window, `DWMWA_CAPTION_BUTTON_BOUNDS`-aware, or `SetWindowTheme`/`WTNCA_NODRAWCAPTION|NODRAWICON` / `WTNCA_NOSYSMENU`) so only the QML buttons show. Fix the `WM_NCHITTEST` rect scaling under `QT_SCALE_FACTOR=2` / DPR 2 so `HTMAXBUTTON` lands on the visible maximize button (Snap Layouts at 2×).

## Done when
- [ ] Private-desktop composited readback (PrintWindow full content) shows exactly one glyph per button at all 4 scales
- [ ] The hit-test unit test at DPR 1/1.5/1.75/2 maps the visible button rects. Mica stays type 2 and active
- [ ] `tasks/v3/README.md` §6
