import os, json, sqlite3, threading, time, subprocess, shutil, uuid, base64, sys, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import grpc, psutil
from google.protobuf.wrappers_pb2 import StringValue
from PIL import Image, ImageOps
from .engines import command, glb_info, env_for
from .agent import proposal, region, operation
from . import production
ANGLES=('frente','costas','esquerda','direita')
Image.MAX_IMAGE_PIXELS=40_000_000
def check_hunyuan_memory():
    # FORJA memory guard: Windows physical and commit limits.
    gib = 1024**3
    physical = psutil.virtual_memory().available
    if os.name != 'nt':
        if physical < 2.5*gib:
            raise MemoryError('Reserva de RAM atingida; etapa interrompida')
        return
    import ctypes
    from ctypes import wintypes
    class MemoryStatus(ctypes.Structure):
        _fields_ = [('length', wintypes.DWORD), ('load', wintypes.DWORD)] + [(name, ctypes.c_ulonglong) for name in ('total_phys','avail_phys','total_commit','avail_commit','total_virtual','avail_virtual','extended_virtual')]
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    query = ctypes.WinDLL('kernel32', use_last_error=True).GlobalMemoryStatusEx
    query.argtypes = [ctypes.POINTER(MemoryStatus)]
    query.restype = wintypes.BOOL
    if not query(ctypes.byref(status)):
        if physical < 2.5*gib:
            raise MemoryError('Consulta de memoria virtual falhou; reserva de RAM atingida')
        return
    if status.avail_commit < 3*gib:
        raise MemoryError('Reserva de memoria comprometivel de 3 GiB atingida; etapa interrompida')
    if physical < 1.5*gib:
        raise MemoryError('Reserva fisica de RAM de 1,5 GiB atingida; etapa interrompida')

