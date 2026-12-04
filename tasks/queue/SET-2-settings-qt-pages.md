# SET-2: Settings Qt: the remaining 5 pages

**Lane:** L2 or L3, whichever frees up first. **Model:** gpt-6.2-sol, Medium. **Time box:** 3h. **Branch:** `agent/set-qt-pages`. **Start after:** SET-1 merged.

## Goal
Full feature parity with the Tk Settings (`src/v08.py:599–800`, `src/settings_view.py`), on the SET-1 shell.

## Owns
`src/settings_qt/**`, `tests/test_settings_qt_pages.py` (new)

## Do
Build, with the same controls and tokens as SET-1:
1. **Dock & Island:** position, autohide, thickness, icon size, spacing, island edge/alignment, media, and pin management (library, add file, add website, review similar pins, reorder, remove).
2. **Widget gallery:** a miniature per widget, show/hide, the size dialog, and lock layout.
3. **Clock:** format, seconds, date format, face, side, topmost, week start.
4. **Startup & Recovery:** startup shortcut, startup animation, suppress fullscreen, overlay hotkey, monitor, reset appearance (confirmation dialog), reset all.
5. **Search & Taskbar:** taskbar mode, search hotkey, web search, recent items. Show the hotkey collision message as an InfoBar, not raw text.

Every control saves atomically and broadcasts `GlassDesk.SettingsChanged` (SET-1 mechanism). Dialogs are QML dialogs styled with tokens, not native Tk or Win32 message boxes.

## Done when
- [ ] Every key that the Tk Settings edits (list them from `src/v08.py`) has a Qt control. The table is in your report.
- [ ] Off-screen grabs of each page at DPR 1.0/1.5/2.0 in `docs/evidence/SET-2/`
- [ ] Unit tests: every control maps to its key and range, and the pin operations round-trip
- [ ] `python -m unittest discover -s tests` passes
