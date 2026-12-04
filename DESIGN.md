# DESIGN.md — GlassDesk visual system (v2 target, see GOAL.md)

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
| `glass.tint.opacity` | 0.55 (dock and island), 0.62 (widgets). This is the **effective** tint that reaches the compositor, not a slider value. Allowed range 0.55–0.65. Default must NOT be 100% |
| `glass.border` | 1px vertical gradient: `rgba(255,255,255,0.18)` top → `rgba(255,255,255,0.04)` bottom |
| `glass.sheen` | Top sheen: linear gradient `rgba(255,255,255,0.06)` → transparent over the top 40% of the surface |
| `glass.shadow` | 2 layers: `0 1px 2px rgba(0,0,0,0.20)` (contact) + `0 8px 32px rgba(0,0,0,0.35)` (ambient) |
| `radius.widget` | 20px · `radius.dock` 22px · `radius.island` 18px · `radius.control` 8px |

### Color
| Token | Value |
|---|---|
| `text.primary` | `rgba(255,255,255,0.95)` |
| `text.secondary` | `rgba(255,255,255,0.62)` |
| `accent` | `#8AB4F8`, from the palette (Midnight / Ocean / Violet) |
| `warning` | `#F28B82` (low battery ≤ 15%, error states) |
| `chart.cpu / gpu / ram` | `#7DD3FC` / `#C4B5FD` / `#86EFAC` |

### Type: Segoe UI Variable (fallback: Segoe UI)
| Use | Size / weight |
|---|---|
| Clock digits | 40 / 300, tabular numbers, `text.primary` |
| Widget title | 15 / 600 |
| Body | 13 / 400 |
| Label | 13 / 400 at 60% opacity (`rgba(255,255,255,0.60)`) |
| Caption | 11 / 500, UPPERCASE, `text.secondary` |

### Spacing: 4px grid
Widget padding 16 · gap between widgets 12 · dock icon 40 · dock padding 8 · icon gap 6.

### Motion
Hover 120ms · open/close 180ms with ease-out `cubic-bezier(0.2,0,0,1)`. Animate transform and opacity only. All motion is scaled by the user's "Animation speed" setting.
Hover lift: translate −2px on Y. Press: scale 0.98. Both run 120–180ms with the ease-out above.

## Depth recipe (acceptance criterion for every UI task)
Every UI surface must pass all of these. Each UI task lists them as acceptance criteria and proves them with screenshots at 100/150/200% on light and dark wallpaper.
- [ ] **Glass tint 55–65% effective** (`glass.tint.opacity`): the wallpaper is clearly visible through the surface.
- [ ] **1px gradient border** (`glass.border`): white 18% at the top → 4% at the bottom.
- [ ] **Faint top sheen** (`glass.sheen`).
- [ ] **2-layer soft shadow** (`glass.shadow`): contact + ambient.
- [ ] **Type contrast:** clock digits weight 300, labels at 60% opacity, captions UPPERCASE 11px.
- [ ] **16px padding** inside every widget.
- [ ] **Real Fluent icons** (Segoe Fluent Icons, falling back to Segoe MDL2 Assets). No letters or Unicode stand-ins such as "v", "x", "⌃", "⌄" or "×".
- [ ] **Hover lift 2px + press scale 0.98**, over 120–180ms.

## Per-surface notes from the current screenshots
- **Dock:** too dense and too flat. Add the 6px icon gap, a hover lift (scale 1.08) and a running-app dot in `accent`.
- **Island (now playing):** make it a pill with album art, title and artist. Fix the flat "v" and "x" glyphs: use proper icons at 16px.
- **Widgets:** they're opaque now, and the Settings default of tint opacity 100% causes that. Unify the radii and use the padding scale.
- **Settings:** moves off Tkinter in T1: toggles break at 150%, it draws dotted focus rectangles, and its dropdowns are raw toolkit controls. The target stack is decided after the S1 spike. The new Settings uses `radius.control` segmented controls with accent fill, a visible focus ring (not dotted), and an anti-aliased "Live appearance" preview.

## Pixel gate (hard pass/fail, see GOAL.md criterion A)
400% zoomed crops of a corner, an icon edge and a text line, at 100% and 200% scaling, for the dock, the island, one widget and Settings. Any stair-stepping, colour fringing, halo or blurry upscaled icon is a fail, whatever else passes.
