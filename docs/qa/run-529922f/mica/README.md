# Settings Mica retest

Revision `529922ff58f4e4ba050b382b490e35fccf9db098`.
Each active frame verified the Settings foreground HWND. Each inactive frame verified the QA focus window.

| Scale | Fixture | Active RGB | Inactive RGB | Active / inactive HWND verified | Frames |
|---|---|---|---|---|---|
| 100 | light | 31.87, 32.04, 30.10 | 32.00, 32.00, 32.00 | True / True | [Active](100-light-active.png) · [Inactive](100-light-inactive.png) |
| 100 | dark | 32.75, 31.00, 35.80 | 32.00, 32.00, 32.00 | True / True | [Active](100-dark-active.png) · [Inactive](100-dark-inactive.png) |
| 150 | light | 33.00, 32.00, 28.23 | 32.00, 32.00, 32.00 | True / True | [Active](150-light-active.png) · [Inactive](150-light-inactive.png) |
| 150 | dark | 33.88, 30.28, 35.00 | 32.00, 32.00, 32.00 | True / True | [Active](150-dark-active.png) · [Inactive](150-dark-inactive.png) |
| 175 | light | 32.60, 32.00, 28.89 | 32.00, 32.00, 32.00 | True / True | [Active](175-light-active.png) · [Inactive](175-light-inactive.png) |
| 175 | dark | 33.49, 30.99, 35.12 | 32.00, 32.00, 32.00 | True / True | [Active](175-dark-active.png) · [Inactive](175-dark-inactive.png) |
| app2x-win100 | light | 32.06, 32.05, 29.89 | 32.00, 32.00, 32.00 | True / True | [Active](app2x-win100-light-active.png) · [Inactive](app2x-win100-light-inactive.png) |
| app2x-win100 | dark | 33.03, 30.94, 35.79 | 32.00, 32.00, 32.00 | True / True | [Active](app2x-win100-dark-active.png) · [Inactive](app2x-win100-dark-inactive.png) |

| Scale | Active backdrop types | Max active shift | Max inactive shift | Status |
|---|---|---:|---:|---|
| 100 | [2, 2] | 5.70 | 0.00 | PASS |
| 150 | [2, 2] | 6.77 | 0.00 | PASS |
| 175 | [2, 2] | 6.23 | 0.00 | PASS |
| app2x-win100 | [2, 2] | 5.90 | 0.00 | PASS |

Display restored and verified **True**.

[Raw readings](mica.json)
