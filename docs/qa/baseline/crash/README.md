# BUG-1 crash evidence

Both runs used Python 3.14.7 on Windows. The harness launched `src/v11.py` with an isolated settings profile and showed the dock, island and all seven widgets during the soak. Both processes exited with `0xC0000409` and reported a fatal `PyEval_RestoreThread` error.

| Tested commit | Last resource sample | Full stderr and fatal stack |
|---|---:|---|
| `34b82800cb7bcf2803db454ba33f37bbf8f5d153` | 40 s | [34b8280-stderr.txt](34b8280-stderr.txt) |
| `0cf10e7aafd9875a47fe10d86f641934db806207` | 1310 s | [0cf10e7-stderr.txt](0cf10e7-stderr.txt) |

From the QA branch, point the harness at a separate checkout pinned to the commit under test. Use a fresh output directory for each run.

```powershell
python -B tools/qa/run.py --worktree <pinned-checkout> --out <fresh-directory> --soak 30
```

The harness originally wrote each stack to `logs/soak.txt` in the corresponding run directory. Both files here preserve the complete stderr output.
