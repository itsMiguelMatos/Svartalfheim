$ErrorActionPreference='Stop'
$src=(Resolve-Path "$PSScriptRoot\..").Path
$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
$python="$homeDir\runtime\Scripts\python.exe"
if(!(Test-Path $python)){throw 'Execute install.ps1 primeiro.'}
if(!(Test-Path "$src\desktop\node_modules\three\build\three.module.js")){throw 'Three.js nao instalado.'}
Push-Location $src
try {
  & $python -m PyInstaller --noconfirm --clean --windowed --onedir --name Forja3D --distpath "$homeDir\dist" --workpath "$homeDir\cache\build" --specpath "$homeDir\cache\build" --add-data "$src\desktop;desktop" --add-data "$src\backend\blender_ops.py;backend" --add-data "$src\backend\hunyuan_run.py;backend" --add-data "$src\backend\forja_workshop.py;backend" --add-data "$src\backend\production_blender.py;backend" --add-data "$src\backend\ref_image.py;backend" --hidden-import webview.platforms.edgechromium --collect-all webview "$src\desktop.py"
  if($LASTEXITCODE -ne 0){throw 'Build falhou.'}
  if(!(Test-Path "$homeDir\dist\Forja3D\Forja3D.exe")){throw 'Executavel ausente.'}
  Write-Host "Executavel: $homeDir\dist\Forja3D\Forja3D.exe (mantenha a pasta completa)"
} finally { Pop-Location }
