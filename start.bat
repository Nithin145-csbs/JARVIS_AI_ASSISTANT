@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" goto missing
".venv\Scripts\python.exe" -I -B -c "import sys" >nul 2>&1
if errorlevel 1 goto broken
".venv\Scripts\python.exe" main.py
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" pause
exit /b %APP_EXIT%

:missing
echo Run setup.bat first.
pause
exit /b 1

:broken
echo This .venv points to an unavailable Python. Rename .venv to .venv-old and run setup.bat.
pause
exit /b 1
