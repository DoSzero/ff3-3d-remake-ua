@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (py -3 installer.py uninstall %* & pause & exit /b)
where python >nul 2>nul && (python installer.py uninstall %* & pause & exit /b)
echo Python 3 is required. Download it from https://www.python.org/downloads/windows/
pause
