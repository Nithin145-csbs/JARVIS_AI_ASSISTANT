@echo off
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Setup complete. Install Ollama and pull qwen2.5:3b, then run start.bat.
pause
exit /b 0
:fail
echo Setup failed. Install 64-bit Python 3.11 from python.org and retry.
pause
exit /b 1
