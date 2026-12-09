"""Reference preparation, bounded commands, independently measured revision evidence."""
import base64
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter, ImageDraw
import engine
import quality
import prep

ANGLES = (0,45,90,180)
OPS = ("scale_region","move_region","set_material","split_region","add_prop")

def number(value,low,high):
    if type(value) not in (int,float) or not low <= value <= high: raise ValueError(f"Número fora de [{low}, {high}]")
    return value

def command(a, parts, locks):
    op=a.get("op")
    key=a.get("part_id")
    if key not in {p["id"] for p in parts}: raise ValueError("Selecione uma peça da revisão atual")
    if key in locks: raise ValueError("Peça bloqueada")
    a=dict(a)
    if op=="scale_region":
        if a.get("axis") not in ("x","y","z") or a.get("pivot") not in ("min","max","center"): raise ValueError("Eixo/pivô inválido")
        number(a.get("factor"),.65,1.5)
    elif op=="move_region":
        v=a.get("vector",[])
        if len(v)!=3: raise ValueError("Vetor exige 3 componentes")
        for n in v: number(n,-1,1)
    elif op=="set_material":
        if not re.fullmatch("#[0-9a-fA-F]{6}",str(a.get("color"))): raise ValueError("Cor inválida")
        for k in ("metallic","roughness"): number(a.get(k),0,1)
    elif op=="add_prop":
        if len(a.get("direction",[]))!=3: raise ValueError("Direção incompleta")
        vec=[number(v,-1,1) for v in a["direction"]]
        if sum(v*v for v in vec)<.1: raise ValueError("Direção inválida")
        number(a.get("length"),.15,1.5)
        if len(a.get("anchor",[]))!=3: raise ValueError("Selecione a posição de encaixe")
        for n in a["anchor"]: number(n,-100000,100000)
    elif op=="split_region":
        if len(a.get("rect",[]))!=4: raise ValueError("Use um retângulo")
        x,z,X,Z=[number(n,0,1) for n in a["rect"]]
        if x>=X or z>=Z or not 1<=len(a.get("name",""))<=64: raise ValueError("Região inválida")
    else: raise ValueError("Operação sem executor: "+str(op))
    return a

def prepare(path, dest, crop=None, rotation=0):
    with Image.open(path) as original:
        im=ImageOps.exif_transpose(original).convert("RGBA")
    if crop:
        x,y,X,Y=[number(i,0,1) for i in crop]
        if X<=x or Y<=y: raise ValueError("Recorte inválido")
        im=im.crop((int(x*im.width),int(y*im.height),math.ceil(X*im.width),math.ceil(Y*im.height)))
    if rotation not in (0,90,180,270): raise ValueError("Rotação inválida")
    im=im.rotate(rotation,expand=True)
    im.thumbnail((1400,1400))
    im.save(dest)
    return im

