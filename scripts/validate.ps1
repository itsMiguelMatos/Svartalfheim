param([Parameter(Mandatory=$true)][string]$Image,[ValidateSet('sf3d','spar3d','modelado','triposr','hunyuan-mini','hunyuan-mv')][string]$Engine='sf3d',[ValidateSet('economico','equilibrado','maximo')][string]$Profile='equilibrado',[switch]$Online,[string]$Modelado,[string]$Back,[string]$Left,[string]$Right)
$ErrorActionPreference='Stop'
$src=(Resolve-Path "$PSScriptRoot\..").Path
$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
$python="$homeDir\runtime\Scripts\python.exe"
$argsList=@("$src\scripts\validate.py",'--root',$homeDir,'--image',(Resolve-Path $Image).Path,'--engine',$Engine,'--profile',$Profile)
if($Online){$argsList+='--online'}
if($Back){$argsList+=@('--back',(Resolve-Path $Back).Path)}
if($Left){$argsList+=@('--left',(Resolve-Path $Left).Path)}
if($Right){$argsList+=@('--right',(Resolve-Path $Right).Path)}
if($Modelado){$argsList+=@('--modelado',$Modelado)}
& $python @argsList
if($LASTEXITCODE -ne 0){throw 'Validacao falhou; leia o log indicado.'}
