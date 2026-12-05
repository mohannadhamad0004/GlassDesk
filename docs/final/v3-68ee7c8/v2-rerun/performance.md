# v3 performance

Product `68ee7c8945a74df0ce3584b1ea2f1ae3d66ceac4`. **PASS**.

| Metric | Measurement | Gate |
|---|---:|---:|
| Idle CPU | 0.219% | < 1% |
| Idle working set | 165.18 MiB | ≤ 181 MiB |
| Warm open median | 297.2 ms | < 300 ms |

Idle CPU uses 16 logical CPUs, 6 s settling and 20.0 s sampling with windows job accounting. Warm opens target the isolated Recovery window's WM_HOTKEY handler so PID 26964 retains the user shortcut.

| PID | Entry point | Working set |
|---:|---|---:|
| 31292 | v11.py | 157.15 MiB |
| 1656 | conhost.exe | 8.04 MiB |

Ten warm-open samples in ms: 318.3, 389.1, 268.2, 260.9, 262.3, 300.2, 297.8, 296.6, 268.4, 323.4.

[Raw measurements](summary.json) · [Launch log](logs/performance.txt)
