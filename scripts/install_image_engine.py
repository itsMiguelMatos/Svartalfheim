"""Optional; isolated CPU environment, never touches Hunyuan."""
import subprocess,os,sys
from pathlib import Path
root=Path(os.environ.get('FORJA_HOME',r'D:\Forja')); base=root/'engines'/'reference-edit';py=base/'venv'/'Scripts'/'python.exe';base.mkdir(parents=True,exist_ok=True)
if input('Leia as licencas SD 1.5 e IP-Adapter (docs/production.md). Aceita? [s/N] ').lower()!='s':sys.exit(1)
env=os.environ.copy()
for k,v in [('PIP_CACHE_DIR','pip'),('HF_HOME','hf'),('TEMP','tmp'),('TMP','tmp')]:
    d=root/'cache'/v;d.mkdir(parents=True,exist_ok=True);env[k]=str(d)
def run(*args):subprocess.run([str(x) for x in args],env=env,check=True)
if not py.exists():run('py','-3.11','-m','venv',base/'venv')
run(py,'-m','pip','install','torch==2.6.0','torchvision==0.21.0','--index-url','https://download.pytorch.org/whl/cpu')
run(py,'-m','pip','install','diffusers==0.33.1','transformers==4.51.3','accelerate==1.6.0','huggingface_hub==0.30.2','Pillow==11.3.0','numpy<2','safetensors')
run(py,'-m','pip','check');run(py,'-c','from diffusers import StableDiffusionImg2ImgPipeline; import torch; print(torch.__version__)')
print('Ambiente instalado. Os pesos serao baixados na primeira operacao online.')
