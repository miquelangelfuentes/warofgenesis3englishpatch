@echo off
title Genesis III Native Transition Test (Locale Emulator)
echo Iniciant el banc de proves de Genesis III amb Locale Emulator...

set "PS_SCRIPT=%~dp0test_native_transitions.ps1"
if not exist "%PS_SCRIPT%" (
    echo [ERROR] Could not find test_native_transitions.ps1 next to this script.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -UseLocaleEmulator %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo Hi ha hagut un error executant el banc de proves.
    pause
)
