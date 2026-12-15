param([ValidateSet('hunyuan-mini','hunyuan-mv','triposr')][string]$Engine='hunyuan-mini',[switch]$AcceptLicense)
$ErrorActionPreference='Stop'
$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
if(!$AcceptLicense){throw 'Leia a licenca do repositorio e dos pesos antes de executar com -AcceptLicense.'}
if(!(Get-Command git -ErrorAction SilentlyContinue)){throw 'Instale Git for Windows.'}
if(!(Get-Command py -ErrorAction SilentlyContinue)){throw 'Instale Python 3.11 x64.'}
$base="$homeDir\engines\$Engine"; $python="$base\venv\Scripts\python.exe"
$trip=$Engine -eq 'triposr'
$name=if($trip){'TripoSR'}else{'Hunyuan3D-2'}
$url=if($trip){'https://github.com/VAST-AI-Research/TripoSR.git'}else{'https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git'}
$repo="$base\$name"
foreach($d in @($base,"$homeDir\cache\hf","$homeDir\cache\torch","$homeDir\cache\u2net","$homeDir\cache\tmp","$homeDir\cache\pip")){New-Item -ItemType Directory -Force $d|Out-Null}
$env:HF_HOME="$homeDir\cache\hf"; $env:TORCH_HOME="$homeDir\cache\torch"; $env:U2NET_HOME="$homeDir\cache\u2net"; $env:TEMP="$homeDir\cache\tmp"; $env:TMP=$env:TEMP; $env:PIP_CACHE_DIR="$homeDir\cache\pip"; $env:CUDA_VISIBLE_DEVICES='';$env:HF_HUB_OFFLINE='0'
$env:HY3DGEN_MODELS="$homeDir\cache\hf"
function Run($program,[string[]]$arguments){& $program @arguments;if($LASTEXITCODE -ne 0){throw "Falhou: $program $arguments (codigo $LASTEXITCODE)"}}
Start-Transcript -Path "$base\install.log" -Append
try {
 if(!(Test-Path "$repo\.git")){Run 'git' @('clone','--depth','1','--recurse-submodules',$url,$repo)}
 if(!(Test-Path $python)){Run 'py' @('-3.11','-m','venv',"$base\venv")}
 Run $python @('-m','pip','install','pip==24.3.1','setuptools==75.6.0','wheel','ninja')
 Run $python @('-m','pip','install','torch==2.5.1','torchvision==0.20.1','--index-url','https://download.pytorch.org/whl/cpu')
 Push-Location $repo
 try {
  if($trip){
   Run $python @('-m','pip','install','--no-build-isolation','-r','requirements.txt')
   Run $python @('-m','pip','install','onnxruntime','rembg[cpu]')
   Run $python @('run.py','--help')
   Run $python @('-c',"from huggingface_hub import snapshot_download; snapshot_download('stabilityai/TripoSR',local_dir=r'$base\weights',allow_patterns=['config.yaml','model.ckpt','LICENSE*','README*'])")
  }else{
   # Shape-only: no CUDA rasterizer or texture renderer is compiled.
   Run $python @('-m','pip','install','numpy<2','diffusers==0.33.1','transformers==4.51.3','huggingface_hub<1','safetensors','einops','opencv-python<4.12','omegaconf','tqdm','trimesh','pymeshlab','pygltflib','xatlas','accelerate','rembg[cpu]','onnxruntime','scikit-image','scipy','Pillow','pybind11')
   Run $python @('-c','from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline; from hy3dgen.rembg import BackgroundRemover; print("imports OK")')
   $hf=if($Engine -eq 'hunyuan-mv'){'tencent/Hunyuan3D-2mv'}else{'tencent/Hunyuan3D-2mini'}
   $sub=if($Engine -eq 'hunyuan-mv'){'hunyuan3d-dit-v2-mv'}else{'hunyuan3d-dit-v2-mini'}
   Run $python @('-c',"from huggingface_hub import snapshot_download; snapshot_download('$hf',local_dir=r'$base\weights',allow_patterns=['$sub/*','LICENSE*','README*'])")
  }
  & git rev-parse HEAD | Set-Content "$base\commit.txt"
  & $python -m pip freeze | Set-Content "$base\freeze.txt"
 }finally{Pop-Location}
 Write-Host 'Arquivos instalados. Valide com uma imagem enquanto online para completar caches auxiliares, depois novamente offline.'
}finally{Stop-Transcript}
