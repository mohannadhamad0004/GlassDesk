# SRCH-M Search working-set readback

The baseline kept the Windows Index PowerShell helper alive after Search closed. At 60 seconds, the helper and its conhost accounted for 95.7 MiB of the process tree with the pinned WinRT dependencies. The fix retains the helper for one second after a reply so nearby queries reuse the same connection. When that interval expires, closing stdin lets the script dispose its connection and exit. An eight-second deadline stops an unresponsive query. The helper still launches with `CREATE_NO_WINDOW`.

## Private-desktop measurements

In separate disposable Python processes on the same Windows host, run `desktop_core.Desktop` with the v0.9 settings used by the v3 entry point and a temporary QA profile. Attach the GUI thread to a private desktop before creating Tk, leave the desktop inactive, and disable tray and global-hotkey registration in the probe. Allow six seconds for startup, open Search, and type `desk`, `desktop`, `document`, `picture`, and `desk` into the native edit control with `WM_CHAR`. Wait for each index reply before typing the next query. Sample 1.5 seconds after the last reply, hide Search, and sample again 60 seconds later. Read the root and its observed descendants with `psutil.Process.memory_info().rss`.

### Python 3.14 with QA's pinned WinRT dependencies

| Build | Sample | Python (MiB) | PowerShell (MiB) | conhost (MiB) | Tree (MiB) |
|---|---|---:|---:|---:|---:|
| Baseline `6297cd7` | Before Search | 162.855 | absent | absent | 162.855 |
| Baseline `6297cd7` | Search open | 180.445 | 88.465 | 8.094 | 277.004 |
| Baseline `6297cd7` | 60 s after close | 180.531 | 87.660 | 8.074 | 276.265 |
| Fixed | Before Search | 162.570 | absent | absent | 162.570 |
| Fixed | Search open | 180.820 | absent | absent | 180.820 |
| Fixed | 60 s after close | 180.371 | absent | absent | 180.371 |

The fixed tree used **95.894 MiB less** at 60 seconds and passed the **181 MiB** target. Both runs retained 46 cached Search icons and 24 items in the final index reply.

### Initial pair without the WinRT notification projection

| Build | Sample | Python (MiB) | PowerShell (MiB) | conhost (MiB) | Tree (MiB) |
|---|---|---:|---:|---:|---:|
| Baseline `3a9bbdb` | Before Search | 158.301 | absent | absent | 158.301 |
| Baseline `3a9bbdb` | Search open | 179.082 | 88.539 | 8.086 | 275.707 |
| Baseline `3a9bbdb` | 60 s after close | 179.195 | 87.734 | 8.066 | 274.995 |
| Fixed | Before Search | 157.301 | absent | absent | 157.301 |
| Fixed | Search open | 174.820 | absent | absent | 174.820 |
| Fixed | 60 s after close | 174.258 | absent | absent | 174.258 |

### Query timings

| Query, input to indexed results | Baseline, pinned (ms) | Fixed, pinned (ms) | Baseline, initial (ms) | Fixed, initial (ms) |
|---|---:|---:|---:|---:|
| `desk` (first) | 852 | 821 | 846 | 737 |
| `desktop` | 383 | 442 | 405 | 407 |
| `document` | 429 | 437 | 457 | 430 |
| `picture` | 299 | 296 | 318 | 308 |
| `desk` (repeat) | 400 | 435 | 408 | 412 |

The ordered file names matched across all five queries in each pair. Warm-query medians including the panel's debounce and UI delivery were 392 → 436 ms with the pinned dependencies and 407 → 410 ms in the initial pair. A query after the idle window starts a fresh helper and pays its startup cost again.

A separate private-desktop probe timed `Index.query` directly. Across four passes per build over the same queries, alternating which build ran first, the first-query median was 483.8 → 483.4 ms and the 16 warm queries per build had medians of 157.8 → 161.2 ms. All 20 before/after comparisons returned the same ordered file names and paths.

The regression test runs the actual Windows helper, checks the launch flag, waits for a clean idle exit, and verifies that a later query starts a new helper. The packaged build still needs the QA lane's console-window check during a Search query. Windows may run a transient headless conhost while PowerShell is active.
