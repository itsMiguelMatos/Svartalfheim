param([ValidateSet('sf3d','spar3d')][string]$Engine='sf3d',[switch]$AcceptLicense,[switch]$Login)
$ErrorActionPreference='Stop'
$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
$name=if($Engine -eq 'sf3d'){'stable-fast-3d'}else{'stable-point-aware-3d'}
$base="$homeDir\engines\$Engine"; $repo="$base\$name"; $python="$base\venv\Scripts\python.exe"
if(!$AcceptLicense){throw "Leia https://huggingface.co/stabilityai/$name e https://stability.ai/license . Aceite os termos na pagina do modelo. Depois execute com -AcceptLicense. O acesso pode exigir conta gratuita do Hugging Face."}
if(!(Get-Command git -ErrorAction SilentlyContinue)){throw 'Instale Git for Windows.'}
if(!(Get-Command py -ErrorAction SilentlyContinue)){throw 'Instale Python 3.11 x64.'}
foreach($dir in @($base,"$homeDir\cache\hf","$homeDir\cache\torch","$homeDir\cache\u2net","$homeDir\cache\tmp","$homeDir\cache\pip")){New-Item -ItemType Directory -Force $dir|Out-Null}
$env:HF_HOME="$homeDir\cache\hf"; $env:TORCH_HOME="$homeDir\cache\torch"; $env:U2NET_HOME="$homeDir\cache\u2net"; $env:TEMP="$homeDir\cache\tmp"; $env:TMP=$env:TEMP; $env:PIP_CACHE_DIR="$homeDir\cache\pip"; $env:USE_CUDA='0'; $env:CUDA_VISIBLE_DEVICES=''; $env:SF3D_USE_CPU='1'; $env:SPAR3D_USE_CPU='1'; $env:USE_NATIVE_ARCH='0'; $env:HF_HUB_OFFLINE='0'
function Run($program,[string[]]$arguments){ & $program @arguments; if($LASTEXITCODE -ne 0){throw "Falhou: $program $arguments (codigo $LASTEXITCODE)"} }
Start-Transcript -Path "$base\install.log" -Append
try {
  if(!(Test-Path "$repo\.git")){Run 'git' @('clone','--depth','1','--recurse-submodules',"https://github.com/Stability-AI/$name.git",$repo)}
  if(!(Test-Path $python)){Run 'py' @('-3.11','-m','venv',"$base\venv")}
  Run $python @('-m','pip','install','pip==24.3.1','setuptools==75.6.0','wheel','ninja')
  Run $python @('-m','pip','install','torch==2.5.1','torchvision==0.20.1','--index-url','https://download.pytorch.org/whl/cpu')
  Push-Location $repo
  try {
    # Upstream SF3D selects rembg[gpu] on Windows; CPU runtime is intentionally used instead.
    $req=Get-Content requirements.txt | ForEach-Object { if($_ -match '^rembg\[gpu\]'){$_ -replace 'rembg\[gpu\]','rembg'}else{$_} }
    $req | Set-Content "$base\requirements-cpu.txt" -Encoding ascii
    Run $python @('-m','pip','install','--no-build-isolation','-r',"$base\requirements-cpu.txt")
    Run $python @('-m','pip','install','onnxruntime')
    Run $python @('run.py','--help')
    & git rev-parse HEAD | Set-Content "$base\commit.txt"
    & $python -m pip freeze | Set-Content "$base\freeze.txt"
  } finally { Pop-Location }
  if($Login){Run "$base\venv\Scripts\huggingface-cli.exe" @('login')}
  Run $python @('-c',"from huggingface_hub import snapshot_download; snapshot_download('stabilityai/$name', local_dir=r'$base\weights')")
  Write-Host 'Pesos baixados. Execute validate.ps1 com uma imagem enquanto online para preencher caches auxiliares (segmentacao, encoder etc.). Depois valide novamente offline.'
} finally {Stop-Transcript}
