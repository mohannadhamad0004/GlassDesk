# Criterion 9 Settings interaction review

The review used the visible Qt Settings window on `f33c6e4cd29566712269b713a06b2e447a133e9f` and an isolated profile. On the Clock page, the Show seconds switch displayed a solid focus ring. Space enabled it, and a pointer click disabled it again. Both changes were verified in the saved profile. The Time format dropdown displayed a styled Qt popup, and keyboard selection saved the change from 24 to 12.

| Windows scale | Qt scale | Focus evidence | Popup evidence |
|---|---:|---|---|
| 100% | 1× | [Focus](100-toggle-focus.png) | [Popup](100-combo.png) |
| 150% | 1.5× | [Focus](150-toggle-focus.png) | [Popup](150-combo.png) |
| 175% | 1.75× | [Focus](175-toggle-focus.png) | [Popup](175-combo.png) |
| 100% | 2× substitute per D4 | [Focus](app2x-win100-toggle-focus.png) | [Popup](app2x-win100-combo.png) |

[Interaction readings](observations.json)
