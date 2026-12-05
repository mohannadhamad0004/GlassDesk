# QA-T taskbar recovery and C13

Tested on Windows at integration commit `2b91d808dbb7d27119a711a79ed056a3564efd40`. Times below are Asia/Hebron (UTC+02:00).

## Host taskbar recovery

| Explorer reading | Before recovery | After recovery and C13 |
| --- | --- | --- |
| `Shell_TrayWnd` visible (`IsWindowVisible`) | `false` | `true` |
| `SHAppBarMessage(ABM_GETSTATE)` | `1` | `1` |
| Auto-hide | Enabled | Enabled, matching the journal |
| Host journal | Present | Absent |

The journal at `%LOCALAPPDATA%\GlassDesk\taskbar-v09-recovery.json` contained `{"state": 1, "bars": {"Shell_TrayWnd": true}, "hide": true}`. `Restore-GlassDesk-Taskbar.cmd` exited 0, replayed and removed the journal, and reset the app's saved taskbar mode to Windows Default. The taskbar can now reveal normally with Windows auto-hide. Windows display scale was 100% (96 DPI), and the original Spotlight image and Spotlight mode (`BackgroundType = 3`) were verified before and after the probes.

## Journal origin

On December 4, PID `26964` started as `v11.py` through `py -3 src\v11.py` at 12:55:28. Its real-profile render log recorded the overlay startup at 12:55:29.358–.359, and the journal was written at 12:55:29.521. The v3 session began at 13:06:47, and QA-R recorded the journal as already present before attempting its probe. The isolated C13 probe uses a separate `%LOCALAPPDATA%` directory.

This points to Mohannad's still-running GlassDesk instance entering GlassDesk Only mode, which intentionally hides the Explorer window. The app remained alive when QA-T restored the journal, so process-exit cleanup had not occurred. The evidence does not establish any watchdog crash or forced termination. PID `26964` stayed running throughout this task.

## C13 result

| Probe | Result | Evidence |
| --- | --- | --- |
| Safe mode | Pass | 2/2 solid overlays, 13 safe-mode renderer records, Settings opened, temporary profile retained |
| Taskbar restore | Pass with alternate key | Two hides staged and recovered, once through the recovery hotkey handler and once with `Restore-GlassDesk-Taskbar.cmd`. Each restored `[1, {"Shell_TrayWnd": true}]`, cleared the isolated journal, and saved Windows Default. |
| Reset appearance | Pass | 12/12 defaults restored, 3/3 QML actions reached, unrelated clock preference retained, Settings stayed visible |

Windows rejected Ctrl+Alt+Shift+G registration with error 1409 because the running user instance held it. For the isolated probe, a temporary Python startup hook changed only the recovery hotkey registration to Ctrl+Alt+Shift+F10. The test sent that chord and exercised the original handler. The [registration log](logs/recovery-taskbar.txt) and [probe readings](summary.json) capture the result. Default-key delivery to the isolated instance was unavailable on this desktop.

The QA harness now replays a pending probe journal in `finally` before querying Explorer. Previously, an early state-read failure could skip recovery. The regression test simulates an overlay startup failure after a journal is written and verifies that the journal is replayed even when Explorer state cannot be read until recovery completes.
