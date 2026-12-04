# BUG-1: Fatal "PyEval_RestoreThread without GIL" crash (soak blocker), PRIORITY

**Lane:** L1 (next after L1-2, because it shares `v08_shell.py`). **Model:** gpt-6.2-astra, High (concurrency). **Time box:** 2h. **Branch:** `agent/bug-gil-crash`.

## Symptom (QA L4, baseline `34b8280`)
Full visible run on Python 3.14.7. About 46s in, the process dies with exit `0xC0000409` and `Fatal Python error: PyEval_RestoreThread: ... without holding the GIL`. The main thread is in `tkinter.mainloop` (`src/v08.py:843`). Six `v08_shell.Worker.run` threads (`src/v08_shell.py:193`) are alive. QA is re-testing on `0cf10e7` (with the glass core). Ask QA (`glassdesk-v0.7-11`, via the orchestrator) for the latest crash log if you need it.

## Owns
`src/v08_shell.py`, `src/v08_media.py`, `src/v08.py` (thread/startup code only), `src/hotkeys.py`, `tests/test_threading.py` (new). Ask before touching any other file.

## Do
1. Reproduce it headlessly or off-screen: a soak harness that runs the v11 desktop with all workers active (icons, catalog, media, search index, telemetry) for ≥ 5 minutes, with no display changes.
2. Find the root cause. Candidates: Tk/Tcl or ctypes callbacks (`WNDPROC`, COM) invoked on a worker thread; `Worker.discard` or `dispose` touching Tk or HICONs off the main thread; STA COM (`CoInitializeEx(…, 2)`) pumping messages on worker threads; a Python 3.14 regression in tkinter threading.
3. Fix it at the root, in the shared Worker if that's where it is (one fix that covers every caller). If the cause is a 3.14 interpreter bug that can't be worked around safely, pin the shipped Python to the newest stable version that doesn't crash (3.13.x) and say so. That would also change PKG-1.

## Done when
- [ ] Root cause stated with evidence (a stack or minimal repro)
- [ ] A ≥ 5 minute off-screen soak with all workers runs with no crash and a flat handle/RAM trend (numbers in the report)
- [ ] A regression test for the threading invariant (for example, no Tk/ctypes-callback calls off the main thread)
- [ ] `python -m unittest discover -s tests` passes
