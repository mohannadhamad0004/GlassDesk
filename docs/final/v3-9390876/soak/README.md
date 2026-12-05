# QA-D visible 30-minute soak

QA merge commit (product pin 9390876) `3c98c4ad16d51f322e88e28d39483ac3a16e4b67`. The run lasted **1800.000515099964 s** and recorded 181 samples at 10-second intervals. App exit 0, clean exit True, orphan windows 0. Every workload type had a successful observation. The action log retains 2 failed observations.

**Harness PASS** under its sustained-growth rule. **RSS slope PASS** under the QA-F2b task's 0.5 MiB/min overall and both-half bounds. The median working set from minute 2 through stop was **176.0625 MiB** (171.70703125–177.984375 MiB) against the 181 MiB reference for C12's separate idle test.

| Resource | First | Last | Overall/min | First half/min | Second half/min | Harness leak |
|---|---:|---:|---:|---:|---:|---|
| rss_mib | 158.38671875 | 174.16796875 | 0.0710599448826468 | 0.39928075803569335 | -0.011820671262003122 | False |
| gdi | 105 | 114 | 0.0034484798438185883 | 0.05513616978872664 | 0.0018273356128341754 | False |
| user | 52 | 61 | 0.04661526446216076 | 0.15164837012433607 | -0.0010865660263014824 | False |
| threads | 30 | 25 | -0.0848035943813999 | -0.21213569099237395 | -2.267009393213556e-09 | False |
| windows | 20 | 25 | 0.01187541975169917 | 0.046153863014274946 | 2.1325976710125713e-17 | False |

[Samples](samples.jsonl) · [Actions](actions.jsonl) · [Harness result](soak.json) · [Slope and steady working-set calculations](slope-and-working-set.json)
