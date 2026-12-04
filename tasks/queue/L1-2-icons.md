# L1-2: Crisp icons at any scale (lane L1)

**Model:** gpt-6.2-astra, High. **Time box:** 2h. **Branch:** `agent/l1-icons`. **Start after:** L1-1 merged into `agent/integration`.

## Goal
No upscaled or blurry icons anywhere (criterion 1–2, 6). Real Fluent glyphs through one Canvas API.

## Owns
`src/v08_shell.py`, `src/v08_native.py` (Canvas icon/glyph drawing only), `src/windows_icons.py`, `tests/test_icons.py` (new)

## Do
1. `get_icon(path, px)`: get the largest shell image (`SHIL_JUMBO` 256, falling back to `SHIL_EXTRALARGE`), downscale **once** with high-quality filtering to exactly `px`, and keep premultiplied alpha. Cache by `(path, px)` with an LRU (128 entries) and release HICONs/bitmaps on eviction. Keep the old one-argument call working by defaulting to 48.
2. `Canvas.icon(name_or_codepoint, x, y, size_dip, color)`: Segoe Fluent Icons, falling back to Segoe MDL2 Assets, drawn grayscale-AA at the exact device size, snapped to whole pixels. Add a small name map in `v08_native.py` for the glyphs the UI uses (chevron up/down, close, play, pause, next, previous, search, calendar, battery levels, wifi, cpu/chip, music, settings, pin, home).
3. (Moved to L1-1: `GLASSDESK_FORCE_SCALE=2`.) Make sure icon and glyph rendering honours it.

## Done when
- [ ] Off-screen PNGs: one shell icon at 30/40/60/80 px, and every named glyph at 16 DIP × 1.0/1.5/2.0, in `docs/evidence/L1-2/`
- [ ] Unit tests: cache key/eviction, exact output size, the 1-arg fallback, icons at forced scale 2
- [ ] An edge-sharpness test (10–90% rise ≤ 1px) on a downscaled icon versus a naive upscale of the 48px image
- [ ] `python -m unittest discover -s tests` passes

