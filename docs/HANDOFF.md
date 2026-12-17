# GlassDesk handoff

## Local integration checkpoint (5 December 2026)

The local branch `test/all` is checked out in `test-all` under the workspace root. Its Git repository is `task-checkout`. Both repositories' `main` refs are at `3911bce`. The tested code and tests are at `c2c0280`. The next commit on `test/all` records this handoff.

| Checkout | Revision | Verification | Result |
|---|---|---|---|
| `main` | `3911bce` | Full suite, 435 tests | 13 baseline failures |
| `agent/FIX-OSD` | `12fa679` | Full suite, 438 tests | Same 13 failures |
| `agent/FIX-EDGE` | `8553778` | Full suite, 439 tests | Same 13 failures |
| `agent/WIFI-1` | `4125d3c` | Portable-build module, 8 tests | All passed, including launch from the extracted archive |
| `test/all` | `c2c0280` | Full suite, 463 tests | Same 13 failures. All 28 additional tests passed. |

The failure IDs and subtests matched across all four full suites. Twelve failure entries reported WinError 5 when creating a private Windows desktop. The Windows Search indexer returned `(False, [])` for the punctuation-only query where the test expects `(True, [])`. The Wi-Fi portable rerun built and extracted the ZIP, loaded bundled Qt and WinRT, and completed cleanup. Live hardware and native desktop acceptance remain open.

The merge order was FLAW-2, FIX-EDGE, DOCK-TXT, FLAW-1, FIX-OSD, ISL-H, TOG-1, PWR-1, STACK-UI, FIX-ARC, BT-1, WIFI-1. The Settings conflict retained the volume-key and brightness-slider controls alongside the edge trigger and hide delay. The offscreen Settings test saves and reloads all four. `12fa679` fixes the missing descriptions on FIX-OSD. On `test/all`, the dock test now checks that Badges and Power both register after a failed Stacks import, and the Island style test scrolls its selector into view before clicking both choices.

From the workspace root, launch the combined app with `py -3 .\test-all\src\v11.py`. Run the full suite from that worktree with the following commands.

```powershell
Set-Location .\test-all
py -3 -m unittest discover -s tests -v
```

The comparison used Windows x64 CPython 3.14, PySide6 6.10.3 from the Python user site, and offscreen Qt with the software backend. Each portable build used a writable workspace temp directory. The older entries below describe earlier revisions.

## Earlier checkpoint — stopped on WIFI-1

Resume in `C:\Users\mohan\Downloads\GlassDesk-v0.7\task-work`, a clean working tree on `agent/WIFI-1` at `c3b6536`. All seven continuation branch tips are in the local repository `task-checkout`, which borrows objects from the original repository. Keep both repositories. The original Git metadata was read-only, so its branch refs retain their earlier tips. Both main branches remain at `3911bce`. No push or merge occurred. The original TOG-1 edits were preserved first as `89decdf WIP: TOG-1`.

| Task | Status | Branch | Last commit | Manual check |
|---|---|---|---|---|
| A · Regression comparison | Done previously | `main` | `3911bce` | Prior comparison recorded below. |
| DOCK-TXT | Prior implementation, outside continuation | `agent/DOCK-TXT` | `25f611b` | Compare the dock clock against the native clock at each display scale. |
| FLAW-1 | Prior implementation, outside continuation | `agent/FLAW-1` | `5953085` | Check the volume and brightness flyouts with real keys. |
| B · FLAW-2 | Partial, placement implemented | `agent/FLAW-2` | `95ed430` | At 100%, 150% and 175%, switch between a visible taskbar, auto-hide and GlassDesk Only. Compare top/bottom card insets and reveal at the usable edge. |
| 4 · ISL-H | Partial, browser PDF detection limited by window metadata | `agent/ISL-H` | `440bfc9` | Hover and drag a file at the edge. Test volume, notifications, city and hide delay, then ordinary tabs, YouTube, fullscreen video and custom-titled PDFs. |
| 5 · TOG-1 | Partial, laptop timing pending | `agent/TOG-1` | `00a817e` | Time direct changes at ≤1 s and external updates at ≤2 s. Verify both system theme values and the exact Windows Settings destinations. |
| 6 · PWR-1 | Partial, implementation and three targeted tests complete | `agent/PWR-1` | `7da7ee6` | Enable Power and cancel Restart and Shut down with an unsaved document. In a disposable session, verify all five actions and Windows unsaved-work prompts. |
| 7 · STACK-UI | Partial, implementation and nine targeted tests complete | `agent/STACK-UI` | `be1f59f` | Try arc, V and grid. Check icons, labels, paging, launch, Esc, outside click and 150 ms motion at default speed. |
| 8 · BT-1 | Partial, real audio control unverified | `agent/BT-1` | `e9fa4fa` | Connect and disconnect headphones. Check both popups, available battery and Pair new device. A live probe found the headset and two matching endpoints, but Windows could not open their control interface. |
| 9 · WIFI-1 | Partial, navigation only | `agent/WIFI-1` | `c3b6536` | After implementation, switch between two known networks and verify Windows handles a new network's password. |

