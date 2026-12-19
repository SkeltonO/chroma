@echo off
rem FilmLab installer wrapper for Windows: runs install.ps1 with the flags given.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set ERR=%ERRORLEVEL%
if "%~1"=="" pause
exit /b %ERR%
