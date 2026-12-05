@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m pip install -r requirements-wake.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -c "from openwakeword.utils import download_models; download_models()"
if errorlevel 1 goto fail
echo Wake word installed. Enable Hey JARVIS under Settings.
pause
exit /b 0
:fail
echo Optional wake-word install failed. Click-to-talk is still available.
pause
exit /b 1