**WIFI-1 exact next step.** From `task-work` on `agent/WIFI-1`, create `src/island_panels/wifi.py` with a discoverable `create(host)` panel and a `quick_link` label of `Wi-Fi networks`. The WIP implements only generic panel-link rendering in `src/island_panels/toggles.py`. The panel, off-UI-thread WinRT scan, signal display, saved-profile connection, netsh fallback and Windows password-entry handoff are outstanding. Add the required projection to requirements and regression tests, run full discovery, then verify a real network switch.

**Verification at stop.** FLAW-2 ran 430 tests with 13 failures and one error. ISL-H ran 433 with 13 failures and one error, including private-desktop access failures, a search-indexer assertion and a portable-build cleanup error (WinError 145). The previous baseline includes the pin-manager timeout and five native title-bar assertions detailed below. Nine TOG-1 tests and the two new BT-1 tests plus seven existing toggle tests passed. TOG-1 full discovery and the concurrent baseline comparison were stopped. Full suites for PWR-1, STACK-UI, BT-1 and WIFI-1 are outstanding.

The checkpoint above supersedes the branch locations, statuses and next steps in the older notes below.

The primary checkout at `C:\Users\mohan\Downloads\GlassDesk-v0.7` is on `main`. The Orchestrator worker checkout at `C:\Users\mohan\.ao\data\worktrees\glassdesk-v0.7\glassdesk-v0.7-128` holds `agent/FLAW-2` and is clean. Open the worker checkout in VS Code to continue that branch.

The user authorized edits to the source, Settings UI, and regression tests required by each task, including continuation of the existing TOG-1 edits. Keep each task on its own local `agent/<task-id>` branch based on `main`. Return to the `main` baseline between tasks without merging and keep all commits local. Read `AGENTS.md`, `docs/BACKLOG.md`, and the relevant parts of `DESIGN.md`. Search before reading source, skip `docs/qa` and `docs/evidence`, keep changes scoped, add a regression test per implementation task, and run full discovery. The user requested about one hour per task. The earlier DOCK-TXT and FLAW-1 implementation work is outside this continuation.

## Task status and manual checks

| Task | Status | Branch | Last commit | Manual check |
|---|---|---|---|---|
| A · Compare regressions | Done | `main`, `agent/FLAW-2`, `agent/DOCK-TXT` | `3911bce`, `941b2c8` (A baseline), `25f611b` | Open dock pin review, switch to the pin manager, and confirm the dialog swaps. Maximize native Settings at 100%, 150%, 175%, and 200%, including inherited screen scaling at 175%. Check that the caption buttons hit correctly and the window fills the work area. |
| B · Taskbar-aware placement | Partial | `agent/FLAW-2` | `d15f0ca` | At 100%, 150%, and 175%, position the dock at Bottom. With Windows Default and a visible taskbar, the dock and hover strip should sit above it. With GlassDesk Only and taskbar auto-hide, they should use the physical edge. Compare bottom and top insets and switch modes while GlassDesk runs. |
| 4 · ISL-H | Partial | `agent/ISL-H` | `95de663` | Set a city and hide delay in Settings. Hover the island edge and check the Wi-Fi, Bluetooth, Dark/Light controls and temperature in °C. Move away and time the hide. Try volume keys and notification reveals. Test fullscreen video, YouTube, browser and standalone PDFs, and a normal browser tab. |
| 5 · TOG-1 | Partial | `agent/TOG-1` | `3911bce` + uncommitted prior-worker edits | On a laptop, time each direct control (≤1 s) and changes from Windows (reflected within 2 s). Verify Dark/Light changes both app and system modes. For restricted Wi-Fi, Bluetooth, Night light or Do Not Disturb, verify the exact Settings destination and the explanation. |
| 6 · PWR-1 | Not started | `agent/PWR-1` (planned) | — | Enable the power button, open the glass menu, and verify Lock, Sleep, Restart, Shut down, and Sign out. Cancel Restart and Shut down with an unsaved document open. Verify Windows can prompt for unsaved work. |
| 7 · STACK-UI | Not started | `agent/STACK-UI` (planned) | — | Select arc, V, and grid. Check crisp logos and labels, click an app to launch, close with Esc and outside click, and time opening and closing against 120–180 ms. |
| 8 · BT-1 | Not started | `agent/BT-1` (planned) | — | Connect and disconnect paired headphones from the island. Check both popups, battery if the device exposes it, and the Pair new device link. |
| 9 · WIFI-1 | Not started | `agent/WIFI-1` (planned) | — | Check nearby networks and signal strength, switch between two saved networks, and verify Windows handles the password for a new secured network. |

