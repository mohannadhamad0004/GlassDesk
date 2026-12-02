@echo off
setlocal
if exist "%~dp0GlassDesk.exe" (
    start "" "%~dp0GlassDesk.exe" --safe %*
) else (
    py -3 -B "%~dp0src\v10.py" --safe %*
)
