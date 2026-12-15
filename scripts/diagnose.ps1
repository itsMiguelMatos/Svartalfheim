$homeDir=if($env:FORJA_HOME){$env:FORJA_HOME}else{'D:\Forja'}
$ErrorActionPreference='Continue'
Write-Host 'FORJA 3D / diagnostico real do sistema'
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object @{n='RAM_GiB';e={[math]::Round($_.TotalPhysicalMemory/1GB,2)}}
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Used,Free
if(Get-Command nvidia-smi -ErrorAction SilentlyContinue){nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv}
foreach($e in @('sf3d','spar3d')){ $p="$homeDir\engines\$e\venv\Scripts\python.exe"; if(Test-Path $p){& $p -c "import torch; print('Torch:',torch.__version__, 'CUDA:',torch.cuda.is_available())"}else{Write-Host "$e nao instalado"}}
try{$r=Invoke-RestMethod http://127.0.0.1:11434/api/tags; $r.models | Select-Object name,size}catch{Write-Warning 'Ollama local nao respondeu.'}
