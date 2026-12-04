# BUG-6: Second GIL abort path through `tk_popup` (soak blocker)

**Lane:** L1 (after P0). **Model:** gpt-6.2-astra, High (concurrency; BUG-1 needed High). **Time box:** 1h. **Branch:** `agent/bug-popup-gil`. **Start after:** P0 merged (the file names change).

## Symptom (QA L4-3, soak on `6ffe739`, after BUG-1)
60s into the visible soak: CPython 3.14.7 aborts in `PyEval_RestoreThread` with a NULL thread state, exit `0xC0000409`. The main-thread path: `poll_hotkeys` → `v09_search.context` → `v08_dock.popup` → `tkinter.tk_popup`. `tk_popup` runs Windows' modal menu loop (`TrackPopupMenu`), which dispatches messages to the ctypes `WNDPROC`s of the native surfaces **inside** Tk's call, the same re-entry class BUG-1 fixed for `after()`. Logs: QA run under `docs/qa/` (ask the orchestrator for the path).

## Owns
`src/desktop_hotkeys.py`, `src/v09_search.py` (context menu entry **and** its query worker hand-off), `src/v08_dock.py` (`popup` only), `src/v08_native.py` (WNDPROC dispatch guard only), `tests/test_popup_reentry.py` (new)

## Second abort to cover (QA, dbe7a12 perf run)
The same `PyEval_RestoreThread` abort happened with the main thread in the Tk mainloop while a Search query ran on a worker. Find every remaining path where a non-Tk thread or a native callback reaches Tk (or the reverse), not just `tk_popup`. Fix them all through the BUG-1 UI queue.

## Do
Reproduce it with BUG-1's private-desktop harness (a hotkey opens the search context menu while the surfaces receive messages). Fix it at the root, and choose one:
(a) never call `tk_popup` from a native-callback-originated path: queue it onto the Tk thread through the BUG-1 UI queue and run it outside any WNDPROC frame; and/or
(b) make native `WNDPROC`s that re-enter during a modal Tk loop do the minimum (paint/hit-test only) and queue everything else.
If MENU-1 (glass popup menus without `tk.Menu`) is the cleaner fix, say so and stop; the orchestrator will reprioritise.

## Done when
- [ ] The repro crashes before and passes after (regression test)
- [ ] A 10-minute off-screen soak with repeated hotkey → context-menu cycles exits cleanly
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit

