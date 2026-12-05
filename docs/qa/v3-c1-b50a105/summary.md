# GlassDesk v3 Criterion 1 · V16 live contrast

Product commit `b50a105d49a4eb43007240a1a2c8af97d285fb5e`. **Criterion 1 failed with 168/192 cells passing V16.** Light passed 80/96 and Dark passed 88/96. The matrix contains 288 verified captures and 6,768 observed draws. Four targeted recaptures recovered one unstable Battery pair and three window overlaps in Date and Network.

- All eight Light-mode Settings cells fell below 4.5:1. The lowest was the Restore taskbar button at 4.08:1. Muted descriptions also fell below the threshold. [Settings crop](worst/settings.png)
- All 16 Search cells had passing measured text and glyphs. Each cell failed on the expected placeholder draw, which was unmeasured. A separate 150% check showed the empty Search field before any QA ink toggle. [Search field](worst/search-placeholder.png)
- The Dock, both Island states, and all seven widgets passed V16 in every condition. The lowest Performance chart stroke measured 3.24:1 against the 3:1 gate. [Chart crop](worst/performance.png)

Text and Fluent glyphs use 4.5:1. The foreground RGB and alpha come from each observed draw. The effective foreground is alpha-composited over the median-luminance RGB sample in the live 2–4 physical pixel ring. Pixels that changed when ink was hidden are excluded from this ring. The ring follows the visible ink bounds inside each draw's layout box.

V10 excludes full-color shell artwork. V11 keeps the 3:1 stroke gate for charts. Ink-peak compares the stroke interiors from the paired images. The Windows reference uses a native Rich Edit text sample or a system glyph at the same physical font size, with the measured background and effective foreground from the app draw. Charts have no native text reference.

The V16 verdict requires all expected captures at their verified scales and all app draws to meet their threshold. Settings combines the visible portions of Quick setup and six Advanced pages in one cell. The ink-peak and native verdicts are diagnostic. Ratios in the cell table are the lowest measured ratio in each column and can belong to different draws.

[Per-draw measurements and capture errors](contrast.json.gz)

## Native calibration

| Native control | Expected | V16 | Ink-peak | Calibrated |
|---|---:|---:|---:|---|
| [native-light-text](worst/native-light-text.png) | 16.72:1 | 16.72:1 | 16.72:1 | PASS |
| [native-light-glyph](worst/native-light-glyph.png) | 16.72:1 | 16.72:1 | 16.72:1 | PASS |
| [native-dark-text](worst/native-dark-text.png) | 16.72:1 | 16.72:1 | 16.72:1 | PASS |
| [native-dark-glyph](worst/native-dark-glyph.png) | 16.72:1 | 16.72:1 | 16.72:1 | PASS |
| [native-light-low-text](worst/native-light-low-text.png) | 1.58:1 | 1.58:1 | 1.58:1 | PASS |
| [native-light-low-glyph](worst/native-light-low-glyph.png) | 1.58:1 | 1.58:1 | 1.58:1 | PASS |
| [native-dark-low-text](worst/native-dark-low-text.png) | 1.77:1 | 1.77:1 | 1.77:1 | PASS |
| [native-dark-low-glyph](worst/native-dark-low-glyph.png) | 1.77:1 | 1.77:1 | 1.77:1 | PASS |

## Lowest-contrast crops

Each crop shows the captured ink on the left and the corresponding backdrop capture on the right. The diagnostic values in this table refer to the same draw.

| Surface | Condition | Draw | V16 | Ink-peak | Native |
|---|---|---|---:|---:|---:|
| [dock](worst/dock.png) | app2x-win100 / Light / dark | text | 5.47:1 | 5.40:1 | 2.87:1 |
| [island-compact](worst/island-compact.png) | 100 / Light / dark | text | 4.87:1 | 4.31:1 | 3.47:1 |
| [island-expanded](worst/island-expanded.png) | app2x-win100 / Light / dark | text | 4.83:1 | 4.79:1 | 3.04:1 |
| [clock](worst/clock.png) | 100 / Light / dark | text | 5.42:1 | 5.37:1 | 2.83:1 |
| [date](worst/date.png) | app2x-win100 / Light / dark | text | 5.58:1 | 5.54:1 | 2.87:1 |
| [calendar](worst/calendar.png) | 150 / Light / dark | text | 4.78:1 | 4.81:1 | 2.65:1 |
| [battery](worst/battery.png) | app2x-win100 / Light / dark | text | 5.47:1 | 5.39:1 | 2.87:1 |
| [performance](worst/performance.png) | 100 / Light / dark | chart | 3.24:1 | 3.24:1 | — |
| [network](worst/network.png) | app2x-win100 / Light / dark | text | 5.43:1 | 5.39:1 | 2.84:1 |
| [music](worst/music.png) | 100 / Dark / light | glyph | 6.74:1 | 6.66:1 | 6.24:1 |
| [settings](worst/settings.png) | 100 / Light / dark | text | 4.08:1 | 3.93:1 | 3.03:1 |
| [search](worst/search.png) | 100 / Dark / light | text | 4.72:1 | 4.67:1 | 3.38:1 |

