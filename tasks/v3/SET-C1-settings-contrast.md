# SET-C1: Settings contrast on Mica + Settings repaint latency (criteria 1, 3)

**Time box:** 1h. **Branch:** `agent/v3-setc1`. **Start after:** FIX-2b merged (shares settings_qt).

## Evidence (`docs/qa/v3-b1-72d2765/summary.md`)
C1: Settings 0/8 in both modes, lowest 2.03:1 (text on the transparent Mica sidebar/caption over light wallpapers in dark mode, and vice versa). C3: overlays restyle in ~97–114 ms after a Quick-setup card click, but **the Settings window itself updates last**, at 306–320 ms medians.

## Owns
`src/settings_qt/**` except `titlebar.py`/`__main__.py`/`qml/SettingsWindow.qml` (FIX-2b's), `tests/test_settings_contrast.py` (new); added 15:59 (FIX-2b merged): `src/settings_qt/qml/SettingsWindow.qml` (**only** the window/caption/sidebar background scrim), `tests/test_settings_qt_mica.py` (only the zero-alpha assertions → Mica still type 2 + contrast-safe scrim alpha), `tests/test_quick_setup.py` (only the save-completed-on-return ordering → model updated before save)

## Do
1. Contrast: keep Mica, but make the content/navigation layers a theme-correct translucent scrim, so text ≥ 4.5:1 over any wallpaper in both modes (Windows 11 Settings does this: Mica Alt/tinted layers). Follow `theme.mode()`.
2. Latency: on a card click, update the Settings preview/theme **locally and immediately** (optimistic UI), then save and notify. Remove any wait for the round-trip before Settings repaints.

## Done when
- [ ] A private-desktop composited readback over both QA wallpaper fixtures: Settings text ≥ 4.5:1 in both modes, on Quick setup + all 6 pages
- [ ] A test: a card click updates the Settings model before the save completes (ordering)
- [ ] `tasks/v3/README.md` §6

