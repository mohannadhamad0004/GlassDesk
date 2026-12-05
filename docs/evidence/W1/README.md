# W1 wallpaper matching evidence

The Calendar widget uses its native GDI+ painter over a software-composited fixture. The PNGs cover 1×, 1.5× and 2×. Contrast is measured against the worst sampled backdrop at the Match wallpaper preset's 62% opacity. Light and dark inputs are in `tools/qa/fixtures/`.

| Fixture | Tint | Accent | Mode | Accent contrast |
| --- | --- | --- | --- | --- |
| light | `#f1f5f8` | `#454033` | light | 4.63:1 |
| dark | `#130d10` | `#8c94a8` | dark | 4.55:1 |
| saturated | `#020a09` | `#ffd4d7` | dark | 4.54:1 |
