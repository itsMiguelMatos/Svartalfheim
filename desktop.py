"""Native window + restricted RPC client. HTTP serves read-only application assets."""
import contextlib
import json
import logging
import mimetypes
import os
import re
import shutil
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/"studio")]
import grpc
from google.protobuf.json_format import MessageToDict
import server
from service import pb,rpc,valid,uid

class Files(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        try:
            if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}": raise ValueError()
            prefix,key,*route=urlsplit(self.path).path.split("/")[1:]
            if prefix!="app" or key!=self.server.key: raise ValueError()
            if route[0]=="file":
                _,proj,area,*names=route
                valid(proj)
                if area=="revs":
                    rev,name=names
                    valid(rev)
                    if name not in ("mesh.glb","lod.glb","0.png","45.png","90.png","180.png"): raise ValueError()
                elif area!="assets" or len(names)!=1 or not re.fullmatch("[0-9a-f]{32}\\.png",names[0]): raise ValueError()
                path=self.server.root.joinpath(proj,area,*names)
            else:
                path=(ROOT/"ui").joinpath(*route).resolve()
                if not path.is_relative_to(ROOT/"ui"): raise ValueError()
            if not path.is_file(): raise ValueError()
            self.send_response(200)
            self.send_header("Content-Type",mimetypes.guess_type(path)[0] or "application/octet-stream")
            self.send_header("Content-Length",str(path.stat().st_size))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob: data:; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            with path.open("rb") as f: shutil.copyfileobj(f,self.wfile)
        except (ValueError,FileNotFoundError): self.send_error(404)
        except (BrokenPipeError,ConnectionResetError): pass

class Bridge:
    def __init__(self,port,token,root):
        self._root=root
        self._channel=grpc.insecure_channel("127.0.0.1:"+str(port))
        self._meta=(("authorization",token),)
        self._methods={}
        for name,desc in pb.DESCRIPTOR.services_by_name.items():
            stub=getattr(rpc,name+"Stub")(self._channel)
            for method in desc.methods: self._methods[method.name]=getattr(stub,method.name)
    def call(self,name,project="",body=None,base="",job=""):
        if name not in self._methods or name in ("WatchJob","ExportAsset"): raise ValueError("RPC não permitido")
        return self._rpc(name,project,body,base,job)
    def _rpc(self,name,project="",body=None,base="",job=""):
        req=pb.Request(project_id=project,json=json.dumps(body or {}),base_revision_id=base,job_id=job)
        try: return json.loads(self._methods[name](req,metadata=self._meta,timeout=90).json)
        except grpc.RpcError as e: raise ValueError(e.details()) from None
    def watch(self,project,seq):
        req=pb.Request(project_id=project,after_seq=int(seq))
        stream=self._methods["WatchJob"](req,metadata=self._meta,timeout=16)
        try:
            event=next(stream)
            return MessageToDict(event,preserving_proto_field_name=True)
        except grpc.RpcError as e:
            if e.code()!=grpc.StatusCode.DEADLINE_EXCEEDED: raise ValueError(e.details())
            return None
        finally: stream.cancel()
    def choose(self,project,kind):
        import webview
        self._rpc("GetProject",project)
        if kind=="sample": path=ROOT/"assets"/"referencia-svartalfheim.webp"
        else:
            types={"sheet":"Imagem (*.png;*.webp;*.jpg;*.jpeg)","view":"Imagem (*.png;*.webp;*.jpg;*.jpeg)","import":"Malha GLB (*.glb)"}
            if kind not in types: raise ValueError("Entrada inválida")
            paths=self._window.create_file_dialog(webview.OPEN_DIALOG,file_types=(types[kind],))
            if not paths: return None
            path=Path(paths[0])
        key=uid()
        if path.stat().st_size>512*1024**2: raise ValueError("Arquivo excede 512 MiB")
        shutil.copyfile(path,self._root/valid(project)/"assets"/(key+".input"))
        return key
    def locate(self,kind):
        import webview
        names={"modelado":("modelado-cli.exe","FORJA_MODELADO"),"blender":("blender.exe","FORJA_BLENDER")}
        name,var=names[kind]
        paths=self._window.create_file_dialog(webview.OPEN_DIALOG,file_types=("Executável (*.exe)",))
        if not paths: return None
        path=Path(paths[0]).resolve()
        if path.name.lower()!=name: raise ValueError("Escolha "+name)
        cfg=self._root/"tools.json"
        values=json.loads(cfg.read_text(encoding="utf8")) if cfg.exists() else {}
        values[var]=str(path)
        temp=cfg.with_suffix(".tmp");temp.write_text(json.dumps(values),encoding="utf8");temp.replace(cfg)
        os.environ[var]=str(path)
        self._rpc("GetCapabilities",body={"reload":True})
        return str(path)
    def export(self,project,base,fmt,target,clean=False,ground=False):
        import webview
        if fmt not in ("glb","obj","ply","stl"): raise ValueError("Formato inválido")
        chosen=self._window.create_file_dialog(webview.SAVE_DIALOG,save_filename="FORJA-"+base[:8]+"."+fmt,file_types=(fmt.upper()+" (*."+fmt+")",))
        if not chosen: return None
        dest=Path(chosen if isinstance(chosen,str) else chosen[0]).resolve()
        if dest.is_relative_to(self._root) or dest.is_relative_to(ROOT): raise ValueError("Escolha um destino fora das pastas internas")
        dest=dest.with_suffix("."+fmt)
        out=self._rpc("ExportAsset",project,{"format":fmt,"target":target,"clean":clean,"ground":ground},base)
        src=self._root/valid(project)/"assets"/out["asset"]
        tmp=dest.parent/("."+uid()+".tmp")
        try: shutil.copyfile(src,tmp); os.replace(tmp,dest)
        finally: tmp.unlink(missing_ok=True); src.unlink(missing_ok=True)
        return str(dest)
    def legacy(self):
        import webview
        picks=self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if not picks: return None
        folder=Path(picks[0])
        if not (folder/"config.json").is_file() and not (folder/"projetos").is_dir(): raise ValueError("Escolha a pasta raiz da v0.4")
        paths=list((folder/"projetos").rglob("mesh.glb"))
        loaded=[]
        for src in paths:
            p=self._rpc("CreateProject",body={"name":"v0.4 · "+src.parent.name})
            key=uid(); shutil.copyfile(src,self._root/p["id"]/"assets"/(key+".input"))
            loaded.append(self._rpc("StartJob",p["id"],{"kind":"import","asset":key}))
        (self._root/"legacy-path.txt").write_text(str(folder),encoding="utf8")
        return len(loaded)

