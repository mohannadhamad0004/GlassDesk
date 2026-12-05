# Search EDIT placeholder · whitespace-pair retest

Product `68ee7c8945a74df0ce3584b1ea2f1ae3d66ceac4`. The stimulus inserts one space into the isolated native EDIT and then clears it. Each strip shows empty, one-space and cleared frames from left to right. The V16 measurement starts one em after the text origin to exclude the caret. The cleared frame is also scored against the one-space frame.

| Scale | Mode | Fixture | Empty V16 | Cleared V16 | Other V16 min | Cell | Crop |
|---|---|---|---|---|---:|---|---|
| 100 | Light | light | fewer than three changed pixels | fewer than three changed pixels | 5.95:1 | FAIL | [Three frames](100-light-mode-light-search-prompt-crop.png) |
| 100 | Dark | light | fewer than three changed pixels | fewer than three changed pixels | 4.72:1 | FAIL | [Three frames](100-light-mode-dark-search-prompt-crop.png) |
| 100 | Light | dark | fewer than three changed pixels | fewer than three changed pixels | 5.25:1 | FAIL | [Three frames](100-dark-mode-light-search-prompt-crop.png) |
| 100 | Dark | dark | fewer than three changed pixels | fewer than three changed pixels | 5.55:1 | FAIL | [Three frames](100-dark-mode-dark-search-prompt-crop.png) |
| 150 | Light | light | fewer than three changed pixels | fewer than three changed pixels | 5.84:1 | FAIL | [Three frames](150-light-mode-light-search-prompt-crop.png) |
| 150 | Dark | light | fewer than three changed pixels | fewer than three changed pixels | 4.81:1 | FAIL | [Three frames](150-light-mode-dark-search-prompt-crop.png) |
| 150 | Light | dark | fewer than three changed pixels | fewer than three changed pixels | 5.20:1 | FAIL | [Three frames](150-dark-mode-light-search-prompt-crop.png) |
| 150 | Dark | dark | fewer than three changed pixels | fewer than three changed pixels | 5.79:1 | FAIL | [Three frames](150-dark-mode-dark-search-prompt-crop.png) |
| 175 | Light | light | fewer than three changed pixels | fewer than three changed pixels | 5.77:1 | FAIL | [Three frames](175-light-mode-light-search-prompt-crop.png) |
| 175 | Dark | light | fewer than three changed pixels | fewer than three changed pixels | 4.83:1 | FAIL | [Three frames](175-light-mode-dark-search-prompt-crop.png) |
| 175 | Light | dark | fewer than three changed pixels | fewer than three changed pixels | 5.07:1 | FAIL | [Three frames](175-dark-mode-light-search-prompt-crop.png) |
| 175 | Dark | dark | fewer than three changed pixels | fewer than three changed pixels | 5.83:1 | FAIL | [Three frames](175-dark-mode-dark-search-prompt-crop.png) |
| app2x-win100 | Light | light | fewer than three changed pixels | fewer than three changed pixels | 5.76:1 | FAIL | [Three frames](app2x-win100-light-mode-light-search-prompt-crop.png) |
| app2x-win100 | Dark | light | fewer than three changed pixels | fewer than three changed pixels | 4.74:1 | FAIL | [Three frames](app2x-win100-light-mode-dark-search-prompt-crop.png) |
| app2x-win100 | Light | dark | fewer than three changed pixels | fewer than three changed pixels | 5.03:1 | FAIL | [Three frames](app2x-win100-dark-mode-light-search-prompt-crop.png) |
| app2x-win100 | Dark | dark | fewer than three changed pixels | fewer than three changed pixels | 5.66:1 | FAIL | [Three frames](app2x-win100-dark-mode-dark-search-prompt-crop.png) |

**0/16 Search cells passed.** 0/16 initial placeholders yielded a V16 ratio. Combined with the 176 passing non-Search cells, C1 is **176/192**.

[Raw Search readings](contrast.json.gz) · [Original full matrix](../contrast/summary.md)
