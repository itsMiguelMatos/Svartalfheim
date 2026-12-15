@echo off
setlocal
cd /d "%~dp0"
if not defined FORJA_HOME set "FORJA_HOME=D:\Forja"
if exist "%FORJA_HOME%\runtime\Scripts\pythonw.exe" if exist "%~dp0desktop\node_modules\three\build\three.module.js" (
    start "" "%FORJA_HOME%\runtime\Scripts\pythonw.exe" "%~dp0desktop.py"
    exit /b 0
)
if exist "%FORJA_HOME%\dist\Forja3D\Forja3D.exe" (
    start "" "%FORJA_HOME%\dist\Forja3D\Forja3D.exe"
    exit /b 0
)
echo Execute INSTALAR.cmd primeiro.
pause
