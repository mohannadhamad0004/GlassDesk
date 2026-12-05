# QA-F: final acceptance on product head dcd8570

**Time box:** 1.5h. **Branch:** `agent/v3-qa-f`. QA lane: the only process using the real display (V9: never stop the user's own GlassDesk; V14: never ask Mohannad, use synthetic SendInput and handle foreground yourself; V15: no tolerance changes; restore the desktop afterwards and verify it).

## Context
Read `tasks/v3/README.md`, `tasks/v3/QA-F2-final-rerun.md` and `tasks/v3/QA-D-dock-recheck.md` (the probes, the V16 metric, the restore steps), and `docs/final/criteria.md` (QA-D's latest table). The QA harness is in `tools/qa/` (QA-D's probes are merged: levels, the size-aware follow-up, island geometry, soak, collateral). Previous evidence: `docs/final/v3-9390876/`, `docs/final/v3-8cd5c30/`, `docs/final/v3-a720d35/` (the a720d35 soak also passed: `%TEMP%/glassdesk-qa-d-a720d35-116/soak/soak.json`, +0.10 MiB/min, 0 failures; copy it into `docs/final/v3-a720d35/soak/` if it isn't committed).

The product diff since 9390876 is limited to `src/island_host.py`, `src/island_panels/levels.py`, `src/system_levels.py` (I1-P3, ISL-M, I1-P4). Rows C1-C4, C7, C8, C10 and the dock notes carry from 9390876; cite them with that note.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`, `docs/evidence/QA-F/**`

## Check on dcd8570 (same probes and bounds as QA-D)
1. **C5 in full:** the 30-press matrix (first-after-start, after-hide, mid-morph) and the **size-aware same-direction follow-up** (two quick presses; the 2nd response <= 150 ms), all <= 150 ms; the last-key 1.5 s hide; bar tracking; WMI brightness.
2. **Island/motion:** the island geometry open/close morph (120-180 ms; the 196.7 ms comparison), C6 pill/notch round trips, C9 stack fan, the Clock v2 motion row, C12 (idle CPU, RAM, 10 warm hotkey opens).
3. **C11:** the full suite and the 30-minute visible soak on dcd8570.
4. Finalize `docs/final/criteria.md` pinned to dcd8570: one row per GOAL criterion (C11 = v2 regression + tests + soak), the "Mohannad dock notes 1-4" row, and the judgement-calls column (V10, V11, V13b, V16, D4, V26 Search memory 181.9 MiB accepted, V28 transmission method).

## Done when
- [ ] Each item PASS/FAIL with raw values and evidence; commit early (accounts have run out of credits mid-run)
- [ ] The desktop restored and verified; the scope check passes. Local commits only
