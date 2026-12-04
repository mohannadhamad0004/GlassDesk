# Orchestration Lessons: GlassDesk experiment → MOTEXA playbook

The experiment ran from 2 Dec (practice run) to 3–4 Dec 2026 (the real run).
Setup: Orchestrator.inc, with Claude Code (Opus) as orchestrator and up to 4 Codex workers (GPT-6.2 Sol/Astra) on 4 ChatGPT Business accounts.
Sources: `docs/run-log.md` on `agent/integration`, the T0/S1 reports, and the conversation.

---

## 1. Results in one paragraph
In about 1.5 working days (roughly 9–10 truly productive hours, out of ~22 on the clock), the agents took GlassDesk from flat, opaque Tk/GDI surfaces to real glass. They delivered composition Acrylic with anti-aliased 18/20/22 px corners and a depth recipe, rebuilt widgets, a new Qt Settings app, widget drag with hover controls, 2 fixed crash paths, a passing 30-minute soak, a 31.5 ms hotkey handler (down from 243 ms), RAM at 152 MiB (down from 261), and tests at 221 (up from 47). About 13 hours were lost, and **none of it to hard engineering**. It was all infrastructure and coordination: credits, stuck workers, one interruption, a restart.

---

## 2. Failure log

### A. Process and infrastructure (cost the most time)
| # | What happened | Impact | Root cause | Fix for next time |
|---|---|---|---|---|
| A1 | Practice run (2 Dec): one big "Final visual polish" prompt, every role on Codex, reviewer on Low effort | Weak result, then the session died at its usage limit and could not resume (a malformed image in its history) | Vague task, no goal file, wrong roles | Use GOAL.md + DESIGN.md, small tasks with "done when", Claude as orchestrator, a reviewer that is not the builder |
| A2 | "Workspace out of credits" | Workers stalled ~4h (12:55–16:45) | The app's auto-switch only catches usage-limit errors, not workspace credits. Several accounts may share one credit pool | Orchestrator watchdog: on any credit/limit error, re-spawn the task on another account from its branch. Check which accounts share a workspace before the run |
| A3 | Stuck worker (Codex B) ignored "go" three times, including a steer | ~4h of a dead slot | Worker sessions can hang silently | Heartbeat every 15 min. Ping after 20 min of silence, re-spawn after 30. Commit WIP every 30 min |
| A4 | **One message sent while the orchestrator was busy interrupted it, and it then waited 9.5h overnight** | The whole night lost | The orchestrator treated the interruption as "stop", against its brief | Rule (D21): only the words "stop" or "pause" stop the run. After 10 min idle, resume the plan. **Human rule: never message the orchestrator mid-turn unless you mean stop** |
| A5 | Orchestrator restart (~22:15) killed 3 workers | 15–20 min × 4 workers, and the soak test was cut short | App/controller restart | Commit WIP often. The watchdog resumes sessions. QA reruns interrupted long tests |
| A6 | Account connection faults ("chat driver incompatible … app-server connection closed") on accounts that showed as signed in | Failed spawns, lanes doubled up on one account | Flaky account sessions | Mark the account unhealthy, move the lane, retry later (D14, D22). Don't count it toward the stop rule |
| A7 | The orchestrator guessed timestamps instead of reading the clock | Wrong times in the log (entries in the future), so the experiment's measurement was unreliable | The LLM has no clock | Rule: read `Get-Date` before every timestamp |
| A8 | Worker default profiles fought the project rules: deliverables kept in Artifacts only, "open a stacked PR", plain `ao send` queued instead of steering | Reports missing from the repo, approvals delayed | App defaults override project intent | State overrides explicitly in AGENTS.md and every task file. Use `--steer` for urgent messages |
| A9 | Wrong session type: a task started from the left sidebar ran as a Codex worker, not as the orchestrator | Wasted turns, confusion | UI ambiguity | Always open the orchestrator via the Orchestrator button (Ctrl+Shift+G) and check the model chip |
| A10 | Repo state mismatches: setup files uncommitted on `main`, `__pycache__` tracked in git, the project pointing at an old worktree | Workers would start from stale code, and get junk diffs | New worktrees branch from **committed** code | Pre-flight: commit everything, add a clean `.gitignore`, verify the project folder and default branch |
| A11 | The single display was a shared resource: lock contention, the display left at 175% with a test wallpaper, the max scale was 175% not 200% | Idle time, a risk to the user's own desktop | GUI QA needs the real screen | One QA lane owns the screen. Builders never touch it. QA always restores the display. Agree the scale limits up front |
| A12 | Token burn: one Codex account's 5-hour window used in ~40 min (Astra, High) | Limits hit early | Expensive model on every task | Default to Sol/Medium. Astra/High only for hard rendering/DPI/concurrency, after Sol fails once |
| A13 | Claude orchestrator usage: reviewing every merge | Risk of running out of the scarcest quota | Over-reviewing | Batch reviews every 2–3 merges (D13). Mechanical checks go to the QA scripts |
| A14 | 4 builders on a ~6k-line app with one 850-line hub file | Diminishing returns, more conflicts | Too many lanes for the code layout | Rule of thumb: 2 builders + 1 QA + the orchestrator, unless the code is already modular |

### B. Code, merges and quality
| # | What happened | Root cause | Fix / rule |
|---|---|---|---|
| B1 | Merge conflict in `v08.py` (BUG-1 vs SET-3/L2-4) | One hub file everybody edits | **Phase 0:** split hub files into modules with re-export shims, done by a single agent before the lanes start |
| B2 | **Semantic regression without a git conflict:** L1-3's click ordering broke L3-8's drag-lock test | Two lanes changed the behaviour of one feature from different files | One merge at a time, the full suite after each, revert to the author on failure. Every task adds a regression test for what it built |
| B3 | 5 approved out-of-scope edits (search, dock, widgets, `v08.py`, requirements.txt) | Unowned files or cross-lane needs | `docs/ownership.md` + a scope script (TOOL-1) that rejects edits outside a task's file list. Changes to another lane's file go through requests |
| B4 | Flaky tests: wall-clock dependency, popup re-entry, a DPI-sensitive test failing while QA changed scaling | Tests depend on time, the GUI or environment state | Deterministic tests. Don't run the suite while QA changes display settings. Log the flaky test name and fix it as its own task |
| B5 | 2 crash paths (native callbacks → Tk, the `tk_popup` modal loop re-entry) | Threading/GUI re-entrancy | **Only the soak test found them.** Make long soak tests part of "done", not an afterthought |
| B6 | Dark fringes on dock icons (premultiplied alpha) | Wrong alpha blending | **The human eye caught it before QA's gate.** Keep a human acceptance pass, and turn every human-found defect into an automated check (QA added a fringe detector) |
| B7 | QA false positives (resize grips left on, a radius-fitter bias, an icon detector that also flags native Windows icons) | The agents wrote their own checks, then graded themselves | Validate each detector against known-good references (native apps) before trusting a FAIL or a PASS |
| B8 | Measurement artifacts: RAM 298 vs 152 MiB, open time 1,420 vs 392 vs 31.5 ms | Cold vs warm, hidden vs visible, which process was counted | Define each metric precisely in GOAL.md (warm/cold, visible frame, which processes) |
| B9 | The criteria status table in the run log went stale while the snapshots were updated | Two places for the same truth | One source of truth: `docs/final/criteria.md`, regenerated by QA |
| B10 | The orchestrator reinterpreted criteria (D17 Mica for Settings, D20 ±1 frame tolerance) | Ambiguous criteria | Fine, but every reinterpretation must be logged as a decision and flagged in the final report for the human to accept |
| B11 | Packaging forgotten (tokens.json, new libraries missing from the portable build). The ZIP is 266 MB because of PySide6 | Nobody owned packaging | A packaging task in every phase, with a size budget in GOAL.md |

---

## 3. What worked (keep these)
- **GOAL.md**: a frozen goal with measurable pass/fail criteria and a stop rule.
- **DESIGN.md**: tokens plus a concrete depth recipe and a pixel gate, not adjectives.
- **The S1 spike**: two stacks built in parallel, compared on evidence, then a hybrid decision (D6).
- **Lanes with one owner per file**, plus a dedicated QA lane as the only screen owner.
- **A queue of 6–10 ready tasks**: workers sat idle only 2–5 minutes between tasks.
- **A decision log** instead of questions: 22 decisions made without the human.
- **One merge at a time, full suite after each, revert to the author on failure**: it caught B2 automatically.
- **Sol/Medium by default, Astra/High by exception.**
- **Phase 0 split before parallel work.**
- **Human feedback queued, not interrupting**: worked whenever it was followed.

---

## 4. Pre-flight checklist (before any autonomous run)
- [ ] GOAL.md with measurable criteria, metric definitions (B8), a stop rule and a deadline
- [ ] DESIGN.md / domain rules file, and a reference set of target images or flows
- [ ] AGENTS.md overrides: git policy, no PRs, deliverables committed in the repo, `--steer`
- [ ] CLAUDE.md autonomy brief, with the stop rule "only stop/pause stops" (A4)
- [ ] ORCHESTRATION.md: heartbeat + watchdog (A3), credit failover (A2), token budget (A12), conflict rules (B1–B4), `Get-Date` (A7)
- [ ] Phase 0 hub-file split done, `docs/ownership.md` written, the scope script in place
- [ ] Everything committed, `.gitignore` clean, project folder and default branch verified (A10)
- [ ] Accounts: check which share a workspace credit pool, and which are healthy (A2, A6)
- [ ] PC: never sleep, the app stays open, phone paired for check-ins
- [ ] Human rule: no messages to the orchestrator mid-turn, except "stop"

