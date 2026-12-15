import argparse, sys, json, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.engines import command,glb_info,env_for
from backend.service import Service
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--image',required=True);p.add_argument('--engine',default='sf3d');p.add_argument('--profile',default='equilibrado');p.add_argument('--online',action='store_true');p.add_argument('--modelado');p.add_argument('--back');p.add_argument('--left');p.add_argument('--right');a=p.parse_args();root=Path(a.root).resolve();src=Path(a.image).resolve();Image.open(src).verify();d=root/'validation'/str(time.time_ns());d.mkdir(parents=True);out=d/'out';out.mkdir();s=Service(root,Path(__file__).resolve().parents[1]);cfg=s.cfg();
if a.modelado:cfg['modelado']=a.modelado
refs={'frente':str(src)}
for angle,path in [('costas',a.back),('esquerda',a.left),('direita',a.right)]:
    if path: refs[angle]=str(Path(path).resolve());Image.open(path).verify()
args,cwd,expected,env=command(root,cfg,a.engine,a.profile,src,out,refs)
if a.online:env=env_for(root,False)
print('Log:',d/'engine.log',flush=True);t=time.monotonic();s.run_process(args,cwd,env,d/'engine.log');print(json.dumps({'model':str(expected),'seconds':round(time.monotonic()-t,2),'mesh':glb_info(expected)},indent=2));s.pool.shutdown()
