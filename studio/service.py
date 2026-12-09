import base64
import concurrent.futures
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
import sys
import uuid
from pathlib import Path
import grpc
import psutil
from PIL import Image, ImageDraw
import novel
import engine
import mesh
import quality
import forja_pb2 as pb
import forja_pb2_grpc as rpc
from hull import reconstruct
from external import embedded_glb
from modeling import (ANGLES, ViewGenerator, ReconstructionEngine, approved_image, blender_path,
                      command, director, metrics, number, prepare, score)

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def uid(): return uuid.uuid4().hex
def valid(v):
    if not re.fullmatch("[a-f0-9]{32}",v): raise ValueError("ID inválido")
    return v
def now(): return time.time()

class Studio:
    def __init__(self,root,legacy=None):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.legacy=Path(legacy or ROOT)
        self.engine=ReconstructionEngine(self.legacy)
        self.heavy=threading.Lock()
        self.mutex=threading.RLock()
        self.cv=threading.Condition(self.mutex)
        self.shutdown=False
        self.active=None
        self.process=None
        self.stop=threading.Event()
        self.db=sqlite3.connect(self.root/"studio.db",check_same_thread=False)
        self.db.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,project TEXT,job TEXT,data TEXT);
        CREATE INDEX IF NOT EXISTS replay ON events(project,seq);""")
        with self.mutex:
            for j in self.all("jobs"):
                if j["status"] in ("running","queued","pausing","resource_pause"):
                    self.event(j,"paused","Execução interrompida. Retome o checkpoint.")
        self.thread=threading.Thread(target=self.work,daemon=True)
        self.thread.start()
        threading.Thread(target=self.guard_memory,daemon=True).start()
    def guard_memory(self):
        while not self.shutdown:
            time.sleep(1)
            with self.cv:
                if self.active and self.process and psutil.virtual_memory().available<4*1024**3:
                    j=self.get("jobs",self.active)
                    if j["status"]=="running":
                        self.event(j,"resource_pause","Reserva de RAM atingida. Processo encerrado no último checkpoint.",error="LOW_RAM")
                        self.stop.set();engine.kill_tree(self.process)
    def all(self,table):
        return [json.loads(r[0]) for r in self.db.execute("SELECT data FROM "+table+" ORDER BY rowid")]
    def get(self,table,key):
        row=self.db.execute("SELECT data FROM "+table+" WHERE id=?",(valid(key),)).fetchone()
        if not row: raise ValueError("ID desconhecido")
        return json.loads(row[0])
    def save(self,table,d,commit=True):
        self.db.execute("INSERT OR REPLACE INTO "+table+" VALUES (?,?)",(d["id"],json.dumps(d,allow_nan=False)))
        if commit: self.db.commit()
    def event(self,j,status,msg,percent=None,error=""):
        j.update(status=status,detail=msg[-4000:])
        self.db.execute("INSERT OR REPLACE INTO jobs VALUES (?,?)",(j["id"],json.dumps(j)))
        e=dict(project_id=j["project"],job_id=j["id"],stage=j["stage"],status=status,revision_id=j["base"],detail=msg[-4000:],
               elapsed_ms=int((now()-j["created"])*1000),error_code=error)
        if percent is not None: e["percent"]=percent
        self.db.execute("INSERT INTO events(project,job,data) VALUES (?,?,?)",(j["project"],j["id"],json.dumps(e)))
        self.db.commit()
        self.cv.notify_all()
    def project(self,pid): return self.root/valid(pid)
    def create(self,name):
        p=dict(id=uid(),name=str(name or "Oficina")[:80],head="",refs={},locks=[],revisions={},chat=[],brief="",redo=[],attempts=[])
        folder=self.project(p["id"])
        for sub in ("revs","assets","work"): (folder/sub).mkdir(parents=True)
        self.save("projects",p)
        return p
    def update(self,p,b):
        folder=self.project(p["id"])
        assets=folder/"assets"
        op=b["op"]
        if op in ("undo","redo","checkout"):
            if b.get("base")!=p["head"]: raise ValueError("Revisão desatualizada")
            if op=="undo":
                parent=p["revisions"].get(p["head"],{}).get("parent")
                if not parent: raise ValueError("Já está na primeira revisão")
                p["redo"].append(p["head"]); p["head"]=parent
            elif op=="redo":
                if not p["redo"]: raise ValueError("Sem revisão para refazer")
                p["head"]=p["redo"].pop()
            else:
                rev=valid(b["id"])
                if rev not in p["revisions"]: raise ValueError("Revisão desconhecida")
                p["head"]=rev; p["redo"]=[]
        elif op=="lock":
            if b["base"]!=p["head"] or b["part"] not in [t["id"] for t in p["revisions"][p["head"]]["parts"]]: raise ValueError("Seleção desatualizada")
            locks=set(p["locks"])
            if b["value"]: locks.add(b["part"])
            else: locks.discard(b["part"])
            p["locks"]=sorted(locks)
        elif op=="brief":
            p["brief"]=str(b["text"])[:6000]
            p["brief_data"]=next((msg["brief"] for msg in reversed(p["chat"]) if msg.get("brief") and msg["text"]==p["brief"]),None)
        elif op in ("sheet","view","adjust"):
            angle=str(b.get("angle",0))
            if int(angle) not in ANGLES: raise ValueError("Ângulo inválido")
            old=p["refs"].get(angle,{})
            if any(r.get("locked") for r in p["refs"].values()) if op=="sheet" else old.get("locked"): raise ValueError("Vista bloqueada")
            if op=="adjust":
                src=assets/old["original"]
            else:
                src=assets/(valid(b["asset"])+".input")
            if op=="sheet":
                keys=[uid()+".png" for _ in ANGLES]
                boxes=ViewGenerator().split(src,assets,keys)
                items=zip(ANGLES,keys,boxes)
            else:
                key=uid()+".png"
                prepare(src,assets/key,b.get("crop"),b.get("rotation",0))
                items=[(angle,key,b.get("crop"))]
            for angle,key,box in items:
                p["refs"][str(angle)]=dict(original=src.name,image=key,aligned=key,crop=box,rotation=b.get("rotation",0),inferred=bool(op=="adjust" and old.get("inferred")),mask="",approved=False,locked=False,calibrated=False)
            if op=="sheet" and src.stat().st_size==(ROOT/"assets"/"referencia-svartalfheim.webp").stat().st_size and hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256((ROOT/"assets"/"referencia-svartalfheim.webp").read_bytes()).digest():
                specs=json.loads((ROOT/"assets"/"svartalfheim-masks.json").read_text())
                with Image.open(src) as original:
                    for a,spec in specs.items():
                        r=p["refs"][a]
                        box=spec["box"]; x,y,X,Y=box
                        original.crop(box).save(assets/r["image"])
                        m=Image.new("L",original.size)
                        pen=ImageDraw.Draw(m)
                        for poly in spec["polygons"]: pen.polygon([tuple(v) for v in poly],fill=255)
                        key=uid()+".png"; m.crop(box).save(assets/key)
                        scale=(Y-y)/450
                        align=[scale,((x+X)/2-spec["center"])/450,((y+Y)/2-238)/450]
                        r.update(mask=key,crop=[x/original.width,y/original.height,X/original.width,Y/original.height],alignment=align)
                        aligned=uid()+".png"; approved_image(assets/r["image"],assets/key,align).save(assets/aligned);r["aligned"]=aligned
        elif op in ("approve","lock_view"):
            r=p["refs"][str(b["angle"])]
            if op=="lock_view": r["locked"]=bool(b["value"])
            else:
                if r["locked"]: raise ValueError("Vista bloqueada")
                mask=None
                if b.get("mask"):
                    raw=base64.b64decode(b["mask"],validate=True)
                    if len(raw)>3_000_000: raise ValueError("Máscara grande demais")
                    with Image.open(io.BytesIO(raw)) as img:
                        if max(img.size)>1600: raise ValueError("Dimensões da máscara inválidas")
                        m=img.convert("L")
                        if not m.getbbox(): raise ValueError("Máscara vazia")
                        mask=assets/(uid()+".png"); m.save(mask)
                align=b.get("alignment",[.9,0,0])
                im=approved_image(assets/r["image"],mask,align)
                key=uid()+".png"; im.save(assets/key)
                r.update(aligned=key,alignment=align,approved=True,mask=mask.name if mask else "",calibrated=bool(mask and b.get("calibrated")))
        else: raise ValueError("Comando de projeto inválido")
        self.save("projects",p)
        return p
    def enqueue(self,p,kind,b,base):
        if base!=p["head"]: raise ValueError("Revisão mudou; atualize a seleção")
        if kind not in ("import","generate","edit","chat","iterate","analyze","novel"): raise ValueError("Tarefa inválida")
        if kind=="generate" and (set(p["refs"])!={str(a) for a in ANGLES} or not all(r["approved"] for r in p["refs"].values())): raise ValueError("Aprove as quatro vistas")
        if kind in ("generate","import") and p["locks"]: raise ValueError("Remova bloqueios antes de substituir a base")
        if kind=="import":
            source=self.project(p["id"])/"assets"/(valid(b["asset"])+".input")
            engine.glb_stats(source)
            embedded_glb(source)
        if kind in ("edit","iterate") and not base: raise ValueError("Carregue a malha primeiro")
        if kind=="edit":
            if not 1<=len(b["actions"])<=4: raise ValueError("Lote inválido")
            for a in b["actions"]: command(a,p["revisions"][base]["parts"],p["locks"])
        if kind=="chat" and not str(b.get("message","")).strip(): raise ValueError("Mensagem vazia")
        if kind=="iterate":
            number(b.get("cycles",5),1,30); number(b.get("minutes",0),0,1440); number(b.get("target",85),1,100)
            if not any(r.get("calibrated") for r in p["refs"].values()): raise ValueError("Aprove uma máscara e seu alinhamento antes de iterar")
        j=dict(id=uid(),project=p["id"],base=base,kind=kind,stage="prepare",b=b,created=now(),cycle=0,
               refs=hashlib.sha256(json.dumps(p["refs"],sort_keys=True).encode()).hexdigest())
        self.event(j,"queued","Na fila sequencial")
        return j
    def action(self,j,op):
        if op=="resume":
            if j["status"]!="paused": raise ValueError("Trabalho não está pausado")
            self.event(j,"queued","Retomando checkpoint")
        elif j["status"] in ("running","queued","paused","pausing"):
            status="canceled" if op=="cancel" else "paused"
            if j["id"]==self.active and op=="pause": status="pausing"
            self.event(j,status,"Cancelado" if op=="cancel" else "Pausa solicitada")
            if op=="cancel" and self.active==j["id"]:
                self.stop.set()
                if self.process: engine.kill_tree(self.process)
        return j
    def check(self,j,p):
        if self.shutdown or self.stop.is_set(): raise InterruptedError("Cancelado")
        if p["head"]!=j["base"]: raise ValueError("Revisão de origem mudou. Resultado não aplicado.")
        if j["kind"] not in ("import","chat") and j["refs"]!=hashlib.sha256(json.dumps(p["refs"],sort_keys=True).encode()).hexdigest(): raise ValueError("Referências alteradas. Solicite nova avaliação.")
        if j["kind"] in ("generate","import") and p["locks"]: raise ValueError("Base bloqueada")
    def track(self,proc):
        with self.mutex:
            self.process=proc
            if proc and self.stop.is_set(): engine.kill_tree(proc)
    def log(self,j,msg,pct=None):
        with self.mutex:
            fresh=self.get("jobs",j["id"])
            if fresh["status"]=="running": self.event(fresh,"running",msg,pct)
    def consult(self,work,folder,state,message,selected,model):
        key=uid(); request=work/(key+".request.json");response=work/(key+".response.json")
        request.write_text(json.dumps(dict(project=str(folder),state=state,message=message,selected=selected,model=model)),encoding="utf8")
        try:
            proc=subprocess.Popen([sys.executable,str(HERE/"director_task.py"),str(request),str(response)],
                        creationflags=engine.NO_WINDOW,start_new_session=os.name!="nt")
            self.track(proc)
            code=proc.wait()
            if self.stop.is_set(): raise InterruptedError("Revisão interrompida")
            if code or not response.exists(): raise RuntimeError("Falha no processo local de revisão")
            result=json.loads(response.read_text(encoding="utf8"))
            if "error" in result: raise RuntimeError(result["error"])
            return result["answer"]
        finally:
            self.track(None);request.unlink(missing_ok=True);response.unlink(missing_ok=True)
    def bake(self,j,src,dest,actions,camera):
        if src.suffix!=".blend": embedded_glb(src)
        exe=blender_path()
        if not exe: raise ValueError("Blender ausente. Instale-o ou configure FORJA_BLENDER.")
        dest.mkdir(exist_ok=True)
        (dest/"job.json").write_text(json.dumps(dict(source=str(src),out=str(dest),camera=camera,actions=actions)),encoding="utf8")
        args=[exe,"-b","-t","2","--disable-autoexec","--python-exit-code","9","-P",str(HERE/"worker.py"),"--",str(dest/"job.json")]
        with (dest/"blender.log").open("w",encoding="utf8") as log:
            proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,creationflags=engine.NO_WINDOW,start_new_session=os.name!="nt")
            self.track(proc)
            code=proc.wait()
            self.track(None)
        if code: raise RuntimeError("Blender falhou. "+(dest/"blender.log").read_text(encoding="utf8",errors="replace")[-1200:])
        engine.glb_stats(dest/"mesh.glb")
    def step(self,j,p):
        folder=self.project(p["id"])
        work=folder/"work"/j["id"]
        work.mkdir(exist_ok=True)
        b=j["b"]; kind=j["kind"]
        rev=p["revisions"].get(j["base"],{})
        self.check(j,p)
        if kind=="novel":
            if not p["brief"].strip(): raise ValueError("Aprove o brief de identidade antes de inferir vistas.")
            front=p["refs"].get("0")
            if not front or not front["approved"]: raise ValueError("Aprove a referência frontal")
            missing=[a for a in (45,90,180) if str(a) not in p["refs"]]
            if not missing: return "done","As quatro vistas já existem."
            angle=missing[0]; key=uid()+".png"
            novel.generate(folder/"assets"/front["aligned"],angle,folder/"assets"/key,self.stop,lambda msg:self.log(j,msg))
            with self.mutex:
                fresh=self.get("projects",p["id"]);self.check(j,fresh)
                fresh["refs"][str(angle)]=dict(original=key,image=key,aligned=key,crop=None,rotation=0,mask="",approved=False,locked=False,calibrated=False,inferred=True)
                self.save("projects",fresh)
                j["refs"]=hashlib.sha256(json.dumps(fresh["refs"],sort_keys=True).encode()).hexdigest()
            return ("prepare" if len(missing)>1 else "done"),"Vista inferida; revise a identidade e as áreas ocultas."
        if j["stage"]=="prepare" and kind=="generate" and b.get("provider")=="hull":
            if not all(r.get("calibrated") and not r.get("inferred") for r in p["refs"].values()):
                raise ValueError("Calibre as quatro máscaras independentes para reconstrução por silhuetas.")
            grid={128:96,192:128,256:160,320:184,384:208}.get(b.get("resolution",192))
            if not grid: raise ValueError("Resolução inválida")
            result=reconstruct({a:folder/"assets"/r["aligned"] for a,r in p["refs"].items()},work/"mesh.glb",grid)
            (work/"hull.json").write_text(json.dumps(result))
            return "bake","Interseção de silhuetas calculada em CPU"
        if j["stage"]=="prepare" and kind=="generate":
            helptext=self.engine.probe()
            (work/"engine-help.txt").write_text(helptext,encoding="utf8")
            provider=b.get("provider","auto")
            if provider not in ("cpu","dml","auto","cpu-light"): raise ValueError("Provider inválido")
            res=b.get("resolution",192)
            if res not in engine.PRESETS.values(): raise ValueError("Resolução inválida")
            src=folder/"assets"/p["refs"]["0"]["aligned"]
            cache=self.root/"cache"; cache.mkdir(exist_ok=True)
            mask=p["refs"]["0"].get("mask")
            keep=False
            if mask:
                with Image.open(folder/"assets"/mask) as m: keep=m.getextrema()[0]<128
            if keep and "--keep-background" not in helptext: raise ValueError("A CLI não anuncia suporte a máscaras prontas")
            if provider=="cpu-light" and "--light" not in helptext: raise ValueError("A CLI não anuncia CPU econômica")
            key=engine.file_key(src,res,keep,self.engine.path,provider)
            hit=cache/(key+".glb")
            if not hit.is_file():
                engine.run_job(self.engine.path,src,work,engine.model_folder(self.engine.path,self.legacy/"modelos"),res,provider,keep,
                    lambda t,v:self.log(j,str(v),v if t=="progress" else None),self.stop,self.track,timeout=6*3600)
                tmp=cache/(uid()+".tmp"); shutil.copyfile(work/"mesh.glb",tmp); tmp.replace(hit)
            else:
                engine.glb_stats(hit); shutil.copyfile(hit,work/"mesh.glb"); self.log(j,"Cache de reconstrução reutilizado")
            for item in sorted(cache.glob("*.glb"),key=lambda f:f.stat().st_mtime)[:-8]: item.unlink()
            return "bake","Base Modelado disponível"
        if kind in ("chat","analyze") or (kind=="iterate" and j["stage"]=="prepare"):
            if kind=="iterate" and j["b"].get("minutes") and now()-j["created"]>60*b["minutes"]: return "done","Orçamento de tempo atingido"
            msg=b.get("message") or ("Descreva a identidade e incertezas de cada vista em um brief para aprovação." if kind=="analyze" else "Critique a revisão e proponha ajustes locais para reduzir os erros medidos.")
            p["_vision_required"]=kind!="chat"
            p["_brief_request"]=kind=="analyze"
            ans=self.consult(work,folder,p,msg,b.get("selected"),b.get("model"))
            with self.mutex:
                fresh=self.get("projects",p["id"]); self.check(j,fresh)
                fresh["chat"].append(dict(role="user",text=msg,base=j["base"]))
                fresh["chat"].append(dict(role="assistant",text=ans["message"],brief=ans.get("brief"),critical=ans["critical"],actions=ans["actions"],base=j["base"]))
                self.save("projects",fresh)
            if kind!="iterate": return "done","Resposta salva no projeto"
            if not ans["actions"]: return "done","Sem correção executável; selecione uma peça ou acrescente referência"
            j["actions"]=ans["actions"]; j["critical"]=ans["critical"]
            return "bake","Proposta validada"
        if kind=="import": src=folder/"assets"/(valid(b["asset"])+".input")
        elif kind=="generate": src=work/"mesh.glb"
        else: src=folder/"revs"/j["base"]/"source.blend"
        actions=j.get("actions",b.get("actions",[]))
        for a in actions: command(a,rev["parts"],p["locks"])
        rid=uid()
        dest=folder/"revs"/rid
        self.bake(j,src,dest,actions,rev.get("camera") if kind in ("edit","iterate") else dict(center=[0,0,0],scale=1) if b.get("provider")=="hull" else None)
        meta=json.loads((dest/"meta.json").read_text(encoding="utf8"))
        meta.update(parent=j["base"],actions=actions,metrics=metrics(dest,p["refs"]),created=now())
        with self.mutex:
            fresh=self.get("projects",p["id"]); self.check(j,fresh)
            for a in actions: command(a,rev["parts"],fresh["locks"])
            for locked in fresh["locks"]:
                old=next((v for v in rev.get("parts",[]) if v["id"]==locked),None)
                new=next((v for v in meta["parts"] if v["id"]==locked),None)
                if old!=new: raise ValueError("Peça bloqueada mudou; revisão recusada")
            if kind=="iterate":
                weights=b.get("weights",[.4,.2,.2,.2])
                before=score(metrics(src.parent,p["refs"]),weights)
                after=score(meta["metrics"],weights)
                geometry_ok=sum(v["degenerate"] for v in meta["parts"])<=sum(v["degenerate"] for v in rev["parts"])
                critical=j.get("critical",[])
                outcome=geometry_ok and before is not None and after is not None and after>before+.05
                if outcome:
                    preview=copy.deepcopy(fresh); preview["head"]=rid; preview["revisions"][rid]=meta

            else: outcome=True
        if kind=="iterate" and outcome:
            preview["_vision_required"]=True
            review=self.consult(work,folder,preview,"Verifique as falhas críticas após a edição e liste apenas as presentes. Sem novas ações.",None,b.get("model"))
            if review["critical"]: outcome=False
        with self.mutex:
            fresh=self.get("projects",p["id"]); self.check(j,fresh)
            for a in actions: command(a,rev["parts"],fresh["locks"])
            if kind=="iterate":
                fresh["attempts"].append(dict(id=rid,base=j["base"],before=before,after=after,accepted=bool(outcome),actions=actions))
                if not outcome:
                    self.save("projects",fresh)
                    return "done","Tentativa descartada. Estagnação ou falha crítica; revisão anterior preservada."
            fresh["revisions"][rid]=meta; fresh["head"]=rid; fresh["redo"]=[]
            j["base"]=rid
            stage,msg="done","Revisão disponível para aprovação visual"
            if kind=="iterate":
                j["cycle"]+=1
                if j["cycle"]<b.get("cycles",5) and after<b.get("target",85): stage,msg="prepare","Melhoria aceita; próximo ciclo"
            previous=self.get("jobs",j["id"])
            j["stage"]=stage
            self.save("projects",fresh,commit=False)
            self.event(j,"done" if stage=="done" else "paused" if previous["status"]=="pausing" else "queued",msg)
            return stage,msg
    def work(self):
        while True:
            with self.cv:
                if self.shutdown: return
                j=next((j for j in self.all("jobs") if j["status"]=="queued"),None)
                if not j: self.cv.wait(1); continue
                if psutil.virtual_memory().available < 4*1024**3:
                    self.event(j,"paused","RAM disponível abaixo da reserva de 4 GiB. Retome após liberar memória.",error="LOW_RAM")
                    continue
                self.active=j["id"]; self.stop.clear()
                self.event(j,"running","Executando "+j["kind"]+" / "+j["stage"])
                p=self.get("projects",j["project"])
            try:
                with self.heavy: stage,msg=self.step(j,p)
                with self.cv:
                    current=self.get("jobs",j["id"])
                    if current["status"] not in ("canceled","paused","done","queued"):
                        j["stage"]=stage
                        self.event(j,"done" if stage=="done" else "paused" if current["status"]=="pausing" else "queued",msg)
            except Exception as e:
                with self.cv:
                    current=self.get("jobs",j["id"])
                    if current["status"] not in ("canceled","paused"):
                        oom=current["status"]=="resource_pause" or isinstance(e,MemoryError) or any(k in str(e).lower() for k in ("out of memory","bad allocation"))
                        self.event(current,"paused" if oom else "failed",str(e) or type(e).__name__,error="LOW_RAM" if oom else type(e).__name__)
            finally:
                with self.cv: self.active=None; self.process=None; self.cv.notify_all()
    def close(self):
        with self.cv:
            self.shutdown=True
            if self.active:
                self.stop.set()
                current=self.get("jobs",self.active)
                if current["status"] in ("running","pausing"):
                    self.event(current,"paused","Aplicativo fechado; retome o último checkpoint.")
            if self.process: engine.kill_tree(self.process)
            self.cv.notify_all()
