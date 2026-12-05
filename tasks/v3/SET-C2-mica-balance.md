# SET-C2: Settings Mica transmission ≥ 2 RGB AND text ≥ 4.5:1 (v2 C3b regression + v3 C1)

**Time box:** 45m. **Branch:** `agent/v3-setc2`.

## Evidence
QA-V2: v2 criterion 3b (Settings Mica: active type 2 and ≥ 2 RGB shift between the light and dark wallpaper fixtures) now measures **1 RGB**. SET-C1's contrast scrim made the Settings background too opaque. v2 measured 5.70–6.77 RGB at 529922f.

## Owns
`src/settings_qt/**`, `tests/test_settings_contrast.py`, `tests/test_settings_qt_mica.py`

## Do
Retune the scrim per region: keep the **caption + navigation** areas lighter (more Mica transmission, which is where QA samples the shift) and put the stronger scrim only behind **content cards/text blocks**, so the text keeps ≥ 4.5:1 (V16) while the window background shifts ≥ 2 RGB (target ≥ 4) between the fixtures. Use a private DWM readback over the QA light/dark wallpaper fixtures (as SET-7/SET-C1 did).

## Done when
- [ ] A private readback: sampled caption/sidebar shift ≥ 2 RGB between the fixtures (both modes), Mica type 2. Text V16 ≥ 4.5:1 on Quick setup + all 6 pages, both modes, at 1×/2×
- [ ] Tests updated for both constraints
- [ ] `tasks/v3/README.md` §6
