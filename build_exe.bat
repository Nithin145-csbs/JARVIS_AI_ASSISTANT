@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m pip install pyinstaller
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --windowed --name JARVIS --collect-all faster_whisper --collect-all ctranslate2 --collect-all pyttsx3 --collect-all sounddevice --collect-all _sounddevice_data --collect-all openwakeword --collect-all onnxruntime --hidden-import=pyttsx3.drivers.sapi5 --hidden-import=win32com.client --hidden-import=pythoncom --hidden-import=pywintypes --hidden-import=comtypes.client main.py
if errorlevel 1 goto fail
echo Experimental package built in dist\JARVIS. Test all features before use.
pause
exit /b 0
:fail
echo Packaging failed. Use start.bat instead.
pause
exit /b 1
