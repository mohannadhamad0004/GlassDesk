# QA-V2: Classify the v2-gate discrepancies + the brightness key (QA lane, sole display owner)

**Time box:** 1h. **Branch:** `agent/v3-qa-v2`.

## Owns
`tools/qa/**` (except `tools/premerge_scope.py`), `tests/test_qa_tools.py`, `docs/qa/**`, `docs/final/**`

## Do (V9: never stop PID 26964; V14: never ask Mohannad; restore everything)
1. QA-F's v2-gate rerun on 68ee7c8 (`docs/final/v3-68ee7c8/`) "flagged multiple regressions". For **each** flagged v2 row: compare it against the v2 final evidence (`agent/integration-v2` `docs/final/`) and the v3 baseline (`docs/qa/v3-baseline-a2748dc/`), and classify it as **observer/harness gap** (fix the observer, with a test) or **real v2 regression** (crop + exact repro + likely file). Re-run the fixed observers on the current `agent/integration` head.
2. **C5 brightness key:** try a real hardware brightness key path (`keybd_event` with `VK_BRIGHTNESS` doesn't exist; use the laptop's Fn keys only if a `SendInput` scan code reaches them, or the `WmiMonitorBrightnessEvent` from the Windows quick-settings slider via UI Automation). If no programmatic path exists, document that and capture the popup from the quick-settings slider instead. Restore 76%.

## Done when
- [ ] `docs/qa/v3-v2-classify/summary.md`: a table of every flagged v2 row → gap/regression + evidence. Fix tasks are named for the real regressions (the orchestrator creates them)
- [ ] The C5 brightness evidence or a documented limitation
- [ ] `tasks/v3/README.md` §6
