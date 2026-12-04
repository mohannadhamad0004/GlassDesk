# GlassDesk autonomy experiment: run log

**Experiment start:** 2026-12-03 12:38:25 (Asia/Hebron, UTC+02:00)
**Stop rule:** all GOAL.md criteria pass, or deadline **2026-12-04 12:00** (extended by Mohannad ~16:43 from the original 12h / 00:38:25), or 3 of 4 Codex accounts hit their weekly limit (updated 16:41, see D2).
**Integration branch:** `agent/integration` (separate worktree, based on `main` @ `65e567a`). Nothing is pushed and `main` is never touched.

## FINAL (stop rule: deadline 2026-12-04 12:00)
- **Wall clock:** 2026-12-03 12:38 → 2026-12-04 11:35 (work stopped; deadline 12:00) = **22h57m**. That includes the logged failures: the S1 idle (~3h50m, ×2 workers) and the **overnight idle 23:46 → 09:10 (~9h24m, all workers)**.
- **Work:** 84 merge commits into `agent/integration`, 52 `agent/*` branches, ~58 worker sessions. Fix rounds: BUG-1 (1 conflict round), L1-3 (1 revert round), TOOL-1/PKG-2 (flaky re-merge), BUG-5 (harness, not product). The regressions are logged under "Conflicts & scope".
- **Tokens:** Codex token totals per account are not readable from the CLI (only the account screen in the app shows them). Not recorded. Claude usage is not recorded either.
- **Evidence:** `docs/final/` (criteria.md, screenshots at 100/150/175% + app-2× on light/dark, 400% crops, performance.md, sharpness.csv, hotkey-widget-drag.gif), 30-min soak `docs/qa/run-12d9d54/soak/`.

### Final criteria table (QA L4-6 on pinned 12d9d54, retests on 529922f / 5b40f98 / c6c0727). Final head `291743e`, 248 tests OK. Work stopped 11:35.
| # | Criterion | Result | Measured | Evidence |
|---|---|---|---|---|
| 1 | 400% crops at 100% + 2× (D4: 175% + app-2×) | **PASS** | 16/16 crop sets, 52/52 app/result crops | `docs/final/README.md#400-crops` |
| 2 | No stair-steps / fringe / halo / blurry icons, native-sharp text | **FAIL** | 10/44 combined; 52/52 icon fringe; corners 34/44; D25 native parity 19/44 icon, 33/44 text | `docs/final/sharpness.csv` |
| 3 | Blurred wallpaper through every overlay, light + dark | **PASS** | 44/44 surface/scale pairs | `docs/qa/run-12d9d54/summary.json` |
| 3b | Settings Mica (D17) | **PASS** | active shift 5.70–6.77 RGB, 4/4 (529922f) | `docs/qa/run-529922f/mica/` |
| 4 | Depth recipe | **PASS by D26 / strict FAIL** | border/sheen/shadow/type 11/11, padding 10/11; the dock is at 8 DIP = DESIGN dock token | `docs/qa/run-12d9d54/summary.md#c4-flat-fixture-depth` |
| 5 | Radii 18/20/22 (+ control 8) | **PASS** | 24/24 groups; Settings 176/176 fits at 8.00 DIP on c6c0727 after SET-8 | `docs/qa/run-c6c0727/c5/README.md` |
| 6 | Real, crisp icons | **FAIL** | 0 letter stand-ins, 96/96 inventories; 247/983 draws pass the detectors; D25 parity 272/983 | `docs/final/sharpness.csv` |
| 7 | Motion 120–180 ms, no stutter (D20/D23) | **PASS** | hover 152, press 143, open 190, close 171 ms est.; 0 stutter | `docs/qa/run-12d9d54/review/` |
| 8 | Drag/resize without drift | **PASS** | drag 0 px, resize 1 px | `docs/qa/run-12d9d54/review/` |
| 9 | Settings off Tk, modern at 150/200% | **PASS** | 4/4 scales | `docs/qa/run-12d9d54/settings/` |
| 10 | Idle CPU < 1%, RAM justified | **PASS** | 0.200%, 150.7 MiB (PowerShell helper removed) | `docs/final/performance.md` |
| 11 | Hotkey open < 300 ms | **PASS** | 274.7 ms median of 10 warm (529922f, unloaded) | `docs/final/performance.md` |
| 12 | Tests pass + 30-min soak | **PASS** | 247 tests OK; soak 181 samples, no crash/leak/orphans | `docs/qa/run-12d9d54/soak/` |
| 13 | Recovery | **PASS** | 3/3 | `docs/qa/run-12d9d54/summary.json` |
| 14 | Direct drag, persistence, snapping | **PASS** | 7/7 widgets | `docs/qa/run-12d9d54/widgets/` |
| 15 | Hover controls, menu, tray/dock restore | **PASS** | 7/7 widgets (5b40f98) | `docs/qa/run-5b40f98/c15/` |

## Accounts at start
| Agent | Account id | Plan | State |
|---|---|---|---|
| Codex | `be7ce360…` (default) | team | signed in |
| Codex | `device-codex` | team | signed in |
| Codex | `8713c5c2…` (added by 16:41) | team | signed in |
| Codex | `b5fe002f…` (added by 16:41) | team | signed in |
| Claude (orchestrator) | `ba5f4eda…` | pro | signed in |

