# LEAK-1 private-desktop reproduction (WIP)

Base b709663, whose product source matches the pinned 68ee7c8 soak.
QA reported 158.81 to 346.70 MiB RSS over 30 minutes, with a +1.777 MiB/min slope.

Stopped on request before the feature-disable matrix completed. The isolated test
process used a private Windows desktop, a temporary profile, and application-owned
messages and callbacks roughly every 1.6 seconds. The workload included dock,
calendar, and music hover, fixture media seek, search, overlay toggle, clock drag,
and calls into the toggles, level, shelf, stack, and badge paths. The full run
did not exercise the Settings child GUI and did not verify success of every input.

| Run | Interval | Process RSS (MiB) | Process private bytes (MiB) |
| --- | --- | --- | --- |
| Raw composition with notification access active | 5.0–85.4 s, 53 cycles at end | 197.55 → 271.91 | 625.27 → 698.99 |
| Composition with tracemalloc | 26.0–60.0 s, about 21 additional cycles | 223.54 → 251.05 | 649.77 → 678.30 |

Raw samples count only the GlassDesk process in the table. A QA-catalog PowerShell
child and its console host were observed separately. The raw composition and
traced runs were separate processes with their own warm-up and sampling behavior.

Traced live allocations rose from 13.82 to 14.62 MiB between the snapshot points.
The largest positive Python traceback ended at the ctypes WinFunctionType class
definition (+195,356 bytes). Another ended at the local SizeF ctypes structure in
_ContentTexture.resize (+146,145 bytes). The same local structure appeared in
separate island setup (+23,526 bytes) and stack tile setup (+20,912 bytes)
tracebacks. These are leads. The samples neither attribute the bulk of the private
bytes to Python allocations nor isolate the native allocation responsible.

The stack-only probe reached 19 counted stack cycles at 30.1 s, with one sample at
186.15 MiB RSS and 616.93 MiB private bytes. The one-feature-at-a-time bisect,
root cause, fix, regression test, full suite, post-warm-up slope and steady RAM
gates are unfinished. No production files changed.

Test process trees were stopped. The user's GlassDesk PID 26964 was still running.
Read-only checks found 100% scale, the requested Spotlight wallpaper, visible
Explorer taskbar with auto-hide enabled, volume 78% and unmuted, brightness 76%.
The harness did not change these values or the system toggles.
