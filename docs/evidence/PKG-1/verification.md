# PKG-1 portable build verification

Windows x64 build 26300, CPython 3.14.7. The default build produced
`GlassDesk-v1.1-Portable-x64.zip` at 265,915,420 bytes (253.6 MiB).

- [x] `test_v11_launches_headlessly` built the ZIP with no positional arguments,
  extracted it into a temporary directory with spaces in the path, and ran both
  the bundled Python v11 entry point and `GlassDesk.exe --help` from a separate
  working directory. Both returned exit code 0. The Python entry point
  identified itself as GlassDesk v1.1.
- [x] `test_tokens_and_composition_wheels_are_bundled` compared the extracted
  token file byte for byte with the source and verified the pinned WinRT
  distribution metadata. Bundled Python imported v11 and the native WinRT
  projections and initialized Tcl. The process used only import paths inside
  the extract, with the host Python removed from PATH and deliberately invalid
  or external Python environment settings.
- [x] `test_settings_loads_qml_with_bundled_qt` verified that the Windows Qt
  platform plugin shipped, ran the extracted Settings module's help command,
  and loaded the Settings QML root through bundled PySide6 with the off-screen
  platform. The window stayed hidden.
- [x] `python -m unittest discover -s tests` passed all 148 tests in 59.891 seconds.

QA still needs to launch the ZIP on a separate Windows machine without Python,
verify that the dock and glass surfaces appear, open Settings from the dock
and check that a preference change reaches the overlay. Check safe launch and
the Ctrl+Alt+Shift+G taskbar recovery shortcut. This run used no display scaling
or wallpaper changes and captured no on-screen screenshots.

Building requires full x64 CPython with Tcl/Tk and pip, a wheel source for the
pinned dependencies, and the Windows .NET Framework C# compiler. The smoke
test simulates a machine without the repo through extraction and interpreter
isolation. It ran on the build host.
