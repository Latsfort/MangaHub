@echo off
setlocal
cd /d "%~dp0"
if not defined PORT set PORT=8787
where uv >nul 2>nul
if errorlevel 1 goto missing
uv sync --frozen --no-dev --inexact
if errorlevel 1 goto failed
where npm.cmd >nul 2>nul
if errorlevel 1 goto prebuilt
if not exist node_modules\.bin\vite.cmd (
    call npm.cmd ci
    if errorlevel 1 goto failed
)
call npm.cmd run build
if errorlevel 1 goto failed
:prebuilt
if not exist dist\index.html goto missing
".venv\Scripts\python.exe" launch.py %1
if errorlevel 1 goto failed
exit /b 0
:missing
echo Installer uv et Node.js 24 avec npm. Consulter README.md.
:failed
echo Echec du demarrage. Verifier le port et les messages ci-dessus.
pause
exit /b 1
