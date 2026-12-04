# BUG-3: Flaky legacy dock-animation test (test_v04)

**Lane:** whichever builder frees up first (not QA). **Model:** gpt-6.2-sol, Medium. **Time box:** 45m. **Branch:** `agent/bug-flaky-v04`.

## Symptom
`python -m unittest discover -s tests` intermittently fails one test in `tests/test_v04.py` (the dock animation). It failed once at merge `0dfcc32`, then passed 4 times in a row. Criterion 12 needs a reliably green suite.

## Owns
`tests/test_v04.py` only (and the code under test **only** if the flake is a real timing bug; ask first).

## Do
Run the test 50× in a loop and capture the failure. Remove the dependency on wall-clock timing (inject a clock or step the animation deterministically). Don't delete the assertion.

## Done when
- [ ] Root cause stated
- [ ] 200 consecutive runs of that test pass, plus the full suite 5× in a row
