@echo off
cd /d "%~dp0"
setlocal
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>&1
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto erro
)
".venv\Scripts\python.exe" -c "import PIL, numpy" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check Pillow numpy
  if errorlevel 1 goto erro
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo Falha. Confira se Python 3.10 ou superior esta instalado, com Tcl/Tk.
echo https://www.python.org/downloads/windows/
pause
exit /b 1
