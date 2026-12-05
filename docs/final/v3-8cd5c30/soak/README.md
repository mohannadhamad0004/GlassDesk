# QA-D visible 30-minute soak

QA merge commit (product pin 8cd5c30) `8cd5c30435218575107f80f6747b9c5444731854`. The run lasted **1800.000659299898 s** and recorded 181 samples at 10-second intervals. App exit 0, clean exit True, orphan windows 0. Every workload type had a successful observation. The action log retains 0 failed observations.

**Harness PASS** under its sustained-growth rule. **RSS slope PASS** under the QA-F2b task's 0.5 MiB/min overall and both-half bounds. The median working set from minute 2 through stop was **176.703125 MiB** (172.9765625–178.734375 MiB) against the 181 MiB reference for C12's separate idle test.

| Resource | First | Last | Overall/min | First half/min | Second half/min | Harness leak |
|---|---:|---:|---:|---:|---:|---|
| rss_mib | 159.15234375 | 177.32421875 | 0.04346507999901032 | 0.3856437145506677 | -0.006299188835795461 | False |
| gdi | 105 | 114 | 0.011802561731783496 | 0.030100344718362447 | 0.006469922191695856 | False |
| user | 52 | 60 | 0.014971771555053527 | 0.06765410532228824 | 0.0014816643093832692 | False |
| threads | 30 | 25 | -0.08549571568270346 | -0.2043955861228937 | -0.02252129600944442 | False |
| windows | 20 | 25 | 0.01187541913485756 | 0.046153858460453646 | 5.605355036999853e-16 | False |

[Samples](samples.jsonl) · [Actions](actions.jsonl) · [Harness result](soak.json) · [Slope and steady working-set calculations](slope-and-working-set.json)
