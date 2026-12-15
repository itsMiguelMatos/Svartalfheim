@echo off
setlocal
cd /d "%~dp0"
if not defined FORJA_HOME set "FORJA_HOME=D:\Forja"
echo FORJA 3D - Instalar um motor local
echo 1 - Stable Fast 3D (textura UV)
echo 2 - SPAR3D (CPU experimental)
echo 3 - Hunyuan3D Mini (geometria CPU experimental)
echo 4 - Hunyuan3D MV (geometria multivista CPU experimental)
echo 5 - TripoSR original (cores por vertice)
echo.
echo Licencas: https://stability.ai/license
echo https://huggingface.co/tencent/Hunyuan3D-2mini
echo https://huggingface.co/tencent/Hunyuan3D-2mv
echo https://github.com/VAST-AI-Research/TripoSR
choice /c 12345 /m "Selecione o motor"
set "N=%errorlevel%"
choice /c SN /m "Leu e aceita a licenca do motor e dos pesos selecionados"
if errorlevel 2 exit /b 1
if "%N%"=="1" powershell -NoProfile -File "%~dp0scripts\engine.ps1" -Engine sf3d -AcceptLicense -Login
if "%N%"=="2" powershell -NoProfile -File "%~dp0scripts\engine.ps1" -Engine spar3d -AcceptLicense -Login
if "%N%"=="3" powershell -NoProfile -File "%~dp0scripts\reconstruction-engine.ps1" -Engine hunyuan-mini -AcceptLicense
if "%N%"=="4" powershell -NoProfile -File "%~dp0scripts\reconstruction-engine.ps1" -Engine hunyuan-mv -AcceptLicense
if "%N%"=="5" powershell -NoProfile -File "%~dp0scripts\reconstruction-engine.ps1" -Engine triposr -AcceptLicense
pause
