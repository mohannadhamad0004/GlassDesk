# GlassDesk v0.8

Run `Start-GlassDesk-v08.cmd` on Windows 11 with Python and Tcl/Tk from the Python installer. Close other GlassDesk versions first. Use the **GD** edge button or the GlassDesk tray icon to show or hide the overlays. Right-click either to open Settings, control individual surfaces, or exit. The default keyboard shortcut is Ctrl+Alt+G.

GlassDesk v0.8 uses a separate `%LOCALAPPDATA%\GlassDesk\settings-v08.json` file. On first launch it reads v0.7 preferences and pins from `settings.json`. Imported pins keep their order. The v0.7 launchers still read their original file.

The dock, island, and widgets each render their contents into their own Win32 window. Acrylic is optional. It uses a Windows accent policy that can change between Windows releases. GlassDesk falls back to solid when the API is unavailable or rejected, Windows transparency is disabled, high contrast is active, or safe mode is selected. Windows chooses the acrylic corner shape. The full radius setting is available in solid mode.

Use `Start-GlassDesk-v08-Safe.cmd` to start with solid surfaces and open Settings. Use `--settings <path>` with either v0.8 launcher for a disposable profile.

Run the regression suite with `py -3 -B -m unittest discover -s tests -v`.
