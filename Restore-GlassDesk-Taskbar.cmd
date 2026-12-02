@echo off
setlocal
if exist "%~dp0GlassDesk.exe" (
    start "" "%~dp0GlassDesk.exe" --restore-taskbar
) else (
    py -3 -B "%~dp0src\v09.py" --restore-taskbar
)
