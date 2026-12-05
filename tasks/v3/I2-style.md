# I2: Island style: floating pill or notch on the top edge (B-Island lane, criterion 6)

**Time box:** 1h. **Branch:** `agent/v3-i2-style`. **Start after:** I1 merged.

## Owns
`src/island_style.py` (new), `src/island_host.py` (**only** the `style_geometry` / style-painting region A2 left as a hook), `tests/test_island_style.py` (new); added 14:35 (narrow): `tests/test_island_host.py` (only the placeholder notch-geometry assertion → top+0), `src/desktop_hotkeys.py` (only make warm hidden placement use `_island_geometry` / the style edge). also added 14:35: `src/v08_native.py` (**only** an optional per-surface shape hook (per-corner radii / shape callback) in `Surface.resize_scene`/`message`/`paint_layered` + software_skin geometry/shadow reuse; default = today's four equal corners, so every existing surface stays pixel-identical). **Not** `src/settings_qt/**` (D1 owns it; the selector is task I2-UI)

## Do
`island_style` setting: "pill" (today's floating pill, unchanged) | "notch" (attached flush to the top edge of the work area, square top corners, anti-aliased rounded bottom corners at `radius.island`, the shadow only below). Switching takes effect live (`host.set_style`) within 300 ms. Every panel still fits in both styles.

## Done when
- [ ] Tests: the geometry for both styles at 1×/1.5×/1.75×/2× (the notch's top edge = the work area's top, the radius on the bottom corners only), a live switch, the setting round-trips
- [ ] Off-screen PNGs of the notch (media, levels) light and dark at 1×/2×, plus a 400% crop of a bottom corner in `docs/evidence/I2/`
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).


