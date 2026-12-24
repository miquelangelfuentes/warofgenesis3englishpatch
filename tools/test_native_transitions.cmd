@echo off
title Genesis III Native Transition Test
echo Iniciant el banc de proves de Genesis III...

set "PS_SCRIPT=%~dp0test_native_transitions.ps1"
if not exist "%PS_SCRIPT%" (
    echo [ERROR] Could not find test_native_transitions.ps1 next to this script.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo Hi ha hagut un error executant el banc de proves.
    pause
)
