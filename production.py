"""Server-side production tasks, all run via existing serialized worker."""
import json,uuid,shutil,os,base64,math
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageOps
from .engines import command,env_for,glb_info
from .agent import region,call

def image_file(data,dest):
    if not isinstance(data,str) or len(data)>67_000_000:raise ValueError('Imagem ausente ou grande demais')
    with Image.open(BytesIO(base64.b64decode(data,validate=True))) as im:
        if im.width*im.height>40_000_000 or im.format not in ('PNG','JPEG','WEBP'):raise ValueError('Imagem inválida')
        ImageOps.exif_transpose(im).convert('RGBA').save(dest)
    return dest

def run_blender(s,d,job):
    exe=Path(s.cfg().get('blender') or shutil.which('blender') or '__missing__')
    if not exe.is_file():raise ValueError('Configure blender.exe em Motores')
    path=d/'production.json';path.write_text(json.dumps(job),encoding='utf-8')
    s.run_process([str(exe),'-b','-t','3','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(s.assets/'backend'/'production_blender.py'),'--',str(path)],d,env_for(s.root),d/(job['action']+'.log'))

def rig_plan(s,d,source):
    render=d/'front.png';meta=d/'camera.json';run_blender(s,d,{'action':'render','source':str(source),'dest':str(render),'meta':str(meta)})
    model=s.cfg().get('model','mimo-v2.6:9b');caps=call('show',{'model':model},30).get('capabilities',[])
    if 'vision' not in caps:raise ValueError('Auto-rig visual exige modelo Ollama com visão. Configure em Motores.')
    keys=['pelvis','chest','neck','head','shoulder.L','elbow.L','wrist.L','hand.L','hip.L','knee.L','ankle.L','toe.L','shoulder.R','elbow.R','wrist.R','hand.R','hip.R','knee.R','ankle.R','toe.R']
    schema={'type':'object','properties':{k:{'type':'array','items':{'type':'number'},'minItems':2,'maxItems':2} for k in keys},'required':keys,'additionalProperties':False}
    msg={'role':'user','content':'Localize os centros articulares do humanoide no render ortográfico frontal. Ignore capa e arma. L e R são lados anatômicos do personagem (L aparece à direita da imagem). Coordenadas normalizadas [x,y] de 0 a 1, origem canto superior esquerdo. Head = topo da cabeça; hand = ponta da mão. Retorne apenas JSON.','images':[base64.b64encode(render.read_bytes()).decode()]}
    res=call('chat',{'model':model,'messages':[msg],'format':schema,'stream':False,'keep_alive':0,'options':{'num_gpu':0,'num_ctx':4096,'temperature':0}},timeout=1800)
    pts=json.loads(res['message']['content'])
    if set(pts)!=set(keys) or any(not isinstance(v,list) or len(v)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for x in v) for v in pts.values()):raise ValueError('Landmarks inválidos')
    if not pts['head'][1]<pts['neck'][1]<pts['pelvis'][1]:raise ValueError('Landmarks do tronco inconsistentes')
    for side in ('L','R'):
        if not pts['hip.'+side][1]<pts['knee.'+side][1]<pts['ankle.'+side][1]:raise ValueError('Landmarks da perna inconsistentes')
    (d/'landmarks.json').write_text(json.dumps(pts,indent=2));return pts,json.loads(meta.read_text())

def dispatch(s,method,a):
    p=a['project'];pr=s.project(p);src=s.current(p)
    if pr['current']!=a.get('revision'):raise ValueError('Revisão mudou; selecione novamente')
    if s.active:raise ValueError('Aguarde etapa em execução')
    if method=='production_status':return {'image_engine':(s.root/'engines'/'reference-edit'/'venv'/'Scripts'/'python.exe').is_file()}
    if method not in ('regional','regional_apply','project_color','rig_visual','split_layers','polish_region'):raise ValueError('Operação desconhecida')
    if pr['locks'] and method!='regional':raise ValueError('Há regiões protegidas; esta operação ainda não suporta bloqueios. Nada alterado.')
    d=s.folder(p)/'jobs'/uuid.uuid4().hex;d.mkdir(parents=True)
    dest=d/'result.glb'
    if method=='regional':
        sel=region(a['selection']);base=image_file(a.get('base'),d/'base.png');inspo=image_file(a['inspiration'],d/'inspiration.png') if a.get('inspiration') else None
        prompt=str(a.get('prompt','')).strip()[:1500];edit=a.get('adapt') is True;online=a.get('online') is True
        if not edit and (inspo or prompt):raise ValueError('Para aplicar instrução/inspiração, habilite adaptação por IA. Ou envie a peça já adaptada e deixe o texto vazio.')
        if edit and not prompt:raise ValueError('Descreva a adaptação desejada')
        def task():
            ref=base
            if edit:
                py=s.root/'engines'/'reference-edit'/'venv'/'Scripts'/'python.exe';ref=d/'adapted.png'
                if not py.is_file():raise ValueError('Instale o motor de referência pelo INSTALAR_REFERENCIA.cmd')
                cmd=[str(py),'-u',str(s.assets/'backend'/'ref_image.py'),'--base',str(base),'--prompt',prompt,'--output',str(ref)]
                if inspo:cmd+=['--inspiration',str(inspo)]
                if not online:cmd+=['--offline']
                s.run_process(cmd,d,env_for(s.root,offline=not online),d/'reference.log')
            out=d/'out';out.mkdir();args,cwd,expected,env=command(s.root,s.cfg(),'hunyuan-mini',a.get('profile','equilibrado'),ref,out,{'frente':str(ref)},s.assets)
            if online:env['HF_HUB_OFFLINE']='0'
            s.run_process(args,cwd,env,d/'engine.log');glb_info(expected)
            (d/'candidate.json').write_text(json.dumps({'revision':pr['current'],'selection':sel,'mesh':str(expected.relative_to(d))}),encoding='utf-8')
            s.emit('candidate','Peça reconstruída. Confira o preview e aprove a substituição.',project=p,candidate=d.name)
        return s.start(p,'Reconstrução regional (candidato)',task)
    if method=='regional_apply':
        ident=str(a.get('candidate',''))
        if len(ident)!=32 or any(x not in '0123456789abcdef' for x in ident):raise ValueError('Candidato inválido')
        cand=s.folder(p)/'jobs'/ident;meta=json.loads((cand/'candidate.json').read_text());sel=region(meta['selection'])
        if meta['revision']!=pr['current']:raise ValueError('Candidato pertence a outra revisão')
        mesh=(cand/meta['mesh']).resolve();mesh.relative_to(cand.resolve());glb_info(mesh)
        job={'action':'replace','source':str(src),'candidate':str(mesh),'selection':sel,'dest':str(dest)}
    elif method=='project_color':
        if not pr['refs']:raise ValueError('Importe referências')
        job={'action':'color','source':str(src),'refs':pr['refs'],'dest':str(dest)}
    elif method=='split_layers':job={'action':'layers','source':str(src),'dest':str(dest)}
    elif method=='polish_region':job={'action':'polish','source':str(src),'selection':region(a['selection']),'dest':str(dest)}
    else:job={'action':'rig','source':str(src),'dest':str(dest),'blend':str(d/'rig.blend')}
    def task():
        if method=='rig_visual':job['landmarks'],job['camera']=rig_plan(s,d,src)
        run_blender(s,d,job);glb_info(dest)
        if method=='rig_visual':s.emit('log','Arquivo Blender com rig: '+job['blend'],project=p)
        s.save_revision(p,dest,{'regional_apply':'Substituição regional experimental','project_color':'Projeção de referências','rig_visual':'Rig visual experimental','split_layers':'Componentes conectados','polish_region':'Lapidação local'}[method])
    return s.start(p,method,task)

def candidate_mesh(s,a):
    p=a['project'];ident=str(a['candidate']);
    if len(ident)!=32 or any(x not in '0123456789abcdef' for x in ident):raise ValueError('Candidato inválido')
    d=s.folder(p)/'jobs'/ident;meta=json.loads((d/'candidate.json').read_text());path=(d/meta['mesh']).resolve();path.relative_to(d.resolve());glb_info(path);return base64.b64encode(path.read_bytes()).decode()

def candidate_list(s,a):
    p=a['project'];root=s.folder(p)/'jobs';rows=[]
    if not root.exists():return rows
    for meta_path in root.glob('*/candidate.json'):
        try:
            meta=json.loads(meta_path.read_text());d=meta_path.parent
            if meta['revision']!=a['revision']:continue
            path=(d/meta['mesh']).resolve();path.relative_to(d.resolve());rows.append({'id':d.name,'triangles':glb_info(path)['triangles']})
        except (OSError,ValueError,KeyError,TypeError):continue
    return rows

def candidate_reference(s,a):
    p=a['project'];ident=str(a['candidate'])
    if len(ident)!=32 or any(x not in '0123456789abcdef' for x in ident):raise ValueError('Candidato inválido')
    d=s.folder(p)/'jobs'/ident
    if not (d/'candidate.json').is_file():raise ValueError('Candidato inexistente')
    path=d/'adapted.png' if (d/'adapted.png').is_file() else d/'base.png'
    return base64.b64encode(path.read_bytes()).decode()
