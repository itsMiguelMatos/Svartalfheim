@echo off
setlocal
cd /d "%~dp0"
if not defined FORJA_HOME set "FORJA_HOME=D:\Forja"
if not exist "%FORJA_HOME%\runtime\Scripts\python.exe" (
    echo Execute INSTALAR.cmd primeiro.
    pause
    exit /b 1
)
"%FORJA_HOME%\runtime\Scripts\python.exe" "%~dp0scripts\install_image_engine.py"
if errorlevel 1 echo Instalacao do motor de referencia falhou. Leia o erro acima.
pause
