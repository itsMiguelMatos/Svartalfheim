@echo off
cd /d "%~dp0"
"D:\Forja\runtime\Scripts\python.exe" install_image_engine.py
if errorlevel 1 echo Instalacao do motor de referencia falhou. Leia o erro acima.
pause