## In progress · B

`d15f0ca4502acace5ac08181b2e8aaa81ae6f418` uses the selected monitor's work area when its Explorer taskbar is visible and reserves space. It uses the physical monitor edge when the taskbar is hidden or Windows auto-hide is active. The placement updates after taskbar-mode changes and watchdog activation. The dock card, reveal strip, and prepared hotkey placement share the resulting bounds. All eight tests in `tests/test_dock.py` passed, including the placement regression for 100%, 150%, and 175%.

The unconditional physical bounds in `941b2c8` produced a 36 px overlap in a probe with a 48 px visible taskbar. The fix touches `src/desktop_core.py`, `src/desktop_settings.py`, `src/desktop_taskbar.py`, `src/v09_taskbar.py`, and `tests/test_dock.py`. Live mode transitions and the visual acceptance check remain.

**Exact next step.** Open the clean `agent/FLAW-2` checkout and perform the B manual check at the three scale factors. If placement stays correct in all three modes, mark B done and continue on `agent/ISL-H`. A Git archive alone cannot reproduce portable-build tests because the packager calls `git rev-parse HEAD` and `git ls-files`. Use a real checkout or temporary local clone.

## Full-suite verification

| Branch or work | Revision | Tests | Result |
|---|---|---:|---|
| `main` | `3911bce` | 435 | Six baseline assertion failures |
| `agent/FLAW-2` before B fix | `941b2c8` | 436 | Same six assertions |
| `agent/FLAW-2` with B fix | `d15f0ca` | 436 | Same six assertions. The new placement regression passed. |
| `agent/DOCK-TXT` | `25f611b` | 436 | Same six assertions |
| `agent/ISL-H` | `95de663` | 438 | Same six assertions |
| `agent/TOG-1` | Temporary verification copy with prior-worker edits on `3911bce` | 436 | Same six assertions. The external radio state polling regression passed. |
| PWR-1, STACK-UI, BT-1, WIFI-1 | Branches pending | — | No implementation suites run |

The six assertions shared with `main` are one pin manager timeout (`test_cold_settings_review_and_warm_pin_manager_offscreen`) and five native title-bar mismatches. `test_native_caption_hit_rects_and_actions_at_each_scale` failed at 100%, 150%, 175%, and 200%. `test_native_caption_ignores_inherited_screen_scale` failed at 175%. The same rectangle mismatches reproduced with the same values on both dock branches. Portable-build tests passed separately in Git-backed checkouts when the initial archive-based runs lacked Git metadata.

**WinError 5 from the sandbox.** `test_private_dock_transmission_and_contrast` and `test_private_material_and_stationary_radius` failed to create a private desktop. The sandbox also blocked private-desktop creation for the five caption checks. The disposable Windows desktop runs reached the actual caption assertions and passed both composition tests. Treat sandbox access errors separately from product failures.

The `d15f0ca` log is at `C:\Users\mohan\AppData\Local\Temp\gd128-verify-0f3a86be-a2e1-444d-8535-6a29f1a0d34f\suite.log`. To repeat discovery, use `python -m unittest discover -s tests` with the project's Qt and WinRT dependencies available. The comparison used PySide6 from `C:\Users\mohan\AppData\Roaming\Python\Python314\site-packages`, `QT_QPA_PLATFORM=offscreen`, and the test helper `test_threading.private_desktop()` to isolate native windows.

