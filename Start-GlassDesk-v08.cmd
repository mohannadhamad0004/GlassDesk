@echo off
setlocal
py -3 -B "%~dp0src\v08.py" %*
if errorlevel 1 pause
