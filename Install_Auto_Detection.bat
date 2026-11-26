@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv .shorts_venv
) else (
  python -m venv .shorts_venv
)
if errorlevel 1 goto fail
".shorts_venv\Scripts\python.exe" -m pip install "opencv-python>=4.8,<5"
if errorlevel 1 goto fail
echo Setup complete. Double-click Launch_Auto_Shorts.bat.
pause
exit /b 0
:fail
echo Setup failed. Check your Python installation and internet connection.
pause
exit /b 1