class Service:
    def __init__(self,root,assets):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True); self.assets=Path(assets)
        self.db=self.root/'projects.sqlite'; self.lock=threading.RLock(); self.events=[]; self.condition=threading.Condition(self.lock); self.active=None; self.cancel=threading.Event(); self.pool=ThreadPoolExecutor(max_workers=1)
        with self.conn() as c:
            c.executescript('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT,refs TEXT,locks TEXT,current INTEGER); CREATE TABLE IF NOT EXISTS revisions(project TEXT,n INTEGER,path TEXT,label TEXT,PRIMARY KEY(project,n)); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);')
    @contextmanager
    def conn(self):
        c=sqlite3.connect(self.db,timeout=20)
        try:
            with c: yield c
        finally: c.close()
    def emit(self,kind,message,**extra):
        with self.condition:
            self.events.append(dict(seq=len(self.events)+1,kind=kind,message=str(message),**extra)); self.condition.notify_all()
    def cfg(self):
        with self.conn() as c: return dict(c.execute('SELECT key,value FROM settings'))
    def project(self,p):
        with self.conn() as c:
            row=c.execute('SELECT id,name,refs,locks,current FROM projects WHERE id=?',(p,)).fetchone()
            if not row: raise ValueError('Projeto inexistente')
            revs=[dict(n=n,path=path,label=label) for n,path,label in c.execute('SELECT n,path,label FROM revisions WHERE project=? ORDER BY n',(p,))]
        return dict(id=row[0],name=row[1],refs=json.loads(row[2]),locks=json.loads(row[3]),current=row[4],revisions=revs)
    def folder(self,p):
        self.project(p); d=self.root/'projects'/p; d.mkdir(parents=True,exist_ok=True); return d
    def current(self,p):
        pr=self.project(p); rev=next((r for r in pr['revisions'] if r['n']==pr['current']),None)
        if not rev: raise ValueError('Nenhuma revisão disponível')
        return Path(rev['path'])
    def save_revision(self,p,src,label):
        info=glb_info(src); d=self.folder(p)/'revisions'; d.mkdir(exist_ok=True)
        with self.conn() as c:
            n=c.execute('SELECT coalesce(max(n),0)+1 FROM revisions WHERE project=?',(p,)).fetchone()[0]; dest=d/f'{n:04d}.glb'; tmp=dest.with_suffix('.tmp'); shutil.copyfile(src,tmp); os.replace(tmp,dest)
            c.execute('INSERT INTO revisions VALUES(?,?,?,?)',(p,n,str(dest),label)); c.execute('UPDATE projects SET current=? WHERE id=?',(n,p))
        self.emit('revision',label,project=p,revision=n,info=info); return info
    def run_process(self,args,cwd,env,log):
        flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
        with open(log,'wb') as f:
            proc=subprocess.Popen(args,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=flags)
            offset=0
            try:
                while proc.poll() is None:
                    if self.cancel.wait(.7): raise RuntimeError('Cancelado pelo usuário')
                    if any(Path(str(arg)).name == 'hunyuan_run.py' for arg in args):
                        check_hunyuan_memory()
                    elif psutil.virtual_memory().available<2.5*1024**3: raise MemoryError('Reserva de RAM de 2,5 GiB atingida; etapa interrompida')
                    with open(log,'rb') as rf:
                        rf.seek(offset); chunk=rf.read(32768); offset=rf.tell()
                    if chunk: self.emit('log',chunk.decode(errors='replace')[-4000:])
                if self.cancel.is_set(): raise RuntimeError('Cancelado pelo usuário')
                with open(log,'rb') as rf:
                    rf.seek(max(offset,os.path.getsize(log)-6000)); tail=rf.read().decode(errors='replace')
                if tail:self.emit('log',tail)
                if proc.returncode: raise RuntimeError(f'Motor retornou {proc.returncode}; veja {log}')
            finally:
                if proc.poll() is None:
                    try:
                        parent=psutil.Process(proc.pid); children=parent.children(recursive=True)
                        for child in children: child.kill()
                        parent.kill()
                    except psutil.Error: proc.kill()
                    proc.wait()
    def start(self,p,kind,fn):
        with self.lock:
            if self.active: raise ValueError('Outra operação pesada está em andamento')
            if psutil.virtual_memory().available<3*1024**3: raise MemoryError('Libere RAM antes de iniciar')
            self.active={'project':p,'kind':kind}; self.cancel.clear(); self.emit('start',kind,project=p)
            def work():
                try: fn(); self.emit('done',kind,project=p)
                except Exception as e: self.emit('error',str(e),project=p)
                finally:
                    with self.lock: self.active=None
            self.pool.submit(work)
        return {'started':True}
    def blender(self,p,action,params):
        cfg=self.cfg(); exe=Path(cfg.get('blender') or shutil.which('blender') or '__missing__')
        if not exe.is_file(): raise ValueError('Configure blender.exe em Motores')
        src=self.current(p); d=self.folder(p)/'jobs'/uuid.uuid4().hex; d.mkdir(parents=True); out=d/'result.glb' if action=='edit' else Path(params['dest'])
        data={'action':action,'source':str(src),'dest':str(out),**params}; job=d/'job.json'; job.write_text(json.dumps(data),encoding='utf-8')
        self.run_process([str(exe),'-b','-t','2','--factory-startup','--python-exit-code','1','--python',str(self.assets/'backend'/'blender_ops.py'),'--',str(job)],d,env_for(self.root),d/'blender.log')
        if not out.is_file(): raise RuntimeError('Blender não gerou o arquivo')
        if action=='edit': self.save_revision(p,out,params['operation']['operation'])
        else: self.emit('log',f'Exportado: {out}')
    def dispatch(self,method,a):
        p=a.get('project');
        if method in ('regional','regional_apply','project_color','rig_visual','split_layers','polish_region','production_status'):
            with self.lock:return production.dispatch(self,method,a)
        if method=='candidate_mesh08':return production.candidate_mesh(self,a)
        if method=='candidate_list08':return production.candidate_list(self,a)
        if method=='candidate_reference08':return production.candidate_reference(self,a)
        if method=='list':
            with self.conn() as c: return [dict(id=i,name=n) for i,n in c.execute('SELECT id,name FROM projects ORDER BY rowid DESC')]
        if method=='new':
            name=str(a.get('name','')).strip()[:100]
            if not name: raise ValueError('Nome obrigatório')
            p=uuid.uuid4().hex
            with self.conn() as c:c.execute('INSERT INTO projects VALUES(?,?,?,?,?)',(p,name,'{}','[]',0))
            return self.project(p)
        if method=='state': return self.project(p)
        if method=='hardware':
            m=psutil.virtual_memory(); return dict(ram=m.percent,available=round(m.available/1024**3,1),cpu=psutil.cpu_percent(),active=self.active,free=round(shutil.disk_usage(self.root).free/1024**3,1))
        if method=='config':return self.cfg()
        if method=='set_config':
            key=a['key']; val=str(a['value'])
            if key not in ('blender','modelado','model'):raise ValueError('Configuração inválida')
            if key!='model' and (not Path(val).is_file() or Path(val).suffix.lower()!='.exe'):raise ValueError('Selecione um executável válido')
            with self.conn() as c:c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,val))
            return True
        if method=='cancel':self.cancel.set();return True
        if method=='events':return self.events[max(0,int(a.get('after',0))):]
        if method=='image':
            angle=a['angle']; path=self.project(p)['refs'].get(angle)
            if not path:return None
            return base64.b64encode(Path(path).read_bytes()).decode()
        if method=='mesh':return base64.b64encode(self.current(p).read_bytes()).decode()
        if method=='info':return glb_info(self.current(p))
        if method=='engine_status':
            checks={}
            for eng,repo in [('sf3d','stable-fast-3d'),('spar3d','stable-point-aware-3d'),('triposr','TripoSR'),('hunyuan-mini','Hunyuan3D-2'),('hunyuan-mv','Hunyuan3D-2')]:
                b=self.root/'engines'/eng;checks[eng]=(b/'venv'/'Scripts'/'python.exe').is_file() and (b/repo).is_dir() and (b/'weights').is_dir()
            cfg=self.cfg();checks['modelado']=bool(cfg.get('modelado') and Path(cfg['modelado']).is_file() or shutil.which('modelado-cli') or (Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Programs'/'Modelado'/'modelado-cli.exe').is_file())
            return checks
        if method=='chat':
            with self.lock:
                if self.active:raise ValueError('Aguarde a etapa pesada ou cancele antes de carregar Ollama')
            sel=region(a['selection']) if a.get('selection') else None; pr=self.project(p); prompt=str(a.get('prompt',''))[:3000]; model=self.cfg().get('model','mimo-v2.6:9b'); screenshot=a.get('screenshot')
            if screenshot and len(screenshot)>4_000_000:raise ValueError('Render muito grande')
            def ask():self.emit('proposal','Resposta do Ollama',project=p,**proposal(model,prompt,sel,[Path(pr['refs'][x]) for x in ANGLES if x in pr['refs']],screenshot),selection=sel,revision=pr['current'])
            return self.start(p,'Ollama · análise',ask)
        with self.lock:
            if self.active:raise ValueError('Operação em andamento; mudanças ficam bloqueadas até a conclusão')
            if method=='reference':
                angle=a['angle'];
                if angle not in ANGLES:raise ValueError('Vista inválida')
                if a.get('data'):
                    from io import BytesIO
                    data=a['data']
                    if len(data)>67_000_000:raise ValueError('Imagem muito grande')
                    src=BytesIO(base64.b64decode(data,validate=True))
                else:
                    src=Path(a['path'])
                    if src.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or src.stat().st_size>50*1024**2:raise ValueError('Imagem inválida')
                d=self.folder(p)/'refs';d.mkdir(exist_ok=True);dest=d/f'{angle}.png'
                with Image.open(src) as im:
                    if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>40_000_000:raise ValueError('Formato ou resolução inválida')
                    im=ImageOps.exif_transpose(im).convert('RGBA'); im.save(dest)
                refs=self.project(p)['refs'];refs[angle]=str(dest)
                with self.conn() as c:c.execute('UPDATE projects SET refs=? WHERE id=?',(json.dumps(refs),p))
                return self.project(p)
            if method=='import':return self.save_revision(p,Path(a['path']),'GLB importado')
            if method=='select_revision':
                n=int(a['n']);pr=self.project(p)
                if not any(r['n']==n for r in pr['revisions']):raise ValueError('Revisão inexistente')
                with self.conn() as c:c.execute('UPDATE projects SET current=? WHERE id=?',(n,p))
                return self.project(p)
            if method in ('lock','unlock'):
                locks=self.project(p)['locks']
                if method=='lock':locks.append(region(a['selection']))
                else:locks=[]
                with self.conn() as c:c.execute('UPDATE projects SET locks=? WHERE id=?',(json.dumps(locks),p))
                return self.project(p)
            if method=='generate':
                pr=self.project(p);src=pr['refs'].get('frente')
                if not src:raise ValueError('Importe a referência frontal')
                if pr['locks']:raise ValueError('Libere as regiões antes de reconstruir do zero')
                d=self.folder(p)/'jobs'/uuid.uuid4().hex;d.mkdir(parents=True);out=d/'out';out.mkdir(); engine=a['engine']; profile=a['profile'];args,cwd,expected,env=command(self.root,self.cfg(),engine,profile,Path(src),out,pr['refs'],self.assets)
                if a.get('online') is True: env['HF_HUB_OFFLINE']='0'
                def generate():
                    self.emit('log',f'Executando {engine}; log: {d / "engine.log"}',project=p);self.run_process(args,cwd,env,d/'engine.log');self.save_revision(p,expected,f'{engine} · {profile}')
                return self.start(p,'Reconstrução '+engine,generate)
            if method=='edit':
                op=operation(a['op']);sel=region(a['selection']);pr=self.project(p)
                if a.get('revision')!=pr['current']:raise ValueError('A revisão mudou. Selecione novamente')
                self.current(p)
                return self.start(p,'Edição geométrica',lambda:self.blender(p,'edit',dict(operation=op,selection=sel,locks=pr['locks'])))
            if method=='workshop':
                source=self.current(p)
                cfg=self.cfg(); exe=Path(cfg.get('blender') or shutil.which('blender') or '__missing__')
                if not exe.is_file():raise ValueError('Configure blender.exe em Motores (Blender 4.2+)')
                script=self.assets/'backend'/'forja_workshop.py'
                if not script.is_file():raise ValueError('Instale a oficina e abra pelo desktop.py atualizado')
                d=self.folder(p)/'workshop'/uuid.uuid4().hex;d.mkdir(parents=True)
                dest=d/'Atelie.blend';log=d/'blender.log'
                with log.open('wb') as f:
                    proc=subprocess.Popen([str(exe),'--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(script),'--',str(source),str(dest)],cwd=d,stdout=f,stderr=subprocess.STDOUT)
                self.emit('log',f'Oficina Blender iniciada (PID {proc.pid}); arquivo: {dest}; log: {log}',project=p)
                return {'path':str(dest),'log':str(log)}
            if method=='export':
                dest=Path(a['dest']);ext=dest.suffix.lower()
                if ext not in ('.glb','.gltf','.obj','.stl','.fbx'):raise ValueError('Formato inválido')
                src=self.current(p)
                if ext=='.glb' and not a.get('triangles'):shutil.copyfile(src,dest);return True
                count=int(a.get('triangles',0));
                if count not in (0,100000,50000,20000):raise ValueError('Limite inválido')
                return self.start(p,'Exportação',lambda:self.blender(p,'export',dict(dest=str(dest),triangles=count)))
        raise ValueError('Método inválido')
    def rpc(self,request,ctx):
        try:
            d=json.loads(request.value); result=self.dispatch(d['method'],d.get('args',{})); return StringValue(value=json.dumps({'ok':True,'result':result},ensure_ascii=False))
        except Exception as e:return StringValue(value=json.dumps({'ok':False,'error':str(e)},ensure_ascii=False))
    def stream(self,request,ctx):
        after=int(request.value or 0)
        while ctx.is_active():
            with self.condition:
                if len(self.events)<=after:self.condition.wait(1)
                events=self.events[after:]
            for e in events:
                after=e['seq'];yield StringValue(value=json.dumps(e,ensure_ascii=False))
    def serve(self,token):
        def authorized(fn):
            def wrap(req,ctx):
                if dict(ctx.invocation_metadata()).get('x-forja-token')!=token:ctx.abort(grpc.StatusCode.UNAUTHENTICATED,'Token inválido')
                return fn(req,ctx)
            return wrap
        server=grpc.server(ThreadPoolExecutor(max_workers=8),options=[('grpc.max_send_message_length',256*1024**2),('grpc.max_receive_message_length',256*1024**2)])
        server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler('forja.Studio',{'Call':grpc.unary_unary_rpc_method_handler(authorized(self.rpc),request_deserializer=StringValue.FromString,response_serializer=StringValue.SerializeToString),'Watch':grpc.unary_stream_rpc_method_handler(authorized(self.stream),request_deserializer=StringValue.FromString,response_serializer=StringValue.SerializeToString)}),))
        port=server.add_insecure_port('127.0.0.1:0');server.start();return server,port
