"""Optional view-conditioned image backend. Uses a dedicated, local, CPU ComfyUI instance."""
import io
import json
import os
import time
import urllib.parse
import urllib.request
import uuid
import psutil
from PIL import Image
import quality

BASE="http://127.0.0.1:8188"
NODES=("ImageOnlyCheckpointLoader","LoadImage","StableZero123_Conditioning","KSampler","VAEDecode","SaveImage")

def request(path,data=None,content="application/json",binary=False):
    req=urllib.request.Request(BASE+path,data=data if isinstance(data,bytes) else json.dumps(data).encode() if data is not None else None,
                               headers={"Content-Type":content})
    with quality.OPENER.open(req,timeout=12) as r: raw=r.read(24*1024**2+1)
    if len(raw)>24*1024**2: raise ValueError("Resposta ComfyUI excede o limite")
    return raw if binary else json.loads(raw)

def probe():
    if not os.getenv("FORJA_ZERO123"): raise ValueError("Configure FORJA_ZERO123 com o nome do checkpoint instalado.")
    stats=request("/system_stats")
    if not stats.get("devices") or not all(d.get("type")=="cpu" for d in stats["devices"]): raise ValueError("Use uma instância ComfyUI dedicada com --cpu")
    if psutil.virtual_memory().available<10*1024**3: raise ValueError("Menos de 10 GiB de RAM disponível para testar Zero123")
    loader={}
    for name in NODES:
        info=request("/object_info/"+name)
        if name not in info: raise ValueError("Nó ausente: "+name)
        if name==NODES[0]: loader=info[name]
    model=os.environ["FORJA_ZERO123"]
    ckpts=loader["input"]["required"]["ckpt_name"][0]
    if model not in ckpts or "zero" not in model.lower() or "123" not in model: raise ValueError("Checkpoint Zero123 não encontrado no ComfyUI")
    return model

def generate(source,angle,dest,stop,notify):
    ckpt=probe()
    boundary=uuid.uuid4().hex; name="forja-"+boundary+".png"
    im=Image.open(source).convert("RGBA"); im.thumbnail((256,256))
    canvas=Image.new("RGB",(256,256),"white");canvas.paste(im,((256-im.width)//2,(256-im.height)//2),im)
    buf=io.BytesIO();canvas.save(buf,"PNG")
    raw=(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode()+buf.getvalue()+f'\r\n--{boundary}--\r\n'.encode())
    uploaded=request("/upload/image",raw,"multipart/form-data; boundary="+boundary)
    graph={}
    def node(i,kind,**inputs):graph[str(i)]={"class_type":kind,"inputs":inputs}
    node(1,NODES[0],ckpt_name=ckpt)
    node(2,NODES[1],image=uploaded["name"])
    node(3,NODES[2],clip_vision=["1",1],init_image=["2",0],vae=["1",2],width=256,height=256,batch_size=1,elevation=0.,azimuth=float(angle))
    node(4,NODES[3],model=["1",0],positive=["3",0],negative=["3",1],latent_image=["3",2],seed=2718,steps=32,cfg=3.,sampler_name="euler",scheduler="normal",denoise=1.)
    node(5,NODES[4],samples=["4",0],vae=["1",2])
    node(6,NODES[5],images=["5",0],filename_prefix="FORJA/"+boundary)
    q=request("/queue")
    if q.get("queue_running") or q.get("queue_pending"):raise ValueError("ComfyUI ocupado. Use uma instância dedicada.")
    ticket=request("/prompt",{"prompt":graph,"client_id":boundary})["prompt_id"]
    started=time.monotonic()
    try:
        while True:
            if stop.wait(1) or time.monotonic()-started>7200 or psutil.virtual_memory().available<4*1024**3:
                q=request("/queue")
                if any(len(row)>1 and row[1]==ticket for row in q.get("queue_running",[])): request("/interrupt",{})
                request("/queue",{"delete":[ticket]})
                raise InterruptedError("Geração interrompida; confira cancelamento, RAM e orçamento")
            record=request("/history/"+ticket).get(ticket)
            if not record: continue
            if record.get("status",{}).get("status_str")=="error": raise RuntimeError("Zero123 falhou. Confira o histórico ComfyUI.")
            artifact=record["outputs"]["6"]["images"][0]
            params=urllib.parse.urlencode({k:artifact[k] for k in ("filename","subfolder","type")})
            img=Image.open(io.BytesIO(request("/view?"+params,binary=True)))
            img.convert("RGBA").save(dest);notify("Vista inferida de "+str(angle)+"° disponível");return
    finally:
        with __import__("contextlib").suppress(Exception): request("/free",{"unload_models":True,"free_memory":True})
