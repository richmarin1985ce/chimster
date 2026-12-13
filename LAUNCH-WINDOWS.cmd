@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1
if /i "%~1"=="--help" goto help
if not exist ".venv\Scripts\python.exe" goto needs_setup
".venv\Scripts\python.exe" -m chimster ui
set "APP_EXIT=%errorlevel%"
if not "%APP_EXIT%"=="0" pause
exit /b %APP_EXIT%
:needs_setup
echo Run INSTALL-WINDOWS.cmd first to install or repair the application prerequisites.
pause
exit /b 1
:help
echo Chimster: run INSTALL-WINDOWS.cmd once, then LAUNCH-WINDOWS.cmd to open the desktop app.
exit /b 0
