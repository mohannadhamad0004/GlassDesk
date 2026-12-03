# DESIGN.md — GlassDesk visual system (v1.1 target)

## Quality bar (non-negotiable)
- **Crisp at any scaling:** text and icons are sharp at 100/125/150/200%. The process is Per-Monitor-V2 DPI aware. Nothing is bitmap-stretched by Windows.
- **Smooth edges:** rounded corners are anti-aliased (per-pixel alpha). No color-key transparency, no stair-stepped edges.
- **Real glass:** you can see the wallpaper through every surface. It's blurred and tinted, never a flat opaque fill.
- **Consistent:** every surface uses the tokens below.

## Tokens
### Surface (glass)
| Token | Value |
|---|---|
| `glass.backdrop` | Acrylic (DWM `DWMSBT_TRANSIENTWINDOW`), or Mica for settings |
| `glass.tint` | `#141A24` |
| `glass.tint.opacity` | 0.55 (dock and island), 0.62 (widgets) — default must NOT be 100% |
| `glass.border` | 1px `rgba(255,255,255,0.10)`, top highlight `rgba(255,255,255,0.16)` |
| `glass.shadow` | `0 8px 32px rgba(0,0,0,0.35)` |
| `radius.widget` | 20px · `radius.dock` 22px · `radius.island` 18px · `radius.control` 8px |

### Color
| Token | Value |
|---|---|
| `text.primary` | `rgba(255,255,255,0.95)` |
| `text.secondary` | `rgba(255,255,255,0.62)` |
| `accent` | `#8AB4F8`, from the palette (Midnight / Ocean / Violet) |
| `chart.cpu / gpu / ram` | `#7DD3FC` / `#C4B5FD` / `#86EFAC` |

### Type: Segoe UI Variable (fallback: Segoe UI)
| Use | Size / weight |
|---|---|
| Clock | 40 / 600, tabular numbers |
| Widget title | 15 / 600 |
| Body | 13 / 400 |
| Caption | 11 / 500, `text.secondary` |

### Spacing: 4px grid
Widget padding 16 · gap between widgets 12 · dock icon 40 · dock padding 8 · icon gap 6.

### Motion
Hover 120ms · open/close 180ms with ease-out `cubic-bezier(0.2,0,0,1)`. Animate transform and opacity only. All motion is scaled by the user's "Animation speed" setting.

## Per-surface notes from the current screenshots
- **Dock:** too dense and too flat. Add the 6px icon gap, a hover lift (scale 1.08) and a running-app dot in `accent`.
- **Island (now playing):** make it a pill with album art, title and artist. Fix the flat "v" and "x" glyphs: use proper icons at 16px.
- **Widgets:** they're opaque now, and the Settings default of tint opacity 100% causes that. Unify the radii and use the padding scale.
- **Settings:** the segmented buttons look like raw toolkit controls. Restyle them to `radius.control` and the accent fill. The "Live appearance" preview pill has jagged corners: anti-alias it.
