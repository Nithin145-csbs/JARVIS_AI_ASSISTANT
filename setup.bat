@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "VENV_PY=.venv\Scripts\python.exe"
set "CHECK=import struct, sys; sys.exit(not (sys.version_info[:2] in ((3, 11), (3, 12)) and struct.calcsize('P') == 8))"

if not exist ".venv" goto find_python
"%VENV_PY%" -I -B -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto install
echo The existing .venv is broken or uses an unsupported Python version.
echo Rename .venv to .venv-old and run setup.bat again. Your JARVIS data is stored separately.
pause
exit /b 1

:find_python
py -3.12 -I -B -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto create_312
py -3.11 -I -B -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto create_311
python -I -B -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto create_path
echo Install 64-bit Python 3.11 or 3.12 and add it to PATH or enable the Python launcher.
goto fail

:create_312
py -3.12 -m venv .venv
if errorlevel 1 goto fail
goto install

:create_311
py -3.11 -m venv .venv
if errorlevel 1 goto fail
goto install

:create_path
python -m venv .venv
if errorlevel 1 goto fail

:install
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Setup complete. Install Ollama and pull qwen2.5:3b, then run start.bat.
pause
exit /b 0

:fail
echo Setup did not complete. See the error above.
pause
exit /b 1
