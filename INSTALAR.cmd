@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\install.ps1"
if errorlevel 1 echo Instalacao falhou. Consulte D:\Forja\install.log.
pause
