# W1b: Theme accent/tint override setters (finishes W1, criterion 4)

**Time box:** 30m. **Branch:** `agent/v3-w1b-theme-overrides`. **Start after:** FIX-1b merged.

## Owns
`src/theme.py` (**only** add `set_accent_override` / `set_tint_override` + precedence per `contracts/theme.md`), `tests/test_wallpaper_theme.py`

## Do
Implement the two additive setters exactly per the contract (precedence: manual flag > W1 override > tokens; the accent is adjusted to ≥ 4.5:1 per mode; `on_change` fires). W1 (merged) already calls them via `getattr`, so derived tint/accent now take effect live.

## Done when
- [ ] Tests: the precedence order, the accent contrast adjustment in both modes, on_change fires, None clears. A W1 end-to-end fixture test now changes `theme.color('accent')` and `glass_tint()`
- [ ] `tasks/v3/README.md` §6
