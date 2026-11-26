@echo off
cd /d "%~dp0"
if not exist ".shorts_venv\Scripts\pythonw.exe" (
  echo Run Install_Auto_Detection.bat first.
  pause
  exit /b 1
)
".shorts_venv\Scripts\python.exe" -c "import cv2, tkinter" >nul 2>nul
if errorlevel 1 (
  echo Dependencies missing. Run Install_Auto_Detection.bat again.
  pause
  exit /b 1
)
start "" "%~dp0.shorts_venv\Scripts\pythonw.exe" "%~dp0streamer_shorts_v2.py"
