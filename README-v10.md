# GlassDesk v1.0

Extract the Windows x64 portable archive and open **GlassDesk.exe**. The application uses the bundled Python and Tcl/Tk runtime. Keep the `runtime` and `src` folders beside the executable. Use **Start-GlassDesk-v10-Safe.cmd** to open Settings with solid surfaces and taskbar management disabled.

v1.0 uses your existing `%LOCALAPPDATA%\GlassDesk\settings-v09.json` profile. If that profile is missing, the v0.9 migration reads earlier pins and preferences. Exit earlier GlassDesk instances before starting v1.0.

## What changed

- Slim 54-DIP dock with a reflective edge, consistent icon spacing, subtle app indicators, and a separate search and clock group.
- Compact island with rounded artwork, a larger media title, a highlighted play control, and a grouped performance strip.
- Acrylic Search with a larger entry field, compact result rows, and a panel that sizes to the number of results.
- Shared glass edge across the widgets, calmer calendar and performance styling, and a six-section Settings sidebar.

The three native taskbar modes, existing shortcuts, motion preferences, pins, media options, and widget layouts carry forward. See [the v0.9 guide](README-v09.md) for Search and taskbar controls and [the v0.8 guide](README-v08.md) for the other features.

## Recovery

Choose **Windows Default** in Settings under **Search & Taskbar** to disable taskbar management. Press **Ctrl+Alt+Shift+G** or run **Restore-GlassDesk-Taskbar.cmd** from the extracted folder to restore the saved taskbar state. Use safe mode if you need to troubleshoot. If startup points at an earlier copy, turn startup off and back on from Settings in the new copy to update its path.

## Verification limits

The Windows validation used disposable profiles, owned test windows, and synthetic artwork. It covered desktop rendering, search dispatch and launch of an owned test app, sampled island animation, independent visibility, widget layout persistence, and simulated taskbar recovery. Live Explorer taskbar hiding, physical Windows-key chords, mixed-DPI or multi-monitor behavior, Store activation, and third-party media transport remain unverified. The notifications panel continues to show GlassDesk notices.

Build from a Windows x64 Git checkout with `py -3 -B tools/build_portable.py GlassDesk-v1.0-Portable-x64.zip --version 1.0`. Run the tests with `py -3 -B -m unittest discover -s tests -v`.
