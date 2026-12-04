# BUG-4: GDI handle growth during the soak (+1.8 handles/min)

**Lane:** L1 (after BUG-2). **Model:** gpt-6.2-sol, Medium. **Time box:** 1h30. **Branch:** `agent/bug-gdi-trend`. **Start after:** BUG-1 merged (re-measure first, because the crash may have hidden or caused it).

## Symptom
QA baseline `0cf10e7`, `docs/qa/baseline/logs/soak-samples.jsonl`: GDI objects grew at +1.813/min over 22 minutes. That's about 54 handles in 30 minutes, which would fail "no leak trend" (criterion 12).

## Owns
`src/v08_shell.py` (icon/HICON lifetime only), `tests/test_gdi_lifetime.py` (new). **Not** `v08_native.py` (DRIFT-1 owns it now): if the leak is there, report the exact create/delete pair and stop.

## Do
Run the off-screen soak (BUG-1's harness) for 10 minutes on the current head with BUG-1 merged, sampling `GetGuiResources(GR_GDIOBJECTS)`. If the trend persists, bisect by surface (hide widgets one by one) and fix the leaking create/delete pair (fonts per paint, brushes, DIB sections on resize, HICONs from L1-2's LRU, DWM thumbnails).

## Done when
- [ ] A 10-minute off-screen soak shows a GDI slope ≤ 0.2/min (numbers in the report), or a report showing the trend is gone after BUG-1
- [ ] A regression test asserting create/delete balance for the fixed path
- [ ] `python -m unittest discover -s tests` passes

