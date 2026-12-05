# I2-UI: Island style selector in Settings (criterion 6 "one setting")

**Time box:** 30m. **Branch:** `agent/v3-i2ui`. **Start after:** D1 and I2 merged (D1 owns `src/settings_qt/**` until then).

## Owns
`src/settings_qt/**` (Dock & Island page: an "Island style" segmented control "Floating pill" / "Notch", with a one-line description), `tests/test_settings_island_style.py` (new)

## Do
Bind it to the v09 `island_style` key through the existing save + SettingsChanged path. Switching applies live (I2's `host.set_style`).

## Done when
- [ ] Test: the control writes `island_style`, the label table has entries for both options, the description is non-empty
- [ ] Off-screen grab light and dark in `docs/evidence/I2-UI/`
- [ ] `tasks/v3/README.md` §6
