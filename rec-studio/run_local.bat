@echo off
rem ============================================================
rem  Quick run of REC/Studio WITHOUT Docker (Flask dev server)
rem  Double-click this file. Site opens at http://127.0.0.1:8000
rem ============================================================
cd /d "%~dp0app"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python is not installed or not in PATH.
  echo Download it from https://www.python.org/downloads/
  echo IMPORTANT: check the box "Add python.exe to PATH" during install,
  echo then run this file again.
  echo.
  pause
  exit /b 1
)

echo Installing dependencies (first run takes a minute)...
python -m pip install --quiet flask werkzeug

set "DB_PATH=%~dp0data\studio.db"

echo.
echo Starting REC/Studio at http://127.0.0.1:8000
echo Login: admin  Password: rec-studio-2026
echo Press Ctrl+C to stop the server.
echo.
start "" cmd /c "timeout /t 5 >nul & start http://127.0.0.1:8000"
python app.py
