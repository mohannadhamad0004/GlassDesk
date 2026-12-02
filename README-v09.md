# GlassDesk v0.9

Extract the Windows x64 portable ZIP and open **GlassDesk.exe**. Keep `src` and `runtime` beside it. Python and Tcl/Tk are bundled. From a source checkout, use **Start-GlassDesk-v09.cmd**. Exit any earlier GlassDesk version before opening this one. If an earlier version starts at Windows sign-in, disable that version's startup option before enabling v0.9 startup.

The first v0.9 launch reads the v0.8 profile without editing it. If no v0.8 profile exists, v0.9 can import v0.7 preferences. The new profile is `%LOCALAPPDATA%\GlassDesk\settings-v09.json`. See [the v0.8 guide](README-v08.md) for the dock, island, widgets, themes, and other inherited controls.

## Windows taskbar

In **Settings > Search & Taskbar**, choose **Windows Default**, **Auto-hide Windows Taskbar**, or **GlassDesk Only**. Windows Default preserves your current Windows taskbar behavior. Auto-hide temporarily uses the native Windows auto-hide setting. GlassDesk Only also hides Explorer's primary and secondary taskbar windows. Explorer stays in service.

Use **Ctrl+Alt+Shift+G**, **Restore Windows taskbar** in the tray menu, or **Restore-GlassDesk-Taskbar.cmd** to restore the original state and switch to Windows Default. The external recovery launcher works when the main app is closed. Safe mode keeps taskbar management off. Alternate profiles cannot start taskbar management.

A separate watchdog writes the recovery journal before requesting a change, then restores the saved state when GlassDesk exits or its connection closes. The journal remains available if Explorer cannot confirm restoration. If the app and watchdog both stop unexpectedly, run the recovery launcher after Explorer returns. **Restore-Taskbar-Settings.cmd** opens the native Windows taskbar settings if manual recovery is needed.

## Universal Search

Click the dock magnifier or press **Ctrl+Alt+F**. The shortcut can be changed or disabled in **Settings > Search & Taskbar**. Use the arrow keys to navigate, Enter to open, and Escape to dismiss. Right-click a result for actions that apply to it.

Search includes pins, installed desktop and Store applications, common Windows settings pages, files and folders in the local Windows index, recent shortcuts if enabled, and typed websites. The panel can suggest a web query if you enable **Offer web search**. Selecting that web result opens the browser and sends the query to the search engine. While you type, processing remains on the device. The app does not walk the filesystem when the index is disabled or unavailable.

## Verification and limitations

The Windows desktop check used an isolated v0.9 profile and an owned synthetic backdrop. It verified the dock search button, native search field, Escape, registered-hotkey message dispatch, arrow navigation, and launch and dismissal for an owned test executable. The panel became visible in about 51 ms. Direct local index queries took about 0.94 s cold and 83–87 ms warm on that host.

The watchdog restored simulated primary and secondary taskbars on normal exit, after forced termination of its owner process, and on an emergency signal. Changing the real Windows taskbar, live mixed-DPI and multi-monitor taskbar behavior, and physical keyboard chords still need live verification. Store catalog discovery and icon resolution have been exercised. Live Store app launching and foreground switching remain unverified.

The release is unsigned. To check the suite, run `py -3 -B -m unittest discover -s tests -v`. To rebuild from a Windows x64 checkout, run `py -3 -B tools/build_portable.py GlassDesk-v0.9-Portable-x64.zip --version 0.9 --source GlassDesk-v0.9-source.zip`.

- [Microsoft's Windows Search index documentation](https://learn.microsoft.com/windows/win32/search/using-sql-and-aqs-to-query-the-index)
- [Microsoft's taskbar state API documentation](https://learn.microsoft.com/en-us/windows/win32/shell/abm-getstate)
