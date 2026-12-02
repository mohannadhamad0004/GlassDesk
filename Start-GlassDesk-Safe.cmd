@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 src\glassdesk.py --no-win-key
  if errorlevel 1 pause
  exit /b
)
where python >nul 2>nul
if not errorlevel 1 (
  python src\glassdesk.py --no-win-key
  if errorlevel 1 pause
  exit /b
)
echo Python 3.10 or newer is required. Install from https://www.python.org/downloads/windows/ and enable Tcl/Tk.
pause
