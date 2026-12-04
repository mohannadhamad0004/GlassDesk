# PKG-2 portable build verification

- ZIP: `C:/Users/mohan/.ao/data/artifacts/glassdesk-v0.7-55/GlassDesk-v1.1-Portable-x64.zip`
- Integration commit: `a9c8b99be97aa187c0e3e91e52d65ac67e8a9050` (from the archive's `BUILD.txt`)
- Build host: Windows x64, CPython 3.14.7
- Size: 265,949,240 bytes (253.63 MiB), 4,662 entries
- SHA-256: `d9ceadc6c5a5d2f47aa90a584e606b91464f0f55f7001d193134743375429b70`

## File checklist

- [x] `src/app_startup.py`
- [x] `src/config.py`, `src/config_legacy.py`, `src/config_paths.py`
- [x] `src/desktop_common.py`, `src/desktop_core.py`, `src/desktop_dock.py`, `src/desktop_hotkeys.py`, `src/desktop_island.py`, `src/desktop_settings.py`, `src/desktop_taskbar.py`, `src/desktop_tray.py`, `src/desktop_windows.py`
- [x] All 35 tracked files under `src/settings_qt/`, including `qml/SettingsWindow.qml`
- [x] `contracts/tokens.json`
- [x] WinRT media projection at `runtime/Lib/site-packages/winrt/windows/media/control/__init__.py`
- [x] The archive contains no `v08_media.ps1` entry.

All listed source, Settings, and contract files matched the worktree byte for byte after extraction. The ZIP integrity check also passed.

## Clean-extraction smoke tests

Each process ran from a temporary working directory outside the extraction with a Windows-only `PATH`. The bundled interpreter stayed isolated even with external `PYTHONPATH` and `PYTHONHOME` values set.

| Check | Result |
| --- | --- |
| `GlassDesk.exe --help` | Exit 0 |
| `runtime/python.exe src/v11.py --help` | Exit 0 and displayed `GlassDesk v1.1` usage |
| Headless `import v11` | Exit 0 and resolved to the extracted `src/v11.py` |
| Import `GlobalSystemMediaTransportControlsSessionManager` | Exit 0 and resolved to the bundled WinRT media projection |

The smoke checks cover package layout and startup imports. Live desktop rendering and media sessions were outside this headless check.
