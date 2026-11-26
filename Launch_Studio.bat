@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 "%~dp0streamer_shorts.py"
  exit /b
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0streamer_shorts.py"
  exit /b
)
echo Python 3 with Tkinter is required. Install Python from python.org and retry.
pause