---

## 5. Final outcome (run stopped 4 Dec, 11:35)
`agent/integration` @ `291743e`, 248 tests passing, nothing pushed, no PRs, `main` untouched. Evidence is in `docs/final/`.

| Result | Criteria |
|---|---|
| Clean PASS (11) | 1 crops, 3 overlay glass 44/44, 3b Settings Mica, 5 radii 24/24, 8 drag/resize (0/1 px), 9 Settings off Tk, 10 CPU 0.20% / 151 MiB, 12 tests + soak, 13 recovery, 14 drag 7/7, 15 hover controls 7/7 |
| PASS only by the orchestrator's reading (3) | 4 depth recipe (dock padding 8 DIP vs 16), 7 motion (one frame of tolerance), 11 open time (274.7 ms idle, but 286–412 ms under load) |
| FAIL (2) | 2 crispness (10/44 detail sets; vs native, 19/44 icons and 33/44 text as sharp), 6 crisp icons (247/983 draws pass, 272 as sharp as native) |

**Key takeaways from the outcome:**
- **The human's #1 complaint ("I can see pixels") is only partly solved.** The fringe is fixed (52/52 icons), but sharpness against native Windows still fails. Your main pain point should be the first criterion a run attacks, not one left to the end.
- **"PASS by my reading" is a real category.** Define criteria tightly enough that the orchestrator can't redefine them (scope of padding rules, tolerance policy, load conditions for timing).
- **The orchestrator's final report was honest:** it listed its own failures (the overnight idle, the S1 idle, unrecorded token use) and every judgement call. Require this format in every final report.
- **Token usage wasn't captured** (the CLI doesn't expose it). For the next experiment, record the account usage % from the app's account screen by hand at the start and the end.
- **It stopped early (11:35) once the remaining FAILs couldn't be fixed in time.** That's a sensible use of a stop rule.
- **The human found a bug the 16 criteria missed:** in Light colour mode, widget text stays white and can't be read. QA tested light and dark *wallpapers*, but never the light *colour mode*. Lesson: the criteria must cover every user-facing setting combination (colour mode × wallpaper × scale), not just the defaults. For MOTEXA, that means every role × every main flow.

---

## 6. Applying this to MOTEXA
MOTEXA is different: a real product in its final stage, a supervisor who sees the repo, and "REAL E2E PASS" as the only proof. Adapt as follows.

**Lanes (start with 2 builders + QA, scale only if nobody idles):**
| Lane | Scope |
|---|---|
| Orchestrator (Claude) | Plans, decides, owns all shared files, reviews in batches |
| Builder 1 | Tow ecosystem: Tow Company / Tow Admin / Tow Driver / Customer |
| Builder 2 | Parts ecosystem: Parts Shop / Parts Admin / Customer + 3D accessory flow |
| QA | The only owner of the phone/emulator, the seeded database and the real test accounts. Runs the E2E flows and marks NOT TESTED / BROKEN / REAL E2E PASS |
| Later | AI diagnosis, the security pass, online payment: each as its own lane, once the above pass |

**MOTEXA's shared hotspots, the equivalent of `v08.py`, owned by the orchestrator only:**
- DB schema and migrations
- auth and role permissions
- API route registration
- app navigation
- the shared theme (black/white/graphite)
- shared API client and types

Lanes file change requests for these. Do a Phase 0 split if any of them is a single huge file.

**The "display" equivalent:** the real phone/emulator, the real backend and the real PostgreSQL data are shared resources. Only QA uses them for E2E runs. Builders verify with unit/integration tests against a local database.

**MOTEXA-specific rules for AGENTS.md:**
- Mocked tests are regression support only and never prove a feature is finished. Status is NOT TESTED / BROKEN / REAL E2E PASS.
- No refactors, architecture cleanup or redesign beyond the task, unless it's Phase 0.
- Never touch `graphify-out/`.
- Reuse the existing Meshy task. Never regenerate it (it costs credits).
- Sketchfab/Meshy use real providers in development. Mocks only in automated tests.
- Agents commit only on local `agent/*` branches. Mohannad merges `agent/integration` into `main` himself, ideally as **squash merges**, so the history the supervisor sees is his own commits.
- Flag conflicts with MOTEXA's business rules instead of guessing.

**Time expectation (from GlassDesk):** a parallel run gave about 2× the throughput of a single agent on the clock, at about 1.5–2× the tokens. The gain only shows when the infrastructure failures (A2–A5) are prevented. Those, not engineering difficulty, decided the result.