## Existing work for the next two tasks

- **ISL-H.** The existing commit includes edge hover, delay and trigger settings, alert handling, and city-only Open-Meteo weather. `src/island_edge.py` suppresses the island across known browser processes, so normal tabs can also block hover. Unrecognized PDF hosts and live fullscreen transitions need validation. Verify alert behavior carefully when a protected foreground window is open.
- **TOG-1.** The prior worker's `agent/TOG-1` is checked out at `C:\Users\mohan\.ao\data\worktrees\glassdesk-v0.7\glassdesk-v0.7-127`. Its uncommitted changes are in `src/island_panels/toggles.py`, `src/system_controls.py`, and `tests/test_toggles.py`. The edits passed the baseline comparison from an isolated copy. Continue from that checkout after ISL-H and preserve the edits. Hardware timing, external sync, and restricted-control fallback need real-laptop validation. The base branch already has a quick-toggles panel, so follow the existing entry points.

## B · FLAW-2 continuation

The protected primary Git directory is read-only in this session. The local repository in `task-checkout` continues the original branch histories and borrows their Git objects. The first commit there is `89decdf`, the three original TOG-1 working files preserved as `WIP: TOG-1`. The checkout at the workspace root stays on main.

FLAW-2 now places the hover strip flush with the applicable edge. All eight dock tests passed, including card and strip coordinates at 100%, 150%, and 175%. A read-only live probe saw a hidden primary Explorer taskbar and a 48-pixel work-area reservation at 100%. Actual visible/auto-hide transitions at all three display scales still require desktop acceptance. Full discovery was started on this revision. No display settings were changed.

## 4 · ISL-H continuation

`440bfc9` on `agent/ISL-H` opens the shelf for a drag held at the configured edge and the toggles for a normal hover. Known reader/player processes, fullscreen windows and recognizable PDF/YouTube titles suppress the reveal. Ordinary browser tabs can reveal it. The weather panel fetches only the chosen city, caches successful responses for 30 minutes and retries errors after one minute. Four edge/weather tests and seven toggle tests passed. Check real OLE file drops, fullscreen transitions and browser PDFs with custom titles. A browser or embedded viewer that exposes neither a recognizable title nor process remains a limitation.

## 5 · TOG-1 continuation

`00a817e` follows the preserved `89decdf`. Radio writes have an 850 ms total worker timeout, confirmed changes update the tile immediately, and external state is polled after 500 ms. Night light and Do Not Disturb open their Windows Settings pages. Nine quick-control tests passed. The timeout bounds the operation after dispatch and does not measure real laptop latency. Direct Wi-Fi/Bluetooth changes, system appearance broadcasts and Settings fallbacks still require the laptop check.

## 6 · PWR-1

`7da7ee6` on `agent/PWR-1` adds a Power control to every dock page when enabled. It defaults off for existing profiles. The native glass menu offers Lock, Sleep, Restart, Shut down and Sign out. Restart and Shut down default to No in a confirmation dialog. Shutdown commands omit the force flag and use a zero timeout to preserve Windows unsaved-work handling. Three targeted tests passed. No real power or sign-out action was issued. Verify on a disposable Windows session, including a cancelled confirmation with an unsaved document.

## 7 · STACK-UI

`be1f59f` on `agent/STACK-UI` adds arc (default), V and grid to Dock settings. The stack uses separate glass tiles with 40-DIP app icons requested at device scale, labels below, existing pagination, and 150 ms opening and closing at default speed. Nine stack tests passed, including disjoint targets on all four dock edges and the Esc/outside-click paths. Check actual logo sharpness, glass contrast and launch behavior at your display scales.

## 8 · BT-1

`e9fa4fa` on `agent/BT-1` lists paired Classic and LE devices, displays the reported battery percentage, and requests audio connections by device container. The control centre has a Bluetooth devices link. The notification is driven by observed connection changes, including external changes. The panel opens the Windows Bluetooth page for pairing or unsupported drivers. Two panel regressions and seven existing toggle tests passed.

A live read found one connected headset. Two audio endpoints matched its container, but the driver returned “the system cannot find the path specified” when the session requested its control interface. No disconnect was issued. The real connect/disconnect and popup acceptance test remains open. The driver request follows Microsoft's [Bluetooth audio reconnect](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/ksproperty-oneshot-reconnect) and [disconnect](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/ksproperty-oneshot-disconnect) documentation.
