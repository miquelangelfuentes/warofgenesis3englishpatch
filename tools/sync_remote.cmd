@echo off
title Genesis III Git Sync Helper
cd /d "%~dp0.."

echo ===================================================
echo   Sincronitzacio de Genesis III English Patch
echo ===================================================
echo.
echo Executant: git fetch origin native-patch...
echo (Si s'obre una finestra de navegador de GitHub, accepta l'inici de sessio)
echo.

git fetch origin native-patch
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] No s'ha pogut descarregar el commit remot de GitHub.
    echo Revisa les credencials o fes 'git fetch origin' directament a la teva consola.
    echo.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [EXIT] S'han descarregat correctament els canvis remots de GitHub!
echo.
git log origin/native-patch -n 3 --oneline
echo.
pause
