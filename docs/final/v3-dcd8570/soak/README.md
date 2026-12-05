# QA-F visible 30-minute soak

**PASS.** Product commit `dcd85702550cdccc541e6945c8ad8445afb90d09`. The visible workload ran for **1800.000223900075 s** and recorded **181 samples**. Desktop pointer input used SendInput. The established workload used targeted messages for hotkeys, Search text and its context menu, and exercised the v3 panels, stack, badge, and Qt Settings in the isolated QA profile.

App exit **0**, clean exit **True**, orphan windows **0**, action failures **2**. The steady RSS median from minute 2 was **175.4765625 MiB** (171.51171875–176.84375 MiB), against the 181 MiB reference for the separate C12 idle test.

The stack fan had no visible tiles at workload cycles **70** and **142**. The other 28 stack observations succeeded, along with all other workload actions. The existing soak gate requires a successful observation of each v3 workload type.

The whole-run RSS slope and both half-run slopes each use the unchanged 0.5 MiB/min ceiling. The other resource trends retain the harness's existing sustained-growth checks.

| Resource | First sample | Last sample | Overall/min | First half/min | Second half/min | Harness leak |
|---|---:|---:|---:|---:|---:|---|
| rss_mib | 158.359375 | 175.328125 | 0.061225083409054526 | 0.37909321861791484 | -0.037540132434850555 | False |
| gdi | 105 | 114 | 0.007054845485395259 | 0.010511346596241969 | -0.016051307456048085 | False |
| user | 52 | 60 | 0.014510361764268623 | 0.061060724476460444 | 0.00019758100798642102 | False |
| threads | 30 | 25 | -0.09409264414759502 | -0.18576203616185677 | -8.412430681518361e-17 | False |
| windows | 20 | 25 | 0.011875419328092504 | 0.046153854587807054 | -8.412430681518361e-17 | False |

[Raw result](soak.json) · [Measurements](samples.jsonl) · [Actions](actions.jsonl) · [Slope and steady working set](slope-and-working-set.json)