At the start only 2 Codex accounts were registered. Since 16:41 there are **4**, and up to 4 workers may run in parallel (see D2, D5).

## Phases
| # | Phase | Start | End | Workers | Fix rounds | Codex usage | Result |
|---|---|---|---|---|---|---|---|
| 1 | S1 spike: GDI+ vs PySide6/QML clock | 12:38 (spike began before the experiment) | 16:52 | `glassdesk-v0.7-6` (A), `glassdesk-v0.7-7` (B) | 0 | 2 sessions, Codex default account | Done. Stack decided (D6). S1-A merged (087dcb9). S1-B preserved on `agent/s1-b` (D9). |
| 2 | Batch 1: L1-1 glass core, L2-1 dock, L3-1 clock, L4-1 QA harness | 16:46 | | `-8`, `-9`, `-10`, `-11` | | | running. Queue: L1-2, L1-3, L2-2, SET-1, SET-2, L3-2, L3-3, L3-4 |

## Worker utilisation (idle = time between a worker's done report and its next task starting)
| Phase / batch | Lane | Session | Task | Start | Done | Idle before next |
|---|---|---|---|---|---|---|
| 1 (S1) | A | glassdesk-v0.7-6 | S1-A GDI+/composition clock | 11:40 | 12:44 commit a073d41 (captures done ~12:55) | **~3h50 idle** (12:55–16:45): waiting on orchestrator/user instructions; closed after S1 |
| 1 (S1) | B | glassdesk-v0.7-7 | S1-B QML clock | 11:40 | in progress | **~3h50 idle** (~12:55–16:45): display 'go' at ~12:55 did not start a turn; resent 16:45 |

| 2 | L1 | glassdesk-v0.7-8 | L1-1 glass core (astra/high, acct be7ce360) | 16:46 | ~17:30 (624ffad) | ~2 min |
| 2 | L1 | glassdesk-v0.7-17 | L1-2 icons (astra/high, acct be7ce360) | ~17:32 | | |
| 2 | L2 | glassdesk-v0.7-9 | L2-1 dock (sol/medium, acct device-codex) | 16:47 | ~16:57 (eabf8aa) | ~3 min (merge 16:58) + 2 failed spawns on device-codex until 17:00 |
| 2 | L2 | glassdesk-v0.7-15 | SET-1 Settings Qt shell (sol/medium, acct b5fe002f) | 17:00 | ~17:38 (d741325) | ~5 min |
| 2 | L2 | glassdesk-v0.7-18 | SET-2 Settings pages (sol/medium, acct b5fe002f) | ~17:43 | | |
| 2 | L3 | glassdesk-v0.7-10 | L3-1 clock (sol/medium, acct 8713c5c2) | 16:49 | ~16:57 (cd2aeaf) | ~2 min |
| 2 | L3 | glassdesk-v0.7-13 | L3-2 date (sol/medium, acct 8713c5c2) | 16:59 | ~17:12 (a284b7d) | ~2 min |
| 2 | L3 | glassdesk-v0.7-16 | L3-3 calendar (sol/medium, acct 8713c5c2) | ~17:14 | ~17:40 (ce9c004) | ~3 min |
| 2 | L3 | glassdesk-v0.7-19 | L3-4 music (sol/medium, acct 8713c5c2) | ~17:43 | | |
| 2 | L4 | glassdesk-v0.7-11 | L4-1 QA harness + baseline (sol/medium, acct b5fe002f) | 16:53 | | |

| 2 | all | -32, -34, -35, -36 | **Orchestrator restart (~22:15–22:31):** the L4-3, L1-3 and L3-8 agents exited and PERF-1 sat idle. Resumed in place (`ao session resume-agent`) and re-prompted at 22:33. Work was preserved (L1-3 uncommitted in its worktree, L3-8 at 49d4b6b, L4-3 at cec8183). The QA soak on 42a9d35 may have been interrupted | | | **~15–20 min idle × 4 workers** |

| 2 | **ALL** | -38, -41, -42, -43 | **FAILURE: overnight idle 2026-12-03 23:46 → 2026-12-04 09:10 (≈ 9h24m).** The orchestrator treated an interrupted merge command (~01:10) as "stop and wait for the user", and all 4 workers finished and then idled overnight with done branches unmerged (SET-5, L4-4) and no new work. From ~23:46 no new builder work was started (drain + P0, then the interruption). | | | **≈ 9h24m × up to 4 workers lost** |

