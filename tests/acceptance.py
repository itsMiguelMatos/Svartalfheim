"""Real loopback RPC + Blender + original reference sheet; no engine impersonation."""
import base64,hashlib,json,shutil,struct,sys,tempfile,time,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"studio")]
from desktop import Bridge
from server import start
import engine,mesh
from service import uid
from PIL import Image,ImageDraw
import numpy as np

def run():
    folder=Path(tempfile.mkdtemp())
    srv,store,port,token=start(folder)
    bridge=Bridge(port,token,folder)
    ev=ROOT/"evidencias";ev.mkdir(exist_ok=True)
    p=bridge.call("CreateProject","",{"name":"Svartalfheim · ensaio"})
    pid=p["id"]
    def get():return bridge.call("GetProject",pid)
    def update(**b):return bridge.call("UpdateProject",pid,b)
    def job(name,b):
        j=bridge.call(name,pid,b,get()["head"])
        t=time.monotonic()
        while time.monotonic()-t<240:
            r=bridge.call("GetJob",pid,{},"",j["id"])
            if r["status"]=="done": return round(time.monotonic()-t,2)
            if r["status"] in ("failed","paused","canceled"):raise RuntimeError(r)
            time.sleep(.1)
        raise TimeoutError(j)
    key=uid();assets=folder/pid/"assets";shutil.copyfile(ROOT/"assets"/"referencia-svartalfheim.webp",assets/(key+".input"))
    p=update(op="sheet",asset=key)
    for a,r in p["refs"].items():
        update(op="approve",angle=int(a),mask=base64.b64encode((assets/r["mask"]).read_bytes()).decode(),calibrated=True,alignment=r["alignment"])
    timings={}
    timings["visual_hull_and_renders"]=job("StartJob",{"kind":"generate","provider":"hull","resolution":256})
    p=get();original=p["head"];parts=p["revisions"][original]["parts"];body=parts[0]["id"]
    # Separate a lower leg using normalized bounds, then lock the rest.
    timings["separate"]=job("ApplyEdit",{"actions":[dict(op="split_region",part_id=body,name="Canela · recorte de ensaio",rect=[0,.04,.50,.31])]})
    p=get();before=p["head"];part=next(t for t in p["revisions"][before]["parts"] if t["id"]!=body)
    world=mesh.load_glb(folder/pid/"revs"/before/"mesh.glb").v
    grip=world[np.argmin((world[:,0]+.153)**2+(world[:,1]+.017)**2)]
    timings["add_prop"]=job("ApplyEdit",{"actions":[dict(op="add_prop",part_id=body,anchor=[float(grip[0]),float(-grip[2]),float(grip[1])],direction=[-.25,-.12,-1],length=.85)]})
    p=get();before=p["head"]
    assert any("adereço" in v["name"] for v in p["revisions"][before]["parts"])
    update(op="lock",part=body,value=True,base=before)
    actions=[dict(op="scale_region",part_id=part["id"],axis="z",pivot="min",factor=1.10),
             dict(op="set_material",part_id=part["id"],color="#dbc9b0",metallic=.65,roughness=.32)]
    timings["local_scale_material"]=job("ApplyEdit",{"actions":actions})
    p=get();after=p["head"];rv=p["revisions"][after];changed=next(t for t in rv["parts"] if t["id"]==part["id"])
    height=lambda o:o["bounds"][1][2]-o["bounds"][0][2]
    ratio=height(changed)/height(part)
    assert abs(ratio-1.10)<.001,(ratio,changed)
    oldbody=next(t for t in p["revisions"][before]["parts"] if t["id"]==body)
    assert oldbody==next(t for t in rv["parts"] if t["id"]==body)
    def glbdoc(path):
        raw=path.read_bytes();length=struct.unpack_from("<I",raw,12)[0];return json.loads(raw[20:20+length])
    revdir=folder/pid/"revs"
    mats=glbdoc(revdir/after/"mesh.glb")["materials"]
    assert any(abs(m.get("pbrMetallicRoughness",{}).get("metallicFactor",1)-.65)<.001 for m in mats)
    try: bridge.call("ApplyEdit",pid,{"actions":[dict(actions[0],part_id=body)]},after)
    except ValueError as e: assert "bloqueada" in str(e)
    else: raise AssertionError("Lock ignorado")
    assert update(op="undo",base=after)["head"]==before
    assert update(op="redo",base=before)["head"]==after
    saved=bridge._rpc("ExportAsset",pid,{"format":"glb"},after)
    assert (assets/saved["asset"]).read_bytes()==(revdir/after/"mesh.glb").read_bytes()
    for label,id in [("01-base",original),("02-separada",before),("03-editada",after)]:
        shutil.copyfile(revdir/id/"mesh.glb",ev/(label+".glb"))
    report=dict(engine="Interseção volumétrica CPU de quatro máscaras manuais; não executou Modelado",seconds=timings,
                height_before=height(part),height_after=height(changed),ratio=ratio,locked_body=body,locked_geometry_sha256=oldbody["geometry_sha256"],locked_metadata_equal=True,prop="Adereço paramétrico colocado sobre ponto da superfície; encaixe artístico requer revisão",
                materials=mats,parts_after=rv["parts"],metrics_before=p["revisions"][before]["metrics"],metrics_after=rv["metrics"],
                sha256_export=hashlib.sha256((assets/saved["asset"]).read_bytes()).hexdigest(),undo_redo=True)
    (ev/"svartalfheim.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    sheet=Image.new("RGB",(880,710),(27,32,39));pen=ImageDraw.Draw(sheet)
    for i,(label,paths) in enumerate([("Máscaras de referência",[assets/p["refs"][str(a)]["aligned"] for a in (0,45,90,180)]),
              ("Base CPU",[revdir/original/(str(a)+".png") for a in (0,45,90,180)]),("Edição regional",[revdir/after/(str(a)+".png") for a in (0,45,90,180)])]):
        pen.text((6,i*236+4),label,fill="white")
        for k,path in enumerate(paths):
            im=Image.open(path).convert("RGBA").resize((211,211));sheet.paste(im,(k*220,i*236+22),im)
    sheet.save(ev/"comparacao.png")
    store.close();srv.stop(0);bridge._channel.close();shutil.rmtree(folder)
    print(json.dumps(timings),flush=True)
if __name__=="__main__":run()
