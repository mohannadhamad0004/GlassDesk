# W1: Match wallpaper (auto-blend) (B-Dock+Settings lane, criterion 4)

**Time box:** 1h. **Branch:** `agent/v3-w1-wallpaper`. **Start after:** Q1 merged (done). **Runs in parallel with the Settings fixes**: W1 does NOT touch `src/settings_qt/**` (V12).

## Contract
`contracts/theme.md` (`theme.set_override`).

## Owns
`src/wallpaper_theme.py` (new), `src/desktop_settings.py` (only the apply hook that runs wallpaper matching and detects manual overrides), `tests/test_wallpaper_theme.py` (new), `tools/build_portable.py` (**only** if a fixed allowlist really needs `src/wallpaper_theme.py`; added 15:22), `src/theme.py` (**only** the additive `set_accent_override`/`set_tint_override` per `contracts/theme.md`, and **only after FIX-1b merges**: until then, call them via `getattr` fallback; added 15:17)

## Do
With `match_wallpaper` on: read the current wallpaper (`SPI_GETDESKWALLPAPER` / `TranscodedWallpaper` / slideshow current image), derive the tint (a dominant colour, darkened or lightened for glass), the accent (the most saturated cluster, adjusted to ≥ 4.5:1) and the colour mode (luminance). Apply through `theme.set_override` plus the tint/accent settings. Watch `WM_SETTINGCHANGE`/`SPI_SETDESKWALLPAPER` and slideshow changes (registry/transcoded file mtime, event-driven, no tight polling), and update within 2 s. **Any manual change to tint, accent or mode turns matching off for that setting only**: detect it on the overlay side (a saved value differs from the last auto-derived value → set `match_wallpaper_overrides[setting]=True` through the settings store). The schema keys exist (Q1).

## Done when
- [ ] Tests: derivation on fixture images (a light photo, a dark photo, a saturated one), contrast ≥ 4.5:1 after derivation, a change event updates within the simulated 2 s, a manual override disables that setting only
- [ ] `docs/evidence/W1/`: three wallpaper fixtures → derived tint/accent/mode, plus PNGs of a widget on each
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).