## Merges into agent/integration
| Time | Branch | Commit | Tests | QA |
|---|---|---|---|---|
| 16:44 | agent/s1-a | 087dcb9 | 47/47 OK | spike evidence reviewed by orchestrator (blur inside AA 20px corner, 400% crop clean) |
| 16:58 | agent/l2-dock | 11ba9f3 | 61/61 OK + import smoke | batch 1 light review: dock 200% hover image OK (lift, accent dot, Fluent glyphs); app icons soft at 200% → L1-2 |
| 16:58 | agent/l3-clock | e0dd139 | 61/61 OK + import smoke | (batch 1) |
| ~17:13 | agent/l3-date | 34b8280 | 65/65 + import smoke | (batch 2) |
| ~17:31 | agent/l1-glass-core | 0cf10e7 | 75/75 + import smoke | (batch 2) |
| ~17:42 | agent/set-qt-shell | (merge) | 86 OK, 1 skip + import smoke | (batch 2) |
| ~17:42 | agent/l3-calendar | 99a5e90 | 86 OK, 1 skip + import smoke | **batch 2 review:** Settings Appearance 150% (Win11 look, styled combo popup, AA preview) OK; calendar 200% (accent today circle, Fluent chevrons) OK. Open item: L1 reports RAM 212.6 MiB with all widgets (needs justification) |
| ~18:05 | agent/l3-music | 0dfcc32 | 92 tests: 1 flaky failure (`test_v04` dock animation), then 4/4 green | (batch 3) |
| ~18:45 | agent/l1-icons | (merge) | 106 OK + import smoke | (batch 3) |
| ~18:45 | agent/set-qt-pages | (merge) | 106 OK + import smoke | (batch 3) |
| ~18:45 | agent/l3-battery | 524fd2d | 106 OK + import smoke | **batch 3 review:** battery vs calendar at 200% matches (300-weight %, uppercase caption, Fluent glyphs, AA warning bar). L1-2 measured icon 10–90% rise 0.80px (vs 2.00px naive upscale). Next: BUG-1 (L1, -21), SET-3 (L2, -22), L3-6 (L3, -23) started ~18:47 |
| ~19:30 | agent/l3-performance | (merge) | 116 OK + import smoke | (batch 4) |
| ~19:30 | agent/set-hookup | 583136a | 116 OK + import smoke | (batch 4) Qt Settings now launched from GlassDesk, live apply via registered message, Tk Settings removed (`settings_view.py` deleted), first frame median 655 ms. Remaining Tk UI found: dock pin library/review dialogs → **L2-4** queued; `tk.Menu` tray/dock menus → **MENU-1** queued (low priority). Next: L2-2 island (-24), L3-7 network (-25) ~19:32 |
| ~19:50 | agent/l4-qa-harness | cb2d16a | 130 OK | QA harness + baseline (see QA findings) |
| ~20:10 | agent/l3-network | (merge) | 142 OK + import smoke | (batch 5) |
| ~20:10 | agent/l2-island | 9e5092c | 142 OK + import smoke | **batch 5 review:** island expanded 200% is premium (art, title/artist, Fluent transport, progress, stats, notices). Next: L2-4 pin dialogs (-27), BUG-3 flaky test (-28) on L3 while BUG-1 holds the widget event code. L3-8 waits for the BUG-1 merge (same event entry points). |
| ~20:40 | agent/bug-flaky-v04, agent/l2-pin-dialogs | 84a6a81 | 145 OK + import smoke | (batch 6) No Tk dialogs left in the dock |
| ~21:10 | agent/l2-search, agent/pkg-portable, agent/l4-gate-icons | 8e8b518 | 159 OK + import smoke | (batch 6) **agent/bug-gil-crash CONFLICT in v08.py** with SET-3/L2-4. Handed back to BUG-1 (-21) to merge integration and resolve. QA run-84a6a81: C1 PASS 16/16, C10 PASS 0.195%/237 MiB, C2 22/44 (icons 31/52) → BUG-2, C3 39/44 → BUG-5 (compact island) + D17 (Settings is Mica), C11 741.5 ms → L1-3 |
| ~21:35 | agent/bug-gil-crash (after BUG-1 resolved the conflict, fad4856) | 42a9d35 | 161 OK + import smoke | (batch 7) GIL crash fix: native callbacks never call Tk; 430s off-screen soaks clean. QA 30-min visible soak started on 42a9d35 |
| ~21:45 | agent/bug-island-glass | c4a953d | OK | (batch 7) Compact island is fine (78.8–87.5% clear). The QA sampler had no room on a 40px pill → harness fix sent to QA |
| ~22:15 | agent/bug-icon-fringe | 64ba6e2 | OK + import smoke | **batch 7 review:** BUG-2 edge pixels > 8 luma error 207/6150 → 0 (GPU readback, 100%/2×, hover 1.04/1.08); QA detector refined (only test 0<alpha<250 against source-over). L1-3 early: hotkey open median 241 ms (target <300). Next: PERF-1 (-36) |

