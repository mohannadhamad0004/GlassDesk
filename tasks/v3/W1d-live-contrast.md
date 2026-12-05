# W1d: Match wallpaper meets 4.5:1 LIVE (criterion 4)

**Time box:** 45m. **Branch:** `agent/v3-w1d-live`.

## Evidence (`docs/final/v3-e5121fb/f2a/summary.md`)
Live on the QA light fixture with Match wallpaper on: **island clock 4.144:1** (twice), 4.391:1 with a tint override. The dark fixture gives 8.108:1. W1c's private model predicted 4.686:1, so the **live composite is darker than the model** by ~0.5:1.

## Owns
`src/wallpaper_theme.py`, `tests/test_wallpaper_theme.py`

## Do
Calibrate the derivation against the live gap: require a **modeled ≥ 5.2:1** (≈ 0.5 safety margin) for every text role when Match wallpaper derives the tint/mode, or prefer the safer mode (dark glass) on bright wallpapers when light glass can't reach the margin. Use FIX-1b's calibration data/readback, and verify with a private DWM readback of the island clock over the QA light fixture.

## Done when
- [ ] A private DWM readback: island clock ≥ 4.8:1 on the light fixture with Match on (QA confirms ≥ 4.5 live). The dark fixture is unchanged
- [ ] The test asserts the 5.2 modeled floor
- [ ] `tasks/v3/README.md` §6
