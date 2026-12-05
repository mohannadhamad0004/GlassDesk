# A1a: Theme core, light/dark mode for the glass itself (FIX-1, Phase A, serial)

**Time box:** 1h. **Branch:** `agent/v3-a1a-theme-core`.

## Goal
Implement `src/theme.py` exactly as `contracts/theme.md` specifies, and make the **glass layer** (tint, border, sheen, tint opacity) follow the colour mode. Text/icon colours on the surfaces are A1b/A1c.

## Owns
`src/theme.py` (new), `src/v08_native.py` (Surface glass style: tint, border, sheen, opacity only), `src/desktop_core.py` (`palette` / mode wiring / on_change → relayout + repaint), `src/desktop_common.py` (`PALETTES` light/dark derived from theme), `tests/test_theme.py` (new), `tools/premerge_scope.py` (**only** the task-ID regex: accept mixed case like `A1a`; added 13:20), `tests/test_premerge_scope.py` (a regression case for mixed-case IDs)

## Do
1. `theme.py` per the contract, reading `contracts/tokens.json` `modes`. `mode()` resolves Settings `appearance` + Windows `AppsUseLightTheme`. Watch `WM_SETTINGCHANGE` ("ImmersiveColorSet") for System mode through the UI queue.
2. The glass tint, border and sheen per mode. `tint_opacity(role, backdrop_luma)`: compute the minimum opacity reaching 4.5:1 for `text_primary` over (tint ⊕ backdrop). Get `backdrop_luma` from the wallpaper bitmap region under the surface (read `HKCU\Control Panel\Desktop\WallPaper` or the transcoded wallpaper; downsample once; cache per placement + wallpaper path/mtime).
3. A mode change → all surfaces re-style and repaint within 300 ms.

## Done when
- [ ] Unit tests: `mode()` resolution (Light/Dark/System × registry), `color()` per mode, `tint_opacity` hitting ≥ 4.5:1 for backdrop luma 0.0, 0.5 and 1.0 in both modes (and capped at 0.85), on_change fires once per change
- [ ] Off-screen PNGs of a widget-role and a dock-role glass surface in light and dark mode over a white and a black synthetic backdrop at 1×/2× in `docs/evidence/A1a/`
- [ ] The full suite passes and the scope check passes (see `tasks/v3/README.md` §6)