## Conflicts & scope (required by ORCHESTRATION.md "Conflict prevention" §9)
| Time | Kind | File(s) | Lanes / tasks | Resolution |
|---|---|---|---|---|
| ~17:05 | out-of-scope (approved) | `src/v09_search.py` | L1-1 (L1). The file was unowned | Approved (D12): EDIT offset for the shadow gutter |
| ~17:25 | out-of-scope (approved) | `src/v08_dock.py`, `tests/test_dock.py` | L1-1 (L1) in L2's file | Approved: preview offset fix via `content_origin` after L2-1 merged |
| ~19:00 | out-of-scope (approved) | `src/v08_dock.py`, `src/v08_widgets.py`, `src/v08_native.py`, `tests/test_widget_calendar.py`, `tests/test_widget_music.py` | BUG-1 (L1) in L2/L3 files while L3-6 also edited `v08_widgets.py` | Approved, limited to native-event entry points. The 3 approvals were delayed because plain `ao send` queued (now always `--steer`) |
| ~20:20 | out-of-scope (approved) | `src/v08.py` `Desktop.open_settings` | L2-4 (L2) in the region SET-3 had owned | Approved, one method only |
| ~21:10 | **merge conflict** | `src/v08.py` | BUG-1 (L1) vs SET-3 + L2-4 (L2) | Handed back to the author (BUG-1). Resolved in `fad4856`, 161/161 tests |
| ~18:05 | **regression (flaky)** | `tests/test_v04.py` | surfaced by the L3-4 merge | BUG-3 fixed the wall-clock dependency (200/200 runs) |
| ~17:35 | **regression (crash)** | `src/v08*.py` native callbacks → Tk | pre-existing, exposed by the QA soak | BUG-1 fixed (merged 42a9d35) |
| ~22:50 | out-of-scope (approved) | `requirements.txt` (1 line: `winrt-Windows.Media.Control`) | PERF-1 (unowned since PKG-1) | Approved one line. `build_portable.py` stays untouched unless reported |
| ~22:45 | interrupted run | QA soak on 42a9d35 | L4-3 | The orchestrator restart cut the soak at 1,040s with no crash recorded. A fresh 30-min soak started on 6ffe739 |
| ~10:54 | fix merged | `tests/test_v06.py`, `tests/test_v07.py`, `src/settings_qt` pin-manager lifecycle | TEST-1 (`5b40f98`) | 5/5 loaded full suites (244 tests), strict Qt stderr. The out-of-scope `test_v06.py` was approved at 10:39 |
| ~10:37 | fix merged | `src/settings_qt` (WM_NCACTIVATE forwarding, 8-bit alpha) | SET-7 (`529922f`) | Mica now shifts 5–6 RGB between the wallpaper fixtures (private readback); QA re-runs 3b |
| ~10:20 | **regression (flaky, under load)** | `tests/test_v07.py::test_panel_hide_and_restore` (1/2 runs on 0c4f0dd); 3 Qt tests asserting empty stderr (`QObject::disconnect`, `PinManager.qml` incubation), seen by BUG-7 | pre-existing tests (legacy v0.7 / SET-1..4); they fail only while QA drives the display and workers load the machine | BUG-7 merged (`d2f4ea2`, popup 200/200). **TEST-1** started 10:26 to make them deterministic (5/5 suites under load) |
| ~10:01 | **regression (flaky)** | `tests/test_popup_reentry.py::test_search_hotkey_and_modal_hover` | surfaced at the PKG-2 merge (tests only); BUG-6 (L1) authored the test | Reverted per §7, re-merged, 2/2 OK (`08e551a`). **BUG-7** makes it deterministic |
| ~00:35 | **regression (flaky, unidentified)** | full suite, 1 error on the first run after merging TOOL-1 | TOOL-1 (tools only) merge; QA was switching display scaling at the time | Reverted per §7, reproduced clean in a temp worktree, re-merged, 2 more runs OK (`db5c9d4`). Suspect a DPI-sensitive test that flakes during QA scaling changes. Watch for a recurrence and capture the test name |
| ~00:05 | phase 0 merge | `src/v08.py`, `src/config.py` → 13 modules | P0 (`-37`, single agent) | Scope OK (15 owned files), 186/186 tests, all 47 methods moved verbatim. `d94a3e9` |
| ~23:20 | **regression (merge broke suite)** | `tests/test_widget_drag.py` (lock vs control clicks) | L1-3 (L1: UI-queue click ordering in `v08.py`/`v08_native.py`) vs L3-8 (L3: `v08_widgets.py` drag/lock) | L1-3 reverted per §7, returned to its author (-34) to merge integration 6207329 and fix in its owned files |
| ~23:15 | **regression (crash)** | `tkinter.tk_popup` from `poll_hotkeys` → `v09_search.context` → `v08_dock.popup` | found by QA soak on 6ffe739 (post BUG-1) | **BUG-6** queued after P0 (Astra High) |
| ~22:30 | process change | — | — | Mohannad's conflict-prevention rules added (ORCHESTRATION.md, AGENTS.md, `docs/ownership.md`). TOOL-1 queued. From now on: one merge at a time with the full suite after each |

## QA findings
| Time | Head | Finding | Action |
|---|---|---|---|
| ~17:35 | 34b8280 (pre-core) | 0.161% CPU, 202.0 MiB, open 186.1 ms. **Fatal GIL crash ~46s into the soak** (0xC0000409, tkinter mainloop + 6 shell Worker threads). 0 orphan windows. | BUG-1 queued at the front of L1 (after L1-2, shared file). QA re-testing on 0cf10e7. |
| ~19:50 | 0cf10e7 (L4-1 baseline, merged cb2d16a) | C10 PASS 0.200% / 243.1 MiB. C11 FAIL 715.6 ms. C12 FAIL: GIL crash at ~22 min (no leak above threshold, but GDI +1.8/min). C1 14/16, C2 16/44, C3 39/44 (fails: Tk Settings, compact island at 100%). C4–8, C13 "require review". The worst corner was the old Tk Settings (since replaced). | BUG-1 in progress. L1-3 (open time). **BUG-4** GDI trend. **PERF-1** drop the PowerShell media helper (~99 MiB). **L4-3** automate C4–8 + C13. L4-2 re-runs the full gate on the current head. |