def approved_image(path,mask,alignment):
    with Image.open(path) as src: im=src.convert("RGBA")
    if mask:
        with Image.open(mask) as src: im.putalpha(src.convert("L").resize(im.size,Image.Resampling.NEAREST))
    scale,dx,dy=alignment
    number(scale,.15,2); number(dx,-1,1); number(dy,-1,1)
    ratio=320*scale/max(im.size)
    im=im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))),Image.Resampling.LANCZOS)
    canvas=Image.new("RGBA",(320,320))
    canvas.alpha_composite(im,((320-im.width)//2+round(320*dx),(320-im.height)//2+round(320*dy)))
    return canvas

def metrics(folder,refs):
    scores={}
    for angle,r in refs.items():
        if r.get("inferred") or not r.get("approved") or not r.get("mask") or not r.get("calibrated"): continue
        ref=np.asarray(Image.open(folder.parent.parent/"assets"/r["aligned"]).convert("RGBA"))
        cur=np.asarray(Image.open(folder/(angle+".png")).convert("RGBA"))
        a,b=ref[:,:,3]>127,cur[:,:,3]>127
        overlap=a&b
        union=(a|b).sum()
        if not a.any() or not union: continue
        def boundary(m):
            im=Image.fromarray(m.astype("uint8")*255)
            return m & ~(np.asarray(im.filter(ImageFilter.MinFilter(3)))>0)
        aa,bb=boundary(a),boundary(b)
        def expanded(m): return np.asarray(Image.fromarray(m.astype("uint8")*255).filter(ImageFilter.MaxFilter(5)))>0
        match=(aa&expanded(bb)).sum()+(bb&expanded(aa)).sum()
        ay,ax=np.where(a); by,bx=np.where(b)
        err=(abs(np.ptp(ax)-np.ptp(bx))+abs(np.ptp(ay)-np.ptp(by)))/640 if len(bx) else 1
        scores[angle]=dict(iou=float(overlap.sum()/union),contour_error=float(1-match/max(1,aa.sum()+bb.sum())),
                           span_error=float(err),rgb_error=float(np.abs(ref[:,:,:3][overlap].astype(float)-cur[:,:,:3][overlap]).mean()/255) if overlap.any() else 1.)
    return scores

def score(ms,weights):
    if not ms: return None
    w=[number(float(x),0,1) for x in weights]
    if len(w)!=4 or not sum(w): raise ValueError("Pesos inválidos")
    return float(np.mean([np.average([s['iou'],1-s['contour_error'],1-s['span_error'],1-s['rgb_error']],weights=w) for s in ms.values()]))*100

def blender_path():
    explicit=os.environ.get("FORJA_BLENDER")
    if explicit and Path(explicit).is_file(): return explicit
    path=shutil.which("blender")
    if path: return path
    matches=sorted(Path(os.getenv("ProgramFiles",r"C:\Program Files")).glob("Blender Foundation/Blender */blender.exe"))
    return str(matches[-1]) if matches else None

class ReconstructionEngine:
    name="Modelado / TripoSR"
    input_angles=(0,)
    def __init__(self,legacy):
        self.legacy=legacy
        cfg=legacy/"config.json"
        saved=json.loads(cfg.read_text(encoding="utf8")).get("engine","") if cfg.is_file() else ""
        paths=[os.getenv("FORJA_MODELADO",""),saved,r"D:\Modelado\modelado-cli.exe",engine.find_engine()]
        self.path=next((str(Path(p).resolve()) for p in paths if p and Path(p).is_file()),None)
    def probe(self):
        if not self.path: raise ValueError("Modelado ausente. Configure FORJA_MODELADO ou instale em D:\\Modelado")
        result=subprocess.run([self.path,"--help"],cwd=Path(self.path).parent,capture_output=True,text=True,errors="replace",timeout=25,creationflags=engine.NO_WINDOW)
        helptext=result.stdout+result.stderr
        if result.returncode or not all(k in helptext for k in ("--provider","--resolution")): raise ValueError("CLI incompatível com o contrato object da v0.4")
        return helptext

class ViewGenerator:
    """Conservative provider: independent manual angles or crops, no inferred angles."""
    def split(self,path,directory,ids):
        boxes=[(i/4,0,(i+1)/4,1) for i in range(4)]
        for key,box in zip(ids,boxes): prepare(path,directory/key,box)
        return boxes

SCHEMA={"type":"object","properties":{"message":{"type":"string"},"critical":{"type":"array","items":{"type":"string"}},
        "actions":{"type":"array","maxItems":4,"items":{"type":"object","properties":{
            "op":{"enum":list(OPS[:3])},"part_id":{"type":"string"},"axis":{"enum":["x","y","z"]},
            "pivot":{"enum":["min","max","center"]},"factor":{"type":"number"},"vector":{"type":"array","items":{"type":"number"}},
            "color":{"type":"string"},"metallic":{"type":"number"},"roughness":{"type":"number"}},"required":["op","part_id"]}}},
        "required":["message","critical","actions"]}

def local_models():
    tags=quality.request("/api/tags",timeout=5).get("models",[])
    out={}
    for item in tags:
        name=item.get("name","")
        if not name or "cloud" in name.lower() or item.get("remote_host") or item.get("remote_model"): continue
        info=quality.request("/api/show",{"model":name},timeout=8)
        if info.get("remote_host") or info.get("remote_model"): continue
        out[name]="vision" in info.get("capabilities",[])
    return out

def director(project,state,message,selected,model):
    capabilities=local_models()
    if model and model not in capabilities: raise ValueError("Modelo local indisponível")
    model=model or next((name for name,vision in capabilities.items() if vision),None) or next(iter(capabilities),None)
    if not model: raise ValueError("Nenhum modelo local instalado no Ollama")
    vision=capabilities[model]
    if not vision and state.get("_vision_required"): raise ValueError("Esta tarefa exige um modelo vision instalado")
    rev=state["revisions"].get(state["head"],{})
    images=[]
    labels=[]
    for angle,r in state["refs"].items():
        labels.append("Referência fornecida "+angle+"°")
        images.append(project/"assets"/r["aligned"])
        if rev:
            labels.append("Render da malha "+angle+"°")
            images.append(project/"revs"/state["head"]/(angle+".png"))
    context={k:state[k] for k in ("brief","locks","head")}
    context.update(parts=rev.get("parts",[]),metrics=rev.get("metrics",{}),history=state["chat"][-10:],selected=selected,images=labels)
    prompt=("Responda em português. Compare por ângulo e região. Liste falhas críticas (lança, membros fundidos, capacete e capa). "
            "Se a peça for ambígua solicite seleção. Não invente resultados nem IDs. Eixos locais Blender Z altura. "
            "Proponha até quatro operações limitadas somente quando solicitadas e justificadas. Contexto: "+json.dumps(context,ensure_ascii=False)+"\nUsuário: "+message)
    if not vision:
        prompt+=" Modelo sem visão: responda somente a partir de texto, métricas e seleção. Não descreva imagens."
    briefing=bool(state.get("_brief_request"))
    schema=SCHEMA
    if briefing:
        schema={"type":"object","properties":{"identity":{"type":"string"},"palette":{"type":"array","items":{"type":"string"}},
                "parts":{"type":"array","items":{"type":"string"}},"angles":{"type":"array","items":{"type":"string"}},
                "uncertainties":{"type":"array","items":{"type":"string"}}},"required":["identity","palette","parts","angles","uncertainties"]}
    sheet=None
    if vision and images:
        cols=min(4,len(images)); rows=math.ceil(len(images)/cols)
        sheet=Image.new("RGB",(cols*256,rows*280),(100,100,100))
        pen=ImageDraw.Draw(sheet)
        for i,(path,label) in enumerate(zip(images,labels)):
            with Image.open(path) as src:
                im=src.convert("RGBA");im.thumbnail((256,256))
                x=(i%cols)*256;y=(i//cols)*280
                sheet.paste(im,(x+(256-im.width)//2,y),im);pen.text((x+4,y+258),label,fill="white")
    with tempfile.TemporaryDirectory() as tmp:
        paths=[]
        if sheet:
            path=Path(tmp)/"comparacao.png";sheet.save(path);paths=[path]
        answer=quality.ask(model,prompt,paths,schema)
    if briefing:
        if not isinstance(answer.get("identity"),str) or any(not isinstance(answer.get(k),list) or any(not isinstance(v,str) for v in answer[k]) for k in ("palette","parts","angles","uncertainties")): raise ValueError("Brief inválido")
        summary=answer["identity"]+"\n"+"\n".join(title+" · "+", ".join(answer[key]) for title,key in [("Paleta","palette"),("Peças","parts"),("Vistas","angles"),("Incertezas","uncertainties")])
        return dict(message=summary,brief=answer,actions=[],critical=[])
    if not isinstance(answer.get("message"),str) or not isinstance(answer.get("critical"),list) or not isinstance(answer.get("actions"),list) or len(answer["actions"])>4: raise ValueError("Resposta estruturada inválida")
    answer["actions"]=[command(a,rev.get("parts",[]),state["locks"]) for a in answer["actions"]]
    if selected and any(a["part_id"]!=selected for a in answer["actions"]): raise ValueError("Proposta fora da seleção")
    return answer
