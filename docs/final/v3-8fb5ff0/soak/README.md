# QA-D visible 30-minute soak

Product pin `8fb5ff028ce65f62c61cf4a91461c75f3d5313af`. The run lasted **1800.000522300019 s** and recorded 181 samples at 10-second intervals. App exit 0, clean exit True, orphan windows 0. Every workload type had a successful observation. The action log retains 1 failed observations.

**Harness PASS** under its sustained-growth rule. **RSS slope PASS** under the QA-F2b task's 0.5 MiB/min overall and both-half bounds. The median working set from minute 2 through stop was **177.4296875 MiB** (172.8671875–178.578125 MiB) against the 181 MiB reference for C12's separate idle test.

| Resource | First | Last | Overall/min | First half/min | Second half/min | Harness leak |
|---|---:|---:|---:|---:|---:|---|
| rss_mib | 158.87109375 | 174.37890625 | 0.1124135314447078 | 0.364071506473823 | 0.028305380132665484 | False |
| gdi | 105 | 114 | 0.006423423331721376 | 0.028953715213974027 | -0.013581879775527111 | False |
| user | 52 | 61 | 0.05443507167715842 | 0.08246540323927948 | 0.04099271793690843 | False |
| threads | 30 | 25 | -0.09558617397156102 | -0.2023888750999262 | -0.040103726428817786 | False |
| windows | 20 | 25 | 0.011875418217872554 | 0.046153858156278725 | 4.774389714927362e-16 | False |

[Samples](samples.jsonl) · [Actions](actions.jsonl) · [Harness result](soak.json) · [Slope and steady working-set calculations](slope-and-working-set.json)