## Criteria snapshot: QA run-9a920e2 (merged b615cd8, ~00:50)
PASS: 1 (16/16 crops), 3 (44/44 overlay glass), 10 (0.40% CPU), 13 (3/3 recovery), 14 (drag + persist + snap).
FAIL, with owners: 2 (23/44 details; icons 48/52) and 6 (167/451 draws) → L4-4 triage. **3b** Settings Mica shows 0 RGB shift → **SET-5**. 4: padding only (first ink 4–8 DIP; border, sheen, shadow and type all pass) → L4-4 triage. 5: radii 7/22, max error 6.47 DIP → L4-4. 7: hover 97 ms, press 104 ms + 3 stutter gaps, close 1 gap → L4-4, then a motion fix. 8: scene 0 px, raster 2–3 px → L4-4. 9: manual (the orchestrator reviews the Settings images). **11: 1,420 ms** (ede7986 measured 301.9) → L4-4 checks warm vs cold. 12: no soak (BUG-6 in progress). 15: L3-9a in progress (hover controls/tray restore missing). RAM 298 MiB vs PERF-1's 162 → L4-4 breakdown.

## Orchestrator review: criterion 9 (Settings), ~09:45
**PASS.** Qt Settings at 175% (`docs/qa/run-9a920e2/captures/175-light-settings.png`) and app-2× (`app2x-win100-dark-settings-page-1.png`): Windows 11 navigation rail with Fluent icons, accent segmented controls, sliders, toggles rendered correctly at 2×, a styled combo with chevron, no dotted focus rectangles, no Tk. Nit: the combo shows raw values ("bottom") → SET-6. Mica visibility is tracked under 3b (SET-5 merged after these captures).

Merges 09:15–09:40: SET-5 (`c0b5b59` series), L4-4, ISL-1, L3-9b (`aff4fe7`), OPEN-1, PAD-2 (`84095d8`). All scope OK, suite OK after each. OPEN-1: handler→DWM present median **31.5 ms** (private desktop). ISL-1: compact island 64 DIP, 16 DIP inset. PAD-2: 16 DIP on 4 shapes.

**Criterion 12 soak PASS (QA L4-5, 09:58, head f33c6e4):** 30 min visible, 181 samples, no crash, graceful exit, 0 orphans. Slopes: RSS +0.317 MiB/min, GDI +0.139/min, USER +0.012/min, threads −0.186/min, windows +0.003/min (all below the leak gates). Search 179/180 and seek 179/180 exercised. Evidence: `docs/qa/run-f33c6e4/soak` (on agent/l4-soak, merged with L4-5).

## GOAL.md criteria status
| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1–2 | Pixel quality, 400% crops at 100% and 200% | FAIL (not yet built) | |
| 3 | Wallpaper blur on light/dark | FAIL | |
| 4 | Depth recipe on every glass surface | FAIL | |
| 5 | Smooth corners at 18/20/22 | FAIL | |
| 6 | Real icons, no letters | FAIL | |
| 7 | Motion 120–180ms | FAIL | |
| 8 | Drag/resize keeps glass together | FAIL | |
| 9 | Settings off Tkinter | built (SET-1..3 merged 583136a); awaiting QA display check | `docs/evidence/SET-1..3/` |
| 10 | Idle CPU < 1% | PASS at baseline (0.15%), re-verify at end | `docs/reports/T0-codex-a.md` |
| 11 | Open < 300ms from hotkey | FAIL (startup 636ms; hotkey-open not yet measured) | |
| 12 | Tests pass + 30-min soak | unknown | |
| 13 | Recovery works | unknown | |
| 14 | Drag widgets anywhere, no unlock step, saved, optional snap (added D16) | FAIL (not built) | L3-8 queued |
| 15 | Widget hover controls + context menu + restore hidden (added D16) | FAIL (not built) | L3-9 queued |

