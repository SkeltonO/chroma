@echo off
rem FilmLab installer wrapper for Windows: runs install.ps1 with the flags given.
setlocal EnableExtensions DisableDelayedExpansion
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "FLAGS="
set "PAUSE_AT_END=0"
if "%~1"=="" set "PAUSE_AT_END=1"

:args
if "%~1"=="" goto run
if /i "%~1"=="-User" goto flag_user
if /i "%~1"=="-DryRun" goto flag_dry
if /i "%~1"=="-Uninstall" goto flag_uninstall
if /i "%~1"=="-Help" goto flag_help
echo FilmLab installer: unknown option (only -User, -DryRun, -Uninstall and -Help are accepted)
exit /b 2

:flag_user
set "FLAGS=%FLAGS% -User"
goto next
:flag_dry
set "FLAGS=%FLAGS% -DryRun"
goto next
:flag_uninstall
set "FLAGS=%FLAGS% -Uninstall"
goto next
:flag_help
set "FLAGS=%FLAGS% -Help"
:next
shift
goto args

:run
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"%FLAGS%
set ERR=%ERRORLEVEL%
if "%PAUSE_AT_END%"=="1" pause
exit /b %ERR%
