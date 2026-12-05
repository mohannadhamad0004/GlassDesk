# I2 island styles

Until I2-UI adds a Settings control, set `"island_style": "notch"` or `"island_style": "pill"` in the active v09 JSON profile and restart GlassDesk. The default profile is `%LOCALAPPDATA%\GlassDesk\settings-v09.json`. For a live switch from the running app’s UI thread, call `desktop.change("island_style", "notch")` to persist and apply it, or `desktop.island_controller.set_style("notch")` to preview it for the session.

## Off-screen renders

| Panel | Mode | 1× | 1.5× | 2× |
|---|---|---|---|---|
| Media | Light | [PNG](notch-media-light-1x.png) | [PNG](notch-media-light-1.5x.png) | [PNG](notch-media-light-2x.png) |
| Media | Dark | [PNG](notch-media-dark-1x.png) | [PNG](notch-media-dark-1.5x.png) | [PNG](notch-media-dark-2x.png) |
| Levels | Light | [PNG](notch-levels-light-1x.png) | [PNG](notch-levels-light-1.5x.png) | [PNG](notch-levels-light-2x.png) |
| Levels | Dark | [PNG](notch-levels-dark-1x.png) | [PNG](notch-levels-dark-1.5x.png) | [PNG](notch-levels-dark-2x.png) |

[Lower-left corner at 400%](notch-bottom-left-400pct.png), enlarged from the dark 2× levels render with nearest-neighbor sampling. The PNGs come from the native GDI+ layered fallback with the surface upload intercepted off-screen. Their first row is the work-area boundary. The active Windows compositor supplies the live glass backdrop on the display.

## Verification

- The dock, compact pill, expanded pill, Clock widget, and search each matched the pre-I2 baseline `2ab2af3` at 1× and 2× in light and dark mode. All 20 off-screen frames had identical decoded RGBA SHA-256 values, including content, border, sheen, and shadow.
- Regression tests exercise top placement, corner hit testing, per-pixel antialiasing, below-only shadow, composition scene restoration, and saved-style reload at the applicable scales. The geometry and raster checks cover 1×, 1.5×, 1.75×, and 2×.
- At those four scales, 40 live media switches took 1.02 ms median and 3.51 ms maximum, and 40 levels switches took 0.61 ms median and 3.86 ms maximum. These timings cover the synchronous host call and native composition updates with window showing suppressed. Display presentation latency still requires QA.
- Display QA should check that live acrylic reaches the work-area boundary, the notch has square top corners and smooth rounded bottom corners, the shadow stays beneath the island, and each panel remains readable after a live switch or a warm hotkey open.
