@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv\Scripts\python.exe
  echo Please check this folder or create the Python virtual environment first.
  pause
  exit /b 1
)

echo Starting Viney Windows Batch App...
echo Browser will open the local app URL automatically.
echo Close this window to stop the local app.
echo.

".venv\Scripts\python.exe" ".\viney_windows_app.py" --port 8765

echo.
echo App exited.
pause