### Lowest text or glyph ink-peak per scale

| Scale | Surface | Draw size | V16 | Ink-peak | Native |
|---|---|---:|---:|---:|---:|
| [100](worst/ink-peak-100.png) | island-expanded | 11 px | 5.70:1 | 2.10:1 | 2.92:1 |
| [150](worst/ink-peak-150.png) | settings | 20 px | 8.28:1 | 3.19:1 | 5.06:1 |
| [175](worst/ink-peak-175.png) | settings | 23 px | 4.95:1 | 3.94:1 | 3.48:1 |
| [app2x-win100](worst/ink-peak-app2x-win100.png) | settings | 26 px | 4.96:1 | 4.00:1 | 3.79:1 |

## Cell results

| Scale | Mode | Fixture | Surface | V16 | Ink-peak | Native | Capture gaps | Unmeasured draws |
|---|---|---|---|---|---|---|---:|---:|
| 100 | Light | light | dock | PASS · 6.40:1 | FAIL · 3.70:1 | FAIL · 3.14:1 | 0 | 0 |
| 100 | Light | light | island-compact | PASS · 5.51:1 | FAIL · 2.91:1 | FAIL · 3.80:1 | 0 | 0 |
| 100 | Light | light | island-expanded | PASS · 5.45:1 | FAIL · 2.15:1 | FAIL · 2.98:1 | 0 | 0 |
| 100 | Light | light | clock | PASS · 6.23:1 | PASS · 6.11:1 | FAIL · 3.04:1 | 0 | 0 |
| 100 | Light | light | date | PASS · 6.40:1 | PASS · 6.41:1 | FAIL · 3.11:1 | 0 | 0 |
| 100 | Light | light | calendar | PASS · 5.39:1 | FAIL · 3.19:1 | FAIL · 3.00:1 | 0 | 0 |
| 100 | Light | light | battery | PASS · 6.32:1 | PASS · 6.25:1 | FAIL · 3.10:1 | 0 | 0 |
| 100 | Light | light | performance | PASS · 3.79:1 | FAIL · 3.79:1 | FAIL · 3.11:1 | 0 | 0 |
| 100 | Light | light | network | PASS · 6.35:1 | PASS · 5.28:1 | FAIL · 3.10:1 | 0 | 0 |
| 100 | Light | light | music | PASS · 10.55:1 | PASS · 10.51:1 | PASS · 4.59:1 | 0 | 0 |
| 100 | Light | light | settings | FAIL · 4.08:1 | FAIL · 2.77:1 | FAIL · 2.84:1 | 0 | 0 |
| 100 | Light | light | search | FAIL · 5.95:1 | FAIL · 5.91:1 | FAIL · 2.98:1 | 0 | 1 |
| 100 | Light | dark | dock | PASS · 5.52:1 | FAIL · 3.40:1 | FAIL · 2.89:1 | 0 | 0 |
| 100 | Light | dark | island-compact | PASS · 4.87:1 | FAIL · 2.73:1 | FAIL · 3.47:1 | 0 | 0 |
| 100 | Light | dark | island-expanded | PASS · 4.85:1 | FAIL · 2.10:1 | FAIL · 2.80:1 | 0 | 0 |
| 100 | Light | dark | clock | PASS · 5.42:1 | PASS · 5.37:1 | FAIL · 2.83:1 | 0 | 0 |
| 100 | Light | dark | date | PASS · 5.64:1 | PASS · 5.61:1 | FAIL · 2.91:1 | 0 | 0 |
| 100 | Light | dark | calendar | PASS · 4.79:1 | FAIL · 3.00:1 | FAIL · 2.83:1 | 0 | 0 |
| 100 | Light | dark | battery | PASS · 5.48:1 | PASS · 5.41:1 | FAIL · 2.88:1 | 0 | 0 |
| 100 | Light | dark | performance | PASS · 3.24:1 | FAIL · 3.24:1 | FAIL · 3.04:1 | 0 | 0 |
| 100 | Light | dark | network | PASS · 5.49:1 | PASS · 4.68:1 | FAIL · 2.89:1 | 0 | 0 |
| 100 | Light | dark | music | PASS · 8.50:1 | PASS · 8.38:1 | FAIL · 4.10:1 | 0 | 0 |
| 100 | Light | dark | settings | FAIL · 4.08:1 | FAIL · 2.76:1 | FAIL · 2.82:1 | 0 | 0 |
| 100 | Light | dark | search | FAIL · 5.25:1 | FAIL · 5.21:1 | FAIL · 2.83:1 | 0 | 1 |
| 100 | Dark | light | dock | PASS · 6.20:1 | FAIL · 4.34:1 | FAIL · 4.22:1 | 0 | 0 |
| 100 | Dark | light | island-compact | PASS · 5.86:1 | PASS · 4.81:1 | PASS · 4.77:1 | 0 | 0 |
| 100 | Dark | light | island-expanded | PASS · 5.46:1 | FAIL · 3.64:1 | FAIL · 3.81:1 | 0 | 0 |
| 100 | Dark | light | clock | PASS · 6.38:1 | PASS · 6.20:1 | FAIL · 4.33:1 | 0 | 0 |
| 100 | Dark | light | date | PASS · 5.82:1 | PASS · 5.79:1 | FAIL · 4.00:1 | 0 | 0 |
| 100 | Dark | light | calendar | PASS · 5.58:1 | FAIL · 3.71:1 | FAIL · 4.00:1 | 0 | 0 |
| 100 | Dark | light | battery | PASS · 5.83:1 | FAIL · 3.75:1 | FAIL · 4.01:1 | 0 | 0 |
| 100 | Dark | light | performance | PASS · 5.57:1 | PASS · 5.20:1 | FAIL · 3.94:1 | 0 | 0 |
| 100 | Dark | light | network | PASS · 6.19:1 | FAIL · 3.91:1 | FAIL · 4.22:1 | 0 | 0 |
| 100 | Dark | light | music | PASS · 6.74:1 | PASS · 6.66:1 | PASS · 6.24:1 | 0 | 0 |
| 100 | Dark | light | settings | PASS · 4.96:1 | FAIL · 2.90:1 | FAIL · 3.78:1 | 0 | 0 |
| 100 | Dark | light | search | FAIL · 4.72:1 | FAIL · 4.67:1 | FAIL · 3.38:1 | 0 | 1 |
| 100 | Dark | dark | dock | PASS · 7.04:1 | PASS · 4.79:1 | PASS · 6.37:1 | 0 | 0 |
| 100 | Dark | dark | island-compact | PASS · 6.68:1 | PASS · 5.44:1 | PASS · 5.41:1 | 0 | 0 |
| 100 | Dark | dark | island-expanded | PASS · 6.16:1 | FAIL · 4.12:1 | FAIL · 4.32:1 | 0 | 0 |
| 100 | Dark | dark | clock | PASS · 7.69:1 | PASS · 7.37:1 | PASS · 5.02:1 | 0 | 0 |
| 100 | Dark | dark | date | PASS · 6.98:1 | PASS · 6.88:1 | PASS · 6.30:1 | 0 | 0 |
| 100 | Dark | dark | calendar | PASS · 6.60:1 | FAIL · 4.25:1 | PASS · 4.71:1 | 0 | 0 |
| 100 | Dark | dark | battery | PASS · 6.96:1 | FAIL · 4.28:1 | PASS · 6.29:1 | 0 | 0 |
| 100 | Dark | dark | performance | PASS · 6.62:1 | PASS · 6.14:1 | PASS · 5.49:1 | 0 | 0 |
| 100 | Dark | dark | network | PASS · 7.38:1 | FAIL · 4.44:1 | PASS · 6.62:1 | 0 | 0 |
| 100 | Dark | dark | music | PASS · 8.23:1 | PASS · 8.08:1 | PASS · 7.50:1 | 0 | 0 |
| 100 | Dark | dark | settings | PASS · 4.96:1 | FAIL · 2.90:1 | FAIL · 3.77:1 | 0 | 0 |
| 100 | Dark | dark | search | FAIL · 5.55:1 | FAIL · 5.45:1 | FAIL · 3.84:1 | 0 | 1 |
| 150 | Light | light | dock | PASS · 6.36:1 | FAIL · 3.71:1 | FAIL · 3.10:1 | 0 | 0 |
| 150 | Light | light | island-compact | PASS · 5.51:1 | PASS · 5.49:1 | FAIL · 2.86:1 | 0 | 0 |
| 150 | Light | light | island-expanded | PASS · 5.42:1 | FAIL · 3.50:1 | FAIL · 2.55:1 | 0 | 0 |
| 150 | Light | light | clock | PASS · 6.24:1 | PASS · 6.11:1 | FAIL · 3.04:1 | 0 | 0 |
| 150 | Light | light | date | PASS · 6.35:1 | FAIL · 3.52:1 | FAIL · 3.09:1 | 0 | 0 |
| 150 | Light | light | calendar | PASS · 5.39:1 | PASS · 5.39:1 | FAIL · 2.57:1 | 0 | 0 |
| 150 | Light | light | battery | PASS · 6.32:1 | FAIL · 3.52:1 | FAIL · 3.10:1 | 0 | 0 |
| 150 | Light | light | performance | PASS · 3.91:1 | PASS · 3.91:1 | FAIL · 2.94:1 | 0 | 0 |
| 150 | Light | light | network | PASS · 6.33:1 | PASS · 6.27:1 | FAIL · 3.10:1 | 0 | 0 |
| 150 | Light | light | music | PASS · 10.40:1 | PASS · 10.31:1 | PASS · 7.02:1 | 0 | 0 |
| 150 | Light | light | settings | FAIL · 4.08:1 | FAIL · 3.19:1 | FAIL · 3.05:1 | 0 | 0 |
| 150 | Light | light | search | FAIL · 5.84:1 | FAIL · 5.78:1 | FAIL · 2.55:1 | 0 | 1 |
| 150 | Light | dark | dock | PASS · 5.51:1 | FAIL · 3.39:1 | FAIL · 2.88:1 | 0 | 0 |
| 150 | Light | dark | island-compact | PASS · 4.87:1 | PASS · 4.82:1 | FAIL · 2.71:1 | 0 | 0 |
| 150 | Light | dark | island-expanded | PASS · 4.83:1 | FAIL · 3.32:1 | FAIL · 2.43:1 | 0 | 0 |
| 150 | Light | dark | clock | PASS · 5.43:1 | PASS · 5.37:1 | FAIL · 2.83:1 | 0 | 0 |
| 150 | Light | dark | date | PASS · 5.62:1 | FAIL · 3.29:1 | FAIL · 2.90:1 | 0 | 0 |
| 150 | Light | dark | calendar | PASS · 4.78:1 | PASS · 4.81:1 | FAIL · 2.44:1 | 0 | 0 |
| 150 | Light | dark | battery | PASS · 5.48:1 | FAIL · 3.24:1 | FAIL · 2.88:1 | 0 | 0 |
| 150 | Light | dark | performance | PASS · 3.45:1 | PASS · 3.45:1 | FAIL · 2.83:1 | 0 | 0 |
| 150 | Light | dark | network | PASS · 5.48:1 | PASS · 5.46:1 | FAIL · 2.88:1 | 0 | 0 |
| 150 | Light | dark | music | PASS · 8.41:1 | PASS · 8.31:1 | FAIL · 4.07:1 | 0 | 0 |
| 150 | Light | dark | settings | FAIL · 4.08:1 | FAIL · 3.19:1 | FAIL · 2.43:1 | 0 | 0 |
| 150 | Light | dark | search | FAIL · 5.20:1 | FAIL · 5.18:1 | FAIL · 2.43:1 | 0 | 1 |
| 150 | Dark | light | dock | PASS · 6.23:1 | FAIL · 4.38:1 | FAIL · 3.66:1 | 0 | 0 |
| 150 | Dark | light | island-compact | PASS · 5.85:1 | PASS · 5.78:1 | PASS · 4.77:1 | 0 | 0 |
| 150 | Dark | light | island-expanded | PASS · 5.47:1 | PASS · 4.61:1 | FAIL · 3.33:1 | 0 | 0 |
| 150 | Dark | light | clock | PASS · 6.32:1 | PASS · 6.20:1 | FAIL · 4.29:1 | 0 | 0 |
| 150 | Dark | light | date | PASS · 5.93:1 | PASS · 4.81:1 | FAIL · 4.07:1 | 0 | 0 |
| 150 | Dark | light | calendar | PASS · 5.58:1 | PASS · 5.60:1 | FAIL · 3.47:1 | 0 | 0 |
| 150 | Dark | light | battery | PASS · 5.89:1 | PASS · 4.81:1 | FAIL · 3.52:1 | 0 | 0 |
| 150 | Dark | light | performance | PASS · 5.43:1 | PASS · 5.43:1 | FAIL · 3.42:1 | 0 | 0 |
| 150 | Dark | light | network | PASS · 6.20:1 | PASS · 6.17:1 | FAIL · 3.66:1 | 0 | 0 |
| 150 | Dark | light | music | PASS · 6.86:1 | PASS · 6.75:1 | PASS · 6.26:1 | 0 | 0 |
| 150 | Dark | light | settings | PASS · 4.96:1 | FAIL · 3.76:1 | FAIL · 3.49:1 | 0 | 0 |
| 150 | Dark | light | search | FAIL · 4.81:1 | FAIL · 4.77:1 | FAIL · 3.43:1 | 0 | 1 |
| 150 | Dark | dark | dock | PASS · 7.12:1 | PASS · 4.87:1 | PASS · 4.74:1 | 0 | 0 |
| 150 | Dark | dark | island-compact | PASS · 6.64:1 | PASS · 6.49:1 | PASS · 5.39:1 | 0 | 0 |
| 150 | Dark | dark | island-expanded | PASS · 6.27:1 | PASS · 5.35:1 | FAIL · 4.44:1 | 0 | 0 |
| 150 | Dark | dark | clock | PASS · 7.67:1 | PASS · 7.34:1 | PASS · 5.02:1 | 0 | 0 |
| 150 | Dark | dark | date | PASS · 7.12:1 | PASS · 5.62:1 | PASS · 4.70:1 | 0 | 0 |
| 150 | Dark | dark | calendar | PASS · 6.63:1 | PASS · 6.62:1 | PASS · 4.66:1 | 0 | 0 |
| 150 | Dark | dark | battery | PASS · 7.08:1 | PASS · 5.68:1 | PASS · 4.72:1 | 0 | 0 |
| 150 | Dark | dark | performance | PASS · 6.73:1 | PASS · 6.62:1 | PASS · 4.56:1 | 0 | 0 |
| 150 | Dark | dark | network | PASS · 7.38:1 | PASS · 7.34:1 | PASS · 4.83:1 | 0 | 0 |
| 150 | Dark | dark | music | PASS · 8.39:1 | PASS · 8.26:1 | PASS · 7.99:1 | 0 | 0 |
| 150 | Dark | dark | settings | PASS · 4.97:1 | FAIL · 4.06:1 | FAIL · 3.48:1 | 0 | 0 |
| 150 | Dark | dark | search | FAIL · 5.79:1 | FAIL · 5.68:1 | FAIL · 3.99:1 | 0 | 1 |
| 175 | Light | light | dock | PASS · 6.33:1 | PASS · 6.25:1 | FAIL · 4.20:1 | 0 | 0 |
| 175 | Light | light | island-compact | PASS · 5.53:1 | PASS · 5.49:1 | FAIL · 3.79:1 | 0 | 0 |
| 175 | Light | light | island-expanded | PASS · 5.41:1 | PASS · 5.38:1 | FAIL · 2.79:1 | 0 | 0 |
| 175 | Light | light | clock | PASS · 6.24:1 | PASS · 5.43:1 | FAIL · 4.11:1 | 0 | 0 |
| 175 | Light | light | date | PASS · 6.32:1 | PASS · 6.29:1 | FAIL · 4.13:1 | 0 | 0 |
| 175 | Light | light | calendar | PASS · 5.39:1 | PASS · 5.38:1 | FAIL · 2.79:1 | 0 | 0 |
| 175 | Light | light | battery | PASS · 6.32:1 | PASS · 5.48:1 | FAIL · 4.14:1 | 0 | 0 |
| 175 | Light | light | performance | PASS · 3.91:1 | PASS · 3.91:1 | FAIL · 3.88:1 | 0 | 0 |
| 175 | Light | light | network | PASS · 6.31:1 | PASS · 6.21:1 | FAIL · 4.23:1 | 0 | 0 |
| 175 | Light | light | music | PASS · 10.30:1 | PASS · 10.17:1 | PASS · 7.06:1 | 0 | 0 |
| 175 | Light | light | settings | FAIL · 4.08:1 | FAIL · 4.10:1 | FAIL · 3.06:1 | 0 | 0 |
| 175 | Light | light | search | FAIL · 5.77:1 | FAIL · 5.75:1 | FAIL · 2.93:1 | 0 | 1 |
| 175 | Light | dark | dock | PASS · 5.50:1 | PASS · 5.41:1 | FAIL · 3.77:1 | 0 | 0 |
| 175 | Light | dark | island-compact | PASS · 4.88:1 | PASS · 4.82:1 | FAIL · 3.48:1 | 0 | 0 |
| 175 | Light | dark | island-expanded | PASS · 4.83:1 | PASS · 4.79:1 | FAIL · 3.43:1 | 0 | 0 |
| 175 | Light | dark | clock | PASS · 5.42:1 | PASS · 5.37:1 | FAIL · 3.71:1 | 0 | 0 |
| 175 | Light | dark | date | PASS · 5.61:1 | PASS · 5.57:1 | FAIL · 3.79:1 | 0 | 0 |
| 175 | Light | dark | calendar | PASS · 4.78:1 | PASS · 4.80:1 | FAIL · 2.65:1 | 0 | 0 |
| 175 | Light | dark | battery | PASS · 5.48:1 | PASS · 5.44:1 | FAIL · 3.77:1 | 0 | 0 |
| 175 | Light | dark | performance | PASS · 3.45:1 | PASS · 3.45:1 | FAIL · 3.70:1 | 0 | 0 |
| 175 | Light | dark | network | PASS · 5.47:1 | PASS · 5.40:1 | FAIL · 3.76:1 | 0 | 0 |
| 175 | Light | dark | music | PASS · 8.40:1 | PASS · 8.26:1 | PASS · 6.06:1 | 0 | 0 |
| 175 | Light | dark | settings | FAIL · 4.08:1 | FAIL · 4.08:1 | FAIL · 3.04:1 | 0 | 0 |
| 175 | Light | dark | search | FAIL · 5.20:1 | FAIL · 5.18:1 | FAIL · 3.22:1 | 0 | 1 |
| 175 | Dark | light | dock | PASS · 6.30:1 | PASS · 6.22:1 | FAIL · 4.29:1 | 0 | 0 |
| 175 | Dark | light | island-compact | PASS · 5.78:1 | PASS · 5.71:1 | FAIL · 3.97:1 | 0 | 0 |
| 175 | Dark | light | island-expanded | PASS · 5.45:1 | PASS · 5.45:1 | FAIL · 3.80:1 | 0 | 0 |
| 175 | Dark | light | clock | PASS · 6.37:1 | PASS · 6.20:1 | PASS · 5.19:1 | 0 | 0 |
| 175 | Dark | light | date | PASS · 5.98:1 | PASS · 5.90:1 | FAIL · 4.12:1 | 0 | 0 |
| 175 | Dark | light | calendar | PASS · 5.65:1 | PASS · 5.63:1 | FAIL · 3.90:1 | 0 | 0 |
| 175 | Dark | light | battery | PASS · 5.94:1 | PASS · 5.83:1 | FAIL · 4.25:1 | 0 | 0 |
| 175 | Dark | light | performance | PASS · 5.35:1 | PASS · 5.35:1 | FAIL · 3.92:1 | 0 | 0 |
| 175 | Dark | light | network | PASS · 6.27:1 | PASS · 6.20:1 | FAIL · 4.26:1 | 0 | 0 |
| 175 | Dark | light | music | PASS · 6.89:1 | PASS · 6.71:1 | PASS · 6.91:1 | 0 | 0 |
| 175 | Dark | light | settings | PASS · 4.95:1 | FAIL · 3.94:1 | FAIL · 3.48:1 | 0 | 0 |
| 175 | Dark | light | search | FAIL · 4.83:1 | FAIL · 4.79:1 | FAIL · 4.06:1 | 0 | 1 |
| 175 | Dark | dark | dock | PASS · 7.23:1 | PASS · 7.06:1 | PASS · 6.61:1 | 0 | 0 |
| 175 | Dark | dark | island-compact | PASS · 6.58:1 | PASS · 6.44:1 | PASS · 6.06:1 | 0 | 0 |
| 175 | Dark | dark | island-expanded | PASS · 6.24:1 | PASS · 6.14:1 | PASS · 5.25:1 | 0 | 0 |
| 175 | Dark | dark | clock | PASS · 7.69:1 | PASS · 7.34:1 | PASS · 6.14:1 | 0 | 0 |
| 175 | Dark | dark | date | PASS · 7.23:1 | PASS · 7.06:1 | PASS · 6.63:1 | 0 | 0 |
| 175 | Dark | dark | calendar | PASS · 6.71:1 | PASS · 6.69:1 | PASS · 4.73:1 | 0 | 0 |
| 175 | Dark | dark | battery | PASS · 7.16:1 | PASS · 7.01:1 | PASS · 6.54:1 | 0 | 0 |
| 175 | Dark | dark | performance | PASS · 6.76:1 | PASS · 6.67:1 | PASS · 5.46:1 | 0 | 0 |
| 175 | Dark | dark | network | PASS · 7.49:1 | PASS · 7.34:1 | PASS · 5.99:1 | 0 | 0 |
| 175 | Dark | dark | music | PASS · 8.57:1 | PASS · 8.36:1 | PASS · 8.17:1 | 0 | 0 |
| 175 | Dark | dark | settings | PASS · 4.97:1 | FAIL · 4.30:1 | FAIL · 3.48:1 | 0 | 0 |
| 175 | Dark | dark | search | FAIL · 5.83:1 | FAIL · 5.75:1 | FAIL · 4.76:1 | 0 | 1 |
| app2x-win100 | Light | light | dock | PASS · 6.32:1 | PASS · 6.21:1 | FAIL · 3.09:1 | 0 | 0 |
| app2x-win100 | Light | light | island-compact | PASS · 5.53:1 | PASS · 5.48:1 | FAIL · 3.92:1 | 0 | 0 |
| app2x-win100 | Light | light | island-expanded | PASS · 5.41:1 | PASS · 5.38:1 | FAIL · 3.02:1 | 0 | 0 |
| app2x-win100 | Light | light | clock | PASS · 6.24:1 | PASS · 6.10:1 | FAIL · 3.04:1 | 0 | 0 |
| app2x-win100 | Light | light | date | PASS · 6.29:1 | PASS · 6.23:1 | FAIL · 3.04:1 | 0 | 0 |
| app2x-win100 | Light | light | calendar | PASS · 5.39:1 | PASS · 5.38:1 | FAIL · 3.00:1 | 0 | 0 |
| app2x-win100 | Light | light | battery | PASS · 6.29:1 | PASS · 6.21:1 | FAIL · 3.06:1 | 0 | 0 |
| app2x-win100 | Light | light | performance | PASS · 3.83:1 | PASS · 3.83:1 | FAIL · 3.11:1 | 0 | 0 |
| app2x-win100 | Light | light | network | PASS · 6.27:1 | PASS · 6.18:1 | FAIL · 3.08:1 | 0 | 0 |
| app2x-win100 | Light | light | music | PASS · 10.16:1 | PASS · 10.04:1 | PASS · 7.58:1 | 0 | 0 |
| app2x-win100 | Light | light | settings | FAIL · 4.08:1 | FAIL · 4.10:1 | FAIL · 3.19:1 | 0 | 0 |
| app2x-win100 | Light | light | search | FAIL · 5.76:1 | FAIL · 5.75:1 | FAIL · 2.92:1 | 0 | 1 |
| app2x-win100 | Light | dark | dock | PASS · 5.47:1 | PASS · 5.40:1 | FAIL · 2.87:1 | 0 | 0 |
| app2x-win100 | Light | dark | island-compact | PASS · 4.88:1 | PASS · 4.81:1 | FAIL · 3.60:1 | 0 | 0 |
| app2x-win100 | Light | dark | island-expanded | PASS · 4.83:1 | PASS · 4.79:1 | FAIL · 2.82:1 | 0 | 0 |
| app2x-win100 | Light | dark | clock | PASS · 5.43:1 | PASS · 5.37:1 | FAIL · 2.83:1 | 0 | 0 |
| app2x-win100 | Light | dark | date | PASS · 5.58:1 | PASS · 5.54:1 | FAIL · 2.87:1 | 0 | 0 |
| app2x-win100 | Light | dark | calendar | PASS · 4.78:1 | PASS · 4.81:1 | FAIL · 2.83:1 | 0 | 0 |
| app2x-win100 | Light | dark | battery | PASS · 5.47:1 | PASS · 5.39:1 | FAIL · 2.87:1 | 0 | 0 |
| app2x-win100 | Light | dark | performance | PASS · 3.45:1 | PASS · 3.45:1 | FAIL · 3.05:1 | 0 | 0 |
| app2x-win100 | Light | dark | network | PASS · 5.43:1 | PASS · 5.39:1 | FAIL · 2.84:1 | 0 | 0 |
| app2x-win100 | Light | dark | music | PASS · 8.28:1 | PASS · 8.21:1 | PASS · 6.45:1 | 0 | 0 |
| app2x-win100 | Light | dark | settings | FAIL · 4.08:1 | FAIL · 4.10:1 | FAIL · 3.12:1 | 0 | 0 |
| app2x-win100 | Light | dark | search | FAIL · 5.03:1 | FAIL · 5.03:1 | FAIL · 2.72:1 | 0 | 1 |
| app2x-win100 | Dark | light | dock | PASS · 6.32:1 | PASS · 6.25:1 | FAIL · 4.31:1 | 0 | 0 |
| app2x-win100 | Dark | light | island-compact | PASS · 5.78:1 | PASS · 5.71:1 | FAIL · 4.33:1 | 0 | 0 |
| app2x-win100 | Dark | light | island-expanded | PASS · 5.46:1 | PASS · 5.45:1 | FAIL · 3.80:1 | 0 | 0 |
| app2x-win100 | Dark | light | clock | PASS · 6.32:1 | PASS · 6.20:1 | FAIL · 4.29:1 | 0 | 0 |
| app2x-win100 | Dark | light | date | PASS · 6.02:1 | PASS · 5.93:1 | FAIL · 4.15:1 | 0 | 0 |
| app2x-win100 | Dark | light | calendar | PASS · 5.68:1 | PASS · 5.65:1 | FAIL · 4.01:1 | 0 | 0 |
| app2x-win100 | Dark | light | battery | PASS · 6.01:1 | PASS · 5.92:1 | FAIL · 4.14:1 | 0 | 0 |
| app2x-win100 | Dark | light | performance | PASS · 5.43:1 | PASS · 5.43:1 | FAIL · 3.94:1 | 0 | 0 |
| app2x-win100 | Dark | light | network | PASS · 6.29:1 | PASS · 6.17:1 | FAIL · 4.26:1 | 0 | 0 |
| app2x-win100 | Dark | light | music | PASS · 6.94:1 | PASS · 6.90:1 | PASS · 6.86:1 | 0 | 0 |
| app2x-win100 | Dark | light | settings | PASS · 4.96:1 | FAIL · 4.00:1 | FAIL · 3.79:1 | 0 | 0 |
| app2x-win100 | Dark | light | search | FAIL · 4.74:1 | FAIL · 4.69:1 | FAIL · 3.40:1 | 0 | 1 |
| app2x-win100 | Dark | dark | dock | PASS · 7.29:1 | PASS · 7.19:1 | PASS · 4.81:1 | 0 | 0 |
| app2x-win100 | Dark | dark | island-compact | PASS · 6.58:1 | PASS · 6.44:1 | PASS · 6.31:1 | 0 | 0 |
| app2x-win100 | Dark | dark | island-expanded | PASS · 6.26:1 | PASS · 6.16:1 | PASS · 4.51:1 | 0 | 0 |
| app2x-win100 | Dark | dark | clock | PASS · 7.67:1 | PASS · 7.34:1 | PASS · 5.02:1 | 0 | 0 |
| app2x-win100 | Dark | dark | date | PASS · 7.31:1 | PASS · 7.16:1 | PASS · 4.83:1 | 0 | 0 |
| app2x-win100 | Dark | dark | calendar | PASS · 6.72:1 | PASS · 6.71:1 | PASS · 4.67:1 | 0 | 0 |
| app2x-win100 | Dark | dark | battery | PASS · 7.26:1 | PASS · 7.09:1 | PASS · 4.77:1 | 0 | 0 |
| app2x-win100 | Dark | dark | performance | PASS · 6.76:1 | PASS · 6.73:1 | PASS · 4.60:1 | 0 | 0 |
| app2x-win100 | Dark | dark | network | PASS · 7.57:1 | PASS · 7.37:1 | PASS · 4.95:1 | 0 | 0 |
| app2x-win100 | Dark | dark | music | PASS · 8.70:1 | PASS · 8.66:1 | PASS · 8.30:1 | 0 | 0 |
| app2x-win100 | Dark | dark | settings | PASS · 4.97:1 | FAIL · 4.20:1 | FAIL · 3.77:1 | 0 | 0 |
| app2x-win100 | Dark | dark | search | FAIL · 5.66:1 | FAIL · 5.54:1 | FAIL · 3.89:1 | 0 | 1 |

## Desktop restoration

- Scale verified.
- Wallpaper verified.
- Pointer verified.
- Foreground verified.
