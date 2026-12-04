# PKG-1: Portable build ships everything v2 needs

**Lane:** whichever builder frees up first (not QA). **Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/pkg-portable`. **Start after:** L1-1 merged (it adds the WinRT/composition dependencies).

## Owns
`tools/build_portable.py`, `tools/PortableLauncher.cs`, `requirements*.txt` at the repo root (except `requirements-settings.txt`, which belongs to SET-1), `tests/test_portable_build.py` (new)

## Do
1. Ship `contracts/tokens.json` and every Python package the composition glass path needs (the WinRT projection packages L1-1 uses). Pin their versions in `requirements.txt`.
2. Ship the Settings Qt app (`src/settings_qt/`) with PySide6 once SET-1 has merged. Until then, leave a clearly marked hook so it can be added later.
3. The portable zip launches v2 from a clean extract on a machine without the repo (simulate with a temp folder and an isolated Python).

## Done when
- [ ] `python tools/build_portable.py` produces the zip, and a test extracts it to a temp dir and imports/launches `v11` headless (no window shown, exits cleanly)
- [ ] `contracts/tokens.json` and the WinRT packages are present in the zip (test asserts it)
- [ ] `python -m unittest discover -s tests` passes
