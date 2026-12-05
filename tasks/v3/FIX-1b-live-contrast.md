# FIX-1b: Live glass contrast + live radius (criteria 1, 3). PRIORITY, Astra High

**Model:** gpt-6.2-astra High. Justification: compositor/DWM problem, and Sol's A1a–c passed off-screen but failed live (the policy allows Astra after one Sol failure). **Time box:** 1h. **Branch:** `agent/v3-fix1b-live-contrast`.

## Evidence (`docs/qa/v3-b1-72d2765/summary.md` C1, C3)
Live contrast (text + Fluent glyphs, **excluding full-colour app/file icons per V10**): Light-mode failures on the expanded island 1.03:1, calendar 1.17, battery 3.00, date 3.08, compact island 2.47, music 3.80, clock 4.25; Dark is better but not clean. Off-screen (synthetic backdrops) passed ≥ 4.69:1, so the **live DWM Acrylic composition** doesn't reach the tint the theme computes (the accent-policy alpha mapping, luminosity/noise layers, or wallpaper-luma sampling vs the real Spotlight image). Also C3: the **Roundness** slider saves the radius, but the dock's retained composition clip isn't rebuilt (`Surface.style()` stores the radius; only a size change rebuilds the clip).

## Owns
`src/theme.py`, `src/v08_native.py` (glass style/tint/clip only), `src/desktop_core.py` (mode/radius apply only), `tests/test_live_contrast.py` (new), `tests/test_theme.py`

## Do
1. Reproduce on a **private desktop with real DWM composition** (as SET-7 did: `PrintWindow(PW_RENDERFULLCONTENT)` / a DWM thumbnail readback) over the QA wallpaper fixtures (`tools/qa` fixtures; the light and dark images): measure the composited glass luminance under text per surface versus `theme.tint_opacity`'s prediction.
2. Fix the model: calibrate the effective tint opacity / tint colour sent to DWM so the **composited** background meets 4.5:1 for `text_primary`/`label`/`icon` (and 3:1 for chart lines, V11) on both fixtures, both modes. Sample the wallpaper luma from the real wallpaper actually shown (the Spotlight/transcoded image, with fit/fill mapping to screen coordinates).
3. Radius: `Surface.style()` with a new radius rebuilds the composition clip/rim/shadow geometry immediately.
4. If a token value must change (for example `label` alpha), file a `--needs-input` request with the exact value; don't edit `contracts/`.

## Done when
- [ ] A private-desktop composited readback over both fixtures: every widget/island/dock text and glyph ≥ 4.5:1 (charts ≥ 3:1) in both modes (table in the report)
- [ ] Regression tests: the tint calibration and radius clip rebuild
- [ ] `tasks/v3/README.md` §6
