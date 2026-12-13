@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1
if /i "%~1"=="--help" goto help
echo Chimster - Windows setup
echo Installs into .venv in this folder and adds a Start Menu shortcut for your account.
echo Keep the entire extracted folder. No administrator access is normally required.
if not exist "chimster\__main__.py" goto missing_source
if exist ".venv\Scripts\python.exe" goto check_venv
call :select_python
if errorlevel 1 goto need_python
%PY% -m venv ".venv" || goto failed
:check_venv
".venv\Scripts\python.exe" -c "import tkinter, sys; assert sys.maxsize > 2**32 and sys.version_info[:2] in ((3,11),(3,12))" || goto invalid_venv
".venv\Scripts\python.exe" -m pip install ".[windows-runtime]" || goto failed
:shortcut
set "ENDA_SETUP_ROOT=%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Chimster.lnk')); $s.TargetPath=Join-Path $env:ENDA_SETUP_ROOT 'LAUNCH-WINDOWS.cmd'; $s.WorkingDirectory=$env:ENDA_SETUP_ROOT; $s.Save()"
if errorlevel 1 echo WARNING: Could not create a Start Menu shortcut. Use LAUNCH-WINDOWS.cmd instead.
echo Setup complete. Starting the application...
call "%~dp0LAUNCH-WINDOWS.cmd"
exit /b %errorlevel%
:select_python
py -3.12 -c "import tkinter, sys; assert sys.maxsize > 2**32 and sys.version_info[:2] in ((3,11),(3,12))" >nul 2>&1 && (set "PY=py -3.12" & exit /b 0)
py -3.11 -c "import tkinter, sys; assert sys.maxsize > 2**32 and sys.version_info[:2] in ((3,11),(3,12))" >nul 2>&1 && (set "PY=py -3.11" & exit /b 0)
python -c "import tkinter, sys; assert sys.maxsize > 2**32 and sys.version_info[:2] in ((3,11),(3,12))" >nul 2>&1 && (set "PY=python" & exit /b 0)
exit /b 1
:need_python
echo Python 3.12 x64 (or 3.11 x64) is required. Install from https://www.python.org/downloads/windows/ with Tcl/Tk and the Python Launcher.
where winget >nul 2>&1 || goto failed
choice /C YN /N /M "Install Python 3.12 using Windows Package Manager? [Y/N] "
if errorlevel 2 goto failed
winget install --id Python.Python.3.12 --exact --scope user --accept-package-agreements --accept-source-agreements || goto failed
echo Setup must be reopened to detect updated PATH. Close this window and run INSTALL-WINDOWS.cmd again.
pause
exit /b 0
:invalid_venv
echo Existing .venv is invalid. Close the application, remove only the .venv folder, then run setup again.
goto failed
:missing_source
echo The full application source folder is required. Download the complete ZIP and extract all files.
goto failed
:failed
echo Setup did not finish. See any errors above; correct the problem and run INSTALL-WINDOWS.cmd again.
pause
exit /b 1
:help
echo Chimster Windows setup: run INSTALL-WINDOWS.cmd in the fully extracted source folder.
echo Uses Python 3.11 or 3.12 x64, creates .venv, and adds a Start Menu shortcut.
exit /b 0
