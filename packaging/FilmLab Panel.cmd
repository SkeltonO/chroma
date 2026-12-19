@echo off
cd /d "%~dp0"
py -3 -m filmlab panel
if errorlevel 1 pause