def main():
    import webview
    root=Path(os.getenv("FORJA_WORKSPACE",str(Path(os.getenv("LOCALAPPDATA",str(Path.home())))/"Forja3D"/"workspace"))).resolve()
    root.mkdir(parents=True,exist_ok=True)
    cfg=root/"tools.json"
    if cfg.exists():
        for key,path in json.loads(cfg.read_text(encoding="utf8")).items():
            if key in ("FORJA_MODELADO","FORJA_BLENDER") and Path(path).is_file(): os.environ[key]=path
    legacy=root/"legacy-path.txt"
    srv,store,port,token=server.start(root,Path(legacy.read_text(encoding="utf8")) if legacy.exists() else None)
    http=ThreadingHTTPServer(("127.0.0.1",0),Files)
    http.root=root; http.key=uuid.uuid4().hex
    threading.Thread(target=http.serve_forever,daemon=True).start()
    bridge=Bridge(port,token,root)
    win=webview.create_window("FORJA 3D",f"http://127.0.0.1:{http.server_port}/app/{http.key}/index.html",js_api=bridge,width=1440,height=900,min_size=(1060,700),background_color="#0c0f14")
    bridge._window=win
    if os.name=="nt":
        def icon_and_origin():
            from System.Drawing import Icon
            from System import Action
            form=win.native
            def apply():
                form.Icon=Icon(str(ROOT/"assets"/"forja.ico"))
                edge=form.browser.webview.CoreWebView2
                allowed=win.original_url
                def guard(sender,args):
                    if str(args.Uri)!=allowed: args.Cancel=True
                edge.NavigationStarting+=guard
            form.Invoke(Action(apply))
        win.events.loaded+=icon_and_origin
    try: webview.start(gui="edgechromium" if os.name=="nt" else None,private_mode=True)
    finally: store.close(); srv.stop(0); http.shutdown(); bridge._channel.close()

if __name__=="__main__":
    try: main()
    except Exception:
        import traceback
        path=Path(os.getenv("LOCALAPPDATA",str(Path.home())))/"Forja3D"/"startup.log"
        path.parent.mkdir(parents=True,exist_ok=True); path.write_text(traceback.format_exc(),encoding="utf8")
        if os.name=="nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0,"Falha ao iniciar. Confira o WebView2 Runtime e o log:\n"+str(path),"FORJA 3D",16)
        else: raise
