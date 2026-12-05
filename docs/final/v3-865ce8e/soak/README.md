# Final-head visible soak

Product 865ce8ea161422f4776a8d8583c2a3924ab5ff8b. The isolated GlassDesk completed 1,800.0 seconds with 181 samples, exit 0 and zero orphan windows. Every workload action succeeded between 29 and 180 times. Six individual observations missed after earlier successes. The Windows reply file was temporarily locked during one toggle observation. The remaining misses were one dock hover, three media seeks and one widget drag. The display restoration check passed.

| Resource | First reading | Last reading | Overall slope/min | First half/min | Second half/min | Harness leak |
|---|---:|---:|---:|---:|---:|---|
| Working set (MiB) | 158.76 | 277.66 | +0.296 | +1.099 | +0.039 | No |
| GDI objects | 105 | 123 | +0.023 | +0.067 | +0.029 | No |
| USER objects | 50 | 65 | +0.009 | +0.122 | +0.005 | No |
| Threads | 28 | 37 | −0.185 | −0.427 | −0.001 | No |
| Windows | 20 | 25 | +0.012 | +0.046 | +0.000 | No |

The RSS gate flags sustained growth when the whole-run slope exceeds 0.5 MiB/min and both half-run slopes exceed 0.25 MiB/min. The working set rose from 158.76 to 266.33 MiB during the first interaction interval, which included opening Search. A process readback found the app's PowerShell Search indexer and its console processes in the tree. The median from minute 2 to the end was **276.69 MiB**, with a range of 268.25–277.90 MiB. That median exceeds the 181 MiB C12 reference. C12 uses the separate idle run.

The first attempt ended early after the notification projection import failed. The 30-minute run used the pinned WinRT dependencies from the product requirements and exercised the badge path.

[Samples](samples.jsonl) · [Actions](actions.jsonl) · [Harness verdict](soak.json) · [Whole and half-run slope calculations](slope-and-working-set.json)
