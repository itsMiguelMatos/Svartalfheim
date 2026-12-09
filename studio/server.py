import hmac
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
import grpc
import psutil
import quality
import engine
import mesh
import service
from service import pb,rpc,blender_path,uid,valid

class API:
    def __init__(self,store,token):
        self.store=store
        self.token=token
    def auth(self,ctx):
        supplied=dict(ctx.invocation_metadata()).get("authorization","")
        if not hmac.compare_digest(self.token,supplied): ctx.abort(grpc.StatusCode.UNAUTHENTICATED,"Sessão inválida")
    def dispatch(self,name,req,ctx):
        self.auth(ctx)
        s=self.store
        try:
            b=json.loads(req.json or "{}")
            if name=="GetCapabilities":
                if b.get("telemetry"):
                    return dict(ram_available=psutil.virtual_memory().available,gpu=engine.gpu_info())
                if b.get("reload"):
                    with s.cv: s.engine=service.ReconstructionEngine(s.legacy)
                try:
                    model_caps=__import__("modeling").local_models()
                    models=list(model_caps)
                    ollama="online"
                except Exception: models=[]; model_caps={}; ollama="offline"
                try: novel=service.novel.probe(); novel_reason=""
                except Exception as e: novel=None; novel_reason=str(e)
                return dict(novel=novel,novel_reason=novel_reason,ollama=ollama,models=models,vision=[name for name,v in model_caps.items() if v],blender=blender_path(),modelado=s.engine.path,gpu=engine.gpu_info(),
                            ram_available=psutil.virtual_memory().available,views="manual / prancha",single_view=True)
            with s.cv:
                if name=="CreateProject": return s.create(b.get("name"))
                if name=="GetProject" and not req.project_id: return [dict(id=p["id"],name=p["name"]) for p in s.all("projects")]
                p=s.get("projects",req.project_id)
                if name=="GetProject":
                    p["jobs"]=[j for j in s.all("jobs") if j["project"]==p["id"]][-50:]
                    return p
                if name=="UpdateProject" and b.get("op")=="cache":
                    cache=s.root/"cache"
                    if b.get("key"):
                        if s.active: raise ValueError("Aguarde o checkpoint para limpar o cache")
                        key=b["key"]
                        if not service.re.fullmatch("[a-f0-9]{20}",key): raise ValueError("Chave inválida")
                        (cache/(key+".glb")).unlink(missing_ok=True)
                    return [{"key":f.stem,"mib":round(f.stat().st_size/2**20,1)} for f in cache.glob("*.glb")]
                if name=="UpdateProject": return s.update(p,b)
                if name in ("ApplyEdit","StartJob","SubmitInstruction"):
                    kind={"ApplyEdit":"edit","SubmitInstruction":"chat"}.get(name,b.get("kind"))
                    return s.enqueue(p,kind,b,req.base_revision_id)
                if name=="ExportAsset":
                    rev=valid(req.base_revision_id)
                    if rev not in p["revisions"]: raise ValueError("Revisão desconhecida")
                    fmt=b.get("format","glb")
                    if fmt not in ("glb","obj","ply","stl"): raise ValueError("Formato inválido")
                    folder=s.project(p["id"]); source=folder/"revs"/rev/"mesh.glb"
                    key=uid()+"."+fmt; dest=folder/"assets"/key
                else:
                    j=s.get("jobs",req.job_id)
                    if j["project"]!=p["id"]: raise ValueError("Projeto incorreto")
                    if name=="GetJob": return j
                    return s.action(j,{"PauseJob":"pause","CancelJob":"cancel","ResumeJob":"resume"}[name])
            if fmt=="glb" and not any(b.get(k) for k in ("target","clean","ground")): service.shutil.copyfile(source,dest)
            else:
                if not s.heavy.acquire(blocking=False): raise ValueError("Tarefa em processamento. A exportação GLB original continua disponível.")
                try:
                    model=mesh.load_glb(source)
                    if b.get("clean"): model=mesh.remove_floaters(model)
                    if b.get("ground"): model=mesh.place_on_ground(model)
                    if b.get("target"): model=mesh.decimate(model,int(service.number(b["target"],100,200000)))
                    mesh.SAVERS[fmt.upper()](dest,model)
                finally: s.heavy.release()
            return dict(asset=key)
        except Exception as e: ctx.abort(grpc.StatusCode.FAILED_PRECONDITION,str(e))
    def WatchJob(self,req,ctx):
        self.auth(ctx)
        seq=req.after_seq
        with self.store.cv: self.store.get("projects",req.project_id)
        while ctx.is_active():
            with self.store.cv:
                rows=self.store.db.execute("SELECT seq,data FROM events WHERE project=? AND seq>? AND (?='' OR job=?) ORDER BY seq LIMIT 100",
                    (req.project_id,seq,req.job_id,req.job_id)).fetchall()
                if not rows: self.store.cv.wait(.5)
            for seq,data in rows: yield pb.Event(seq=seq,**json.loads(data))

def install(name):
    def handler(self,req,ctx):
        return pb.Result(json=json.dumps(self.dispatch(name,req,ctx),ensure_ascii=False,allow_nan=False))
    setattr(API,name,handler)
for descriptor in pb.DESCRIPTOR.services_by_name.values():
    for method in descriptor.methods:
        if method.name!="WatchJob": install(method.name)

def start(root,legacy=None):
    store=service.Studio(root,legacy)
    token=service.secrets.token_hex(32)
    api=API(store,token)
    server=grpc.server(ThreadPoolExecutor(max_workers=12))
    for group in pb.DESCRIPTOR.services_by_name:
        getattr(rpc,"add_"+group+"Servicer_to_server")(api,server)
    port=server.add_insecure_port("127.0.0.1:0")
    server.start()
    return server,store,port,token
