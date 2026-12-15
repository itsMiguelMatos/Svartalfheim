import os, sys, json, secrets, threading, traceback
from pathlib import Path
import grpc
from google.protobuf.wrappers_pb2 import StringValue
from backend.service import Service
class Bridge:
    def __init__(self,port,token):
        self.channel=grpc.insecure_channel(f'127.0.0.1:{port}',options=[('grpc.max_receive_message_length',256*1024**2),('grpc.max_send_message_length',256*1024**2)]);self.meta=(('x-forja-token',token),);self.call=self.channel.unary_unary('/forja.Studio/Call',request_serializer=StringValue.SerializeToString,response_deserializer=StringValue.FromString);self.watch=self.channel.unary_stream('/forja.Studio/Watch',request_serializer=StringValue.SerializeToString,response_deserializer=StringValue.FromString);self.window=None
    def rpc(self,method,args=None):
        try:return json.loads(self.call(StringValue(value=json.dumps({'method':method,'args':args or {}})),metadata=self.meta,timeout=120).value)
        except Exception as e:return {'ok':False,'error':str(e)}
    def pick(self,kind):
        import webview
        types={'image':('Imagens (*.png;*.jpg;*.jpeg;*.webp)',),'glb':('GLB (*.glb)',),'exe':('ExecutÃ¡veis (*.exe)',)}
        res=self.window.create_file_dialog(webview.OPEN_DIALOG,allow_multiple=False,file_types=types[kind]);return res[0] if res else None
    def save(self,ext):
        import webview
        if ext not in ('glb','gltf','obj','stl','fbx'):return None
        res=self.window.create_file_dialog(webview.SAVE_DIALOG,save_filename='modelo.'+ext,file_types=(f'{ext.upper()} (*.{ext})',));return (res[0] if isinstance(res,(list,tuple)) else res) if res else None
    def drop(self,path):return path
    def stream(self):
        try:
            for e in self.watch(StringValue(value='0'),metadata=self.meta):
                self.window.evaluate_js('window.forjaEvent && window.forjaEvent('+e.value+')')
        except Exception:pass

def main():
    import webview
    assets=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent)); root=Path(os.environ.get('FORJA_HOME',r'D:\Forja' if os.name=='nt' else str(Path.home()/'Forja')));service=Service(root,assets);token=secrets.token_hex(32);server,port=service.serve(token);bridge=Bridge(port,token)
    w=webview.create_window('FORJA 3D Â· Svartalfheim',str(assets/'desktop'/'index.html'),width=1440,height=900,min_size=(1000,650));bridge.window=w;w.expose(bridge.rpc,bridge.pick,bridge.save)
    def start():threading.Thread(target=bridge.stream,daemon=True).start()
    try:webview.start(start,gui='edgechromium' if os.name=='nt' else None,http_server=True,debug=False)
    finally:service.cancel.set();server.stop(0);service.pool.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__':main()

