@echo off
rem ============================================================
rem  Запуск отправки работы на GitHub (ПЗ 79-80)
rem  Запускается двойным кликом; вызывает setup_github.ps1
rem ============================================================
chcp 65001 >nul
echo.
echo REC/Studio: раскладка файлов аудита и отправка на GitHub
echo.

if exist "%~dp0setup_github.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_github.ps1" %*
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "setup_github.ps1" %*
)

echo.
pause