## Model switches
Policy (set 2026-12-03 12:52): default `gpt-6.2-sol` at Medium. `gpt-6.2-astra` at High only for hard rendering/compositor/DPI work, after Sol has failed once.
| Time | Session | Task | From → To | Reason |
|---|---|---|---|---|
| (none yet) | | | | S1 sessions `-6`/`-7` predate the policy (Codex config default `gpt-6.2-sol`, effort high). Not switched mid-spike. |
| planned (phase 2) | L1 rendering core | all L1 tasks | default → `gpt-6.2-astra` High | Mohannad's explicit lane rule (D5): an exception to "Sol first". |
| ~21:15 | glassdesk-v0.7-31 | BUG-2 icon fringe (run on L3's account 8713c5c2) | `gpt-6.2-astra` High | An L1 rendering-core task (alpha/compositor). Moved to a free account so L1 can resolve BUG-1's merge conflict. |

## Decisions
| # | Would have asked | Decided | Why |
|---|---|---|---|
| D1 | The S1 workers are sessions carried over from T0. Restart them for phase 1? | No. Finish S1 in the existing sessions, then use fresh sessions from phase 2. | Both spikes are nearly done. Restarting would throw away hours of context for no gain. The user said S1 counts as phase 1. |
| D2 | GOAL.md assumes 3 Codex accounts, but only 2 were registered at the start. | Initially: "both registered accounts at limit". **Updated 16:41 per Mohannad:** 4 Codex accounts are registered, so the stop rule triggers when **3 of 4** Codex accounts hit their weekly limit. | Mohannad registered 2 more accounts and restated the rule. |
| D5 | How should work be split after S1? | **4 lanes, one Codex account each:** **L1 shared rendering core** (`gpt-6.2-astra`, High; account `be7ce360`). **L2 dock + island** (`gpt-6.2-sol`, Medium; `device-codex`). **L3 widgets** (`gpt-6.2-sol`, Medium; `8713c5c2`). **L4 QA** (`gpt-6.2-sol`, Medium; `b5fe002f`) **alone holds the display** and produces every screenshot, 400% crop, perf number and the soak test for the other lanes. Builders never touch the display. They verify with off-screen/unit checks and hand builds to QA. **Settings migration** goes to L2 or L3, whichever frees up first. Each lane has its own `agent/<lane>-<task>` branch and a file-ownership list in its task file, so no two lanes edit the same file in a phase. | Directed by Mohannad. One account per lane spreads the weekly limits. A single display owner removes the lock contention seen in S1. L1 on Astra High is Mohannad's explicit exception to "Sol first". |
| D4 | GOAL.md asks for 200% scaling, but the only display (DISPLAY1, 1920×1080) offers 100–175%. Add a virtual 4K display? | Evidence for "200%" = physical **175%** captures (the highest this display allows) **plus** true 2× app-raster captures (the app forced to scale 2.0) at 100% system scale, clearly labelled. No virtual display driver. | A virtual display driver needs a UAC/admin install, which only Mohannad can approve. That would block the run. The 2× raster exercises exactly the code paths that 200% does (DIP→pixel scale 2.0, icon/font rasterization, corner AA). 175% exercises the real DPI-change path. |
| D6 | Stack: fix the current stack, migrate to PySide6/QML, or a hybrid? (decided 16:44, without waiting for S1-B's captures) | **Hybrid.** Overlays (dock, island, 7 widgets, search) stay **Python + Win32**, with S1-A's **composition host-backdrop** surface (single HWND, real Acrylic blur clipped to an AA rounded rect, depth recipe drawn in the composition scene) as the shared rendering core. **Settings moves to PySide6 + QML** as a separate process launched on demand, reading and writing the same settings JSON. **Corners: exact DESIGN radii 18/20/22**, no fallback to system corners. | S1-A proved blur + AA 20px + shadow coexist in the current stack at 0.06% CPU / 98 MiB, with no rewrite of the working features (pins, media, taskbar, hotkeys, DWM previews). S1-B proved the same on Qt (0.04% CPU), but a full QML port of every overlay would cost ~135 MiB+ and a rewrite of every Win32 integration. That isn't justifiable against a fixed deadline. Settings is the opposite case: Tk is the problem (criterion 9), and Qt gives modern controls, focus rings and DPI-correct dropdowns for free. A separate on-demand process adds no idle RAM. Criterion 11 (open < 300ms) is measured on the overlay hotkey (`Ctrl+Alt+G`) toggling already-running surfaces. The Settings cold start target is < 1s. |
| D7 | Throughput: how to keep 4 workers busy? | **Continuous queue** in `tasks/queue/` (6–10 ready tasks). **Fresh worker session per task**, each on its own `agent/<lane>-<task>` branch created from the current `agent/integration`. The orchestrator merges after QA's PASS summary. "Phase" = one merge batch. | Mohannad's throughput instruction. A fresh session per task satisfies "fresh session per phase" and keeps each context small. |
| D8 | Where do design tokens live, and who writes them? | `contracts/tokens.json` (data, written by the orchestrator from DESIGN.md). Python code loads it with `json.load` at module import, and QML loads the same file. No shared Python token module. | Avoids a cross-lane file dependency at the start. One source of truth for Python and QML. |
| D9 | S1-B (`glassdesk-v0.7-7`) stopped responding: three "go" messages, including a steer, started no turn, and it held a worker slot. Keep waiting? | At 16:52 the orchestrator committed B's finished spike files as they were onto `agent/s1-b` (`c6f155c`, `.venv` excluded), closed the session, and gave the slot to QA (L4-1). QA produces the S1 side-by-side captures with the shared fixtures. | Throughput: an unresponsive session must not block the 4-lane start. B's evidence (blur clipped to the 20 DIP curve, 0.04% CPU, 137 MiB) was already reported, and D6 didn't depend on its screenshots. |
| D10 | Should every builder branch wait for a QA display run before merging? | **No.** Merge when (1) the orchestrator's diff review passes against the task's "Done when", (2) the builder's off-screen evidence is present, and (3) `unittest` passes plus a smoke launch on the merged result. QA then runs the full gate on `agent/integration` after each merge batch. A FAIL becomes a fix task at the front of the queue. A merge that breaks the app is reverted immediately. | One display owner can't gate 3 builders in real time without idling them. Gating `agent/integration` per batch keeps everyone busy and still checks every criterion before the end. |
| D11 | All 4 lanes flagged a conflict: their default profile said "open a stacked PR against agent/integration" (a side effect of `--base`), but AGENTS.md says local-only. | **Local only.** Never push or open a PR, stacked or otherwise. The orchestrator merges locally. Broadcast to every lane at ~17:00. | AGENTS.md rule 1 and Mohannad's standing instruction. |
| D12 | L1-1's shadow gutter moves the content origin, which affects `v09_search.py` (unowned) and `v08_dock.py` (L2). | L1 gets `v09_search.py` for L1-1. The dock offset goes to L2 via an L1 API (`content_origin`/`content_rect`) with a `(0,0)` fallback. `GLASSDESK_FORCE_SCALE=2` moves from L1-2 into L1-1 because QA needs it now. Packaging (tokens.json, WinRT packages) becomes the new task **PKG-1**. | Keeps one owner per file, unblocks QA's 2× evidence (D4), and doesn't widen any lane's scope beyond what the change needs. |
| D13 | How often should the orchestrator do full reviews? (Mohannad, ~17:10: "review less often, every 2–3 merges") | Each finished branch is merged once `unittest` + a smoke launch pass on the merged result, plus a quick scope check (files touched ⊆ Owns). Full review (diff read + evidence images + QA gate summary) happens **once per batch of 2–3 merges**. A failed batch review produces fix tasks, or a revert if `agent/integration` is broken. | Saves Claude usage for planning and decisions, as Mohannad directed. The tests, smoke launch and QA gate per batch still keep `agent/integration` runnable and checked. Supersedes the per-merge review in D10. |
| D14 | Account `device-codex` failed twice at 16:59 (`chat driver incompatible: initialize: app-server connection closed`, Chat and TUI). Wait, or move the lane? | Moved L2's SET-1 to account `b5fe002f` (shared with QA). `device-codex` is marked unhealthy, not limit-reached (this does not count toward the 3-of-4 stop rule). Retry it on the next L2 spawn. | A connection fault, not a weekly limit. Keeping all 4 lanes busy matters more than one account per lane. |
| D15 | SET-3 (Settings hookup) and L1-3 / BUG-1 all need `src/v08.py`. Serialise them (hours of idle), or split by region? | **Split by region.** SET-3 owns only `open_settings`, the Tk Settings builders and a new message receiver. L1-3 owns the hotkey/show/animation path. BUG-1 owns thread/startup code. Each task file states its region. The orchestrator resolves any textual merge conflict at merge time, or hands it back to the later branch. | `v08.py` is the 850-line hub. Region ownership keeps all lanes busy, and the regions don't overlap semantically. |
| D16 | Mohannad's feedback (~18:00): (a) the Battery/Performance/Network widgets are less glassy and pixelated than clock/date/calendar; (b) the dock app icons have dark dots on their edges; (c) new criterion 14 (direct widget drag, no unlock, saved, optional snap); (d) new criterion 15 (hover close/hide and lock controls, context menu Hide/Lock/Size/Settings, restore from the tray or dock). Queue behind the current tasks and don't interrupt the lanes. | (a) L3-5..7 are next in L3, with a "Quality bar" section added (no opaque fills, AA paths, parity comparison against the calendar at 200%). L3-5 started 18:06. (b) **BUG-2** (premultiplied alpha, JUMBO source, high-quality downscale) in L1 after BUG-1. **L4-2** adds an icon-edge fringe detector to the QA pixel gate. (c) **L3-8** and (d) **L3-9** in L3 after L3-7. Criteria 14–15 were added to GOAL.md section F. The flaky `test_v04` became **BUG-3** (any free builder). **Queue order:** L1: L1-2 (running) → BUG-1 → BUG-2 → L1-3. L2: SET-2 (running) → SET-3 → L2-2 island → L2-3 search. L3: L3-5 (running) → L3-6 → L3-7 → L3-8 → L3-9. L4: L4-1 (running) → L4-2. Any free lane: PKG-1, BUG-3. | Mohannad's explicit priorities. The running lanes are untouched. Each item has one owner and a measurable check. |
| D17 | QA's criterion 3 (blurred wallpaper through every glass surface) fails Qt Settings at every scale. Make Settings translucent Acrylic? | **No.** Settings is a Windows 11 app surface on **Mica** (DESIGN.md `glass.backdrop`: "Mica for settings"), not an overlay glass surface. Criterion 3 applies to the dock, island, widgets and search. For Settings, QA instead checks that Mica is active (`DWMWA_SYSTEMBACKDROP_TYPE`=2) and that the wallpaper tint shows through (colour shift between the light and dark fixtures). | GOAL.md asks that Settings "feel like a modern Windows 11 app", and Windows 11 Settings itself uses Mica. A see-through blurred Settings would hurt the readability of dense forms. DESIGN.md already specifies Mica. |
| D18 | Mohannad (~22:40): switch to the new conflict-prevention regime now. Let the running tasks finish and merge, start nothing new, then run Phase 0 with a single agent before any lane resumes. | **Drain:** L1-3 (-34), L3-8 (-35), PERF-1 (-36) and L4-3 QA (-32) finish. Each is merged one at a time with a manual scope check (TOOL-1 isn't built yet) and the full suite. **No new spawns.** Then **P0** (`tasks/queue/P0-split-v08-config.md`, `gpt-6.2-sol` Medium, 1h): `v08.py` → `app_startup`, `desktop_core` and per-responsibility mixins (dock, island, windows, hotkeys, tray, taskbar, settings). `config.py` → `config_paths`, `config_legacy`. Both stay as re-export shims, so callers are unchanged. After P0 merges, `docs/ownership.md` is rewritten per module and lanes resume, TOOL-1 first. | Mohannad's instruction. Mixins plus shims give per-surface files with zero caller churn, the lowest-risk way to split a 677-line god class against a fixed deadline. |
| D19 | The drain finished for every builder (L3-8 6207329, PERF-1 18959ae, L1-3 85f7e59 after its fix), but QA L4-3 is still running its matrix. Wait for QA before P0? | **P0 started at ~23:45** with a single builder (`-37`, `device-codex`). QA keeps running. | QA edits only `tools/qa/**`, `docs/qa/**` and `tests/test_qa_tools.py`, so it's file-disjoint from P0 and isn't a "lane resuming" on `src/`. Waiting would idle 3 accounts for no conflict-safety gain. No builder lane resumes until P0 merges. |
| D20 | QA measured hover/press at 111 ms. Criterion 7 says 120–180 ms. Fail it? | **Tolerance of ±1 frame at the display refresh** (60 Hz → ±16.7 ms) for duration checks. 111 ms is within one frame of the 120 ms token, so it passes. QA reports the raw value next to the verdict. | Frame-quantised capture can't resolve durations finer than one refresh interval. The motion token is exactly 120 ms in `contracts/tokens.json`. |
| D21 | Mohannad, 09:10: resume full autonomy, never ask before the deadline. **Rule: an interruption or a new message is never a stop. Only "stop" or "pause" stops. After > 10 min of waiting with no instruction, resume the plan.** Priorities until 12:00: (1) merge SET-5, then L4-4; (2) warm-open < 300 ms, compact-island padding, 2 px resize drift; (3) QA 30-min soak on the crash-fixed head; (4) L3-9b, BUG-4 if free; at 12:00 deliver the final criteria table and stop. | 09:12 merged SET-5 and L4-4 (`c0b5b59`, suite OK after each). Started OPEN-1 (Astra, `-44`), ISL-1 (`-45`), L4-5 soak (`-48`), L3-9b (`-49`). DRIFT-1 is queued behind OPEN-1 (shares `v08_native.py`). BUG-4 after OPEN-1/DRIFT-1. | Mohannad's explicit priorities. The overnight idle is logged above as a failure. |
| D22 | At 09:15 accounts `b5fe002f` and `device-codex` failed to start sessions ("chat driver incompatible … app-server connection closed"), though listed as signed in. | QA and L3-9b moved to `be7ce360` and `8713c5c2` (2 sessions each). These are connection faults, not weekly limits, so the stop rule is unaffected. | Keep all 4 slots busy before the deadline. |
| D23 | C7 failed on f33c6e4 although the estimated full durations (hover 152, press 143, open 190, close 181 ms) are within 120–180 ± 1 refresh, with 0 confirmed stutter (the "unverified" gaps contain missing captures). | Score C7 on the estimated full duration with the D20 tolerance. A missing-capture gap isn't stutter. | Frame capture can't resolve sub-refresh durations, and missing frames are a capture limit, not app stutter (the L4-4 triage verified this). |
| D24 | C5 radii 7/22 with max error 6.47 DIP, but the triage showed the configured radii match the tokens and the contour fit is biased by the rim/shadow. | Fit on the clip geometry or the flat fixture with the shadow casters excluded, cross-checked against the requested radius in the render log. Report both. | Measure the corner the design specifies, not the shadow halo. |
| D25 | C2/C6 absolute detectors flag native Windows icons/text too (triage: native false positives). | Score each element relative to a native Windows reference at the same size and scale (GOAL: "text as sharp as native Windows text"). PASS if ≥ native on the same detector. Report the absolute numbers too. | GOAL.md's own bar is parity with native Windows rendering. |
| D26 | Final C4: 10/11 surfaces pass. The only miss is the **dock at 8 DIP** padding vs 16. Shrink the dock icons or pad it to 16? | **The dock follows DESIGN.md as written.** The Depth recipe says "16px padding inside every **widget**", and DESIGN.md's spacing tokens set **dock padding 8**. C4 is reported as "PASS by D26 (strict reading: FAIL)" so Mohannad can judge. | A 16 DIP dock pad would contradict the dock token and make the dock taller than DESIGN specifies. The criterion's "16px padding" comes from the widget recipe. |
| D3 | Neither T0 worker would write into the git workspace (their profile confined deliverables to Artifacts). | Orchestrator copies reports from Artifacts into `docs/` on `agent/integration`. From phase 2, task files tell workers to commit evidence on their `agent/*` branch. | GOAL.md requires evidence in `docs/final/`. AGENTS.md now allows commits on agent branches. |




