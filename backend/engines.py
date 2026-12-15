from pathlib import Path
import os, shutil, struct, json, subprocess
PROFILES={'economico':512,'equilibrado':1024,'maximo':2048}
ENGINES={'sf3d':'stable-fast-3d','spar3d':'stable-point-aware-3d'}
def env_for(root, offline=True):
    e=os.environ.copy()
    for k,v in {'HF_HOME':'hf','TORCH_HOME':'torch','U2NET_HOME':'u2net','XDG_CACHE_HOME':'xdg','TMP':'tmp','TEMP':'tmp','PIP_CACHE_DIR':'pip'}.items():
        p=root/'cache'/v; p.mkdir(parents=True,exist_ok=True); e[k]=str(p)
    e.update(OMP_NUM_THREADS='3', MKL_NUM_THREADS='3', CUDA_VISIBLE_DEVICES='', SF3D_USE_CPU='1', SPAR3D_USE_CPU='1', USE_CUDA='0', HF_HUB_OFFLINE='1' if offline else '0')
    return e

def command(root, cfg, engine, profile, image, out, refs=None, assets=None):
    if profile not in PROFILES: raise ValueError('Perfil inválido')
    if engine in ('hunyuan-mini','hunyuan-mv'):
        base=root/'engines'/engine; repo=base/'Hunyuan3D-2'; exe=base/'venv'/'Scripts'/'python.exe'; weights=base/'weights'
        if not exe.is_file() or not (repo/'hy3dgen'/'shapegen').is_dir() or not weights.is_dir(): raise ValueError(f'Instale {engine} pelo instalador de motores')
        src=refs or {'frente':str(image)}; mapping={'frente':'front','costas':'back','esquerda':'left','direita':'right'}
        selected={mapping[k]:str(v) for k,v in src.items() if k in mapping and (engine=='hunyuan-mv' or k=='frente')}
        if 'front' not in selected:raise ValueError('Importe a frente')
        if engine=='hunyuan-mv' and len(selected)<2:raise ValueError('Multivista requer duas ou mais imagens independentes')
        manifest=out/'references.json';manifest.write_text(json.dumps(selected),encoding='utf-8')
        runner=(assets or Path(__file__).resolve().parents[1])/'backend'/'hunyuan_run.py'
        dest=out/'mesh.glb'
        return [str(exe),'-u',str(runner),'--repo',str(repo),'--refs',str(manifest),'--model',engine.split('-')[1],'--profile',profile,'--output',str(dest),'--weights',str(weights)],repo,dest,env_for(root)
    if engine=='triposr':
        base=root/'engines'/engine;repo=base/'TripoSR';exe=base/'venv'/'Scripts'/'python.exe';weights=base/'weights'
        if not exe.is_file() or not (repo/'run.py').is_file() or not (weights/'model.ckpt').is_file():raise ValueError('Instale TripoSR direto pelo instalador de motores')
        grid={'economico':192,'equilibrado':256,'maximo':384}[profile]
        return [str(exe),'-u',str(repo/'run.py'),str(image),'--device','cpu','--pretrained-model-name-or-path',str(weights),'--chunk-size','2048','--mc-resolution',str(grid),'--model-save-format','glb','--output-dir',str(out)],repo,out/'0'/'mesh.glb',env_for(root)
    if engine in ENGINES:
        base=root/'engines'/engine; repo=base/ENGINES[engine]; exe=base/'venv'/'Scripts'/'python.exe'
        if not exe.is_file() or not (repo/'run.py').is_file(): raise ValueError(f'Instale {engine} com scripts/engine.ps1')
        args=[str(exe),'-u',str(repo/'run.py'),str(image),'--device','cpu','--output-dir',str(out),'--texture-resolution',str(PROFILES[profile])]
        # Local snapshot installed explicitly by the user.
        weights=base/'weights'
        if not (weights/'config.yaml').is_file(): raise ValueError('Pesos ausentes; execute a instalação do motor')
        args+=['--pretrained-model',str(weights)]
        return args,repo,out/'0'/'mesh.glb',env_for(root)
    if engine=='modelado':
        exe=Path(cfg.get('modelado') or shutil.which('modelado-cli') or str(Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Programs'/'Modelado'/'modelado-cli.exe'))
        if not exe.is_file(): raise ValueError('Selecione modelado-cli.exe em Motores')
        dest=out/'mesh.glb'; args=[str(exe),'object',str(image),'-o',str(dest)]
        if profile=='maximo': args+=['--enhance','--provider','cpu','--resolution','384']
        elif profile=='equilibrado': args+=['--provider','cpu','--resolution','256']
        else: args+=['--provider','cpu','--resolution','192','--light']
        # Only flags advertised by the installed CLI may be used.
        return args,exe.parent,dest,env_for(root)
    raise ValueError('Motor desconhecido')

def glb_info(path):
    path=Path(path)
    with path.open('rb') as f:
        h=f.read(12)
        if len(h)!=12: raise ValueError('GLB incompleto')
        magic,version,length=struct.unpack('<4sII',h)
        if magic!=b'glTF' or version!=2 or length!=path.stat().st_size: raise ValueError('GLB inválido')
        size,kind=struct.unpack('<I4s',f.read(8))
        if kind!=b'JSON' or size>min(length-20,64*1024*1024): raise ValueError('JSON GLB inválido')
        d=json.loads(f.read(size))
    for b in d.get('buffers',[]):
        if b.get('uri'): raise ValueError('GLB com buffer externo não aceito')
    for im in d.get('images',[]):
        if im.get('uri') and not im['uri'].startswith('data:'): raise ValueError('GLB com imagem externa não aceito')
    acc=d.get('accessors',[]); tris=0; vertices=0
    for m in d.get('meshes',[]):
        for p in m.get('primitives',[]):
            if p.get('mode',4)!=4 or 'POSITION' not in p.get('attributes',{}): continue
            v=acc[p['attributes']['POSITION']]['count']; vertices+=v; tris+=(acc[p['indices']]['count'] if 'indices' in p else v)//3
    if not tris: raise ValueError('Nenhuma malha triangular no GLB')
    return {'vertices':vertices,'triangles':tris,'materials':len(d.get('materials',[])),'textures':len(d.get('textures',[])),'bytes':length}
