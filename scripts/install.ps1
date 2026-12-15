param([switch]$NoBuild)
$ErrorActionPreference='Stop'
$src=(Resolve-Path "$PSScriptRoot\..").Path
$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
New-Item -ItemType Directory -Force $homeDir,"$homeDir\cache\pip","$homeDir\cache\tmp" | Out-Null
$env:PIP_CACHE_DIR="$homeDir\cache\pip"; $env:TEMP="$homeDir\cache\tmp"; $env:TMP=$env:TEMP
Start-Transcript -Path "$homeDir\install.log" -Append
function Run($program,[string[]]$arguments){ & $program @arguments; if($LASTEXITCODE -ne 0){throw "Falhou: $program $arguments (codigo $LASTEXITCODE)"} }
try {
  if(!(Get-Command py -ErrorAction SilentlyContinue)){throw 'Instale Python 3.11 x64 de python.org, com Python Launcher.'}
  if(!(Get-Command npm.cmd -ErrorAction SilentlyContinue)){throw 'Instale Node.js LTS de nodejs.org.'}
  $venv="$homeDir\runtime"; $python="$venv\Scripts\python.exe"
  if(!(Test-Path $python)){Run 'py' @('-3.11','-m','venv',$venv)}
  Run $python @('-m','pip','install','-r',"$src\requirements.txt")
  Push-Location "$src\desktop"
  try { $env:npm_config_cache="$homeDir\cache\npm"; Run 'npm.cmd' @('install','--ignore-scripts','--no-audit','--no-fund') } finally { Pop-Location }
  if(!$NoBuild){ & "$PSScriptRoot\build.ps1" }
  Write-Host "Instalacao da bancada concluida. Instale um motor por engine.ps1 e configure Blender no aplicativo."
} finally { Stop-Transcript }
