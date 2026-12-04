# BUG-7: Flaky `test_popup_reentry.test_search_hotkey_and_modal_hover`

**Model:** gpt-6.2-sol, Medium. **Time box:** 30m. **Branch:** `agent/bug-flaky-popup`.

## Symptom
It errored once in the full suite at 10:01 (merging PKG-2, which only touched portable tests), then passed twice. This likely depends on timing or a desktop while QA owns the display and other workers run private desktops.

## Owns
`tests/test_popup_reentry.py` only (ask before touching product code).

## Do
Loop the test 100× under load (run the full suite in parallel). Capture the error. Make it deterministic: step the queue/menu loop explicitly, use its own private desktop, or wait on an event instead of wall-clock time. Keep the crash assertion.

## Done when
- [ ] Root cause stated. 100/100 isolated runs plus 3 full suites pass
- [ ] Before done: merge the latest `agent/integration`, commit, `python tools/premerge_scope.py agent/bug-flaky-popup tasks/queue/BUG-7-flaky-popup.md`
