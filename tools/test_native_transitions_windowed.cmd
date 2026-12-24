@echo off
title Genesis III Native Transition Test (Windowed)
echo Iniciant el banc de proves de Genesis III en mode finestra...

set "PS_SCRIPT=%~dp0test_native_transitions.ps1"
if not exist "%PS_SCRIPT%" (
    echo [ERROR] Could not find test_native_transitions.ps1 next to this script.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -Windowed -DirectDrawCompat %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo Hi ha hagut un error executant el banc de proves.
    pause
)
