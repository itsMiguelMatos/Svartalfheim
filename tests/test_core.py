import os, json, struct, tempfile, unittest, threading, time, sys
from pathlib import Path
import grpc
from google.protobuf.wrappers_pb2 import StringValue
from PIL import Image
from backend.service import Service
from backend.engines import glb_info, command, PROFILES
from backend.agent import operation, region
from desktop import Bridge

def fixture(path):
    # Test transport/parser only. This is a triangle fixture, never returned by reconstruction.
    coords=struct.pack('<9f',0,0,0,1,0,0,0,1,0)
    doc={'asset':{'version':'2.0'},'buffers':[{'byteLength':len(coords)}],'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':len(coords)}],'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]}],'meshes':[{'primitives':[{'attributes':{'POSITION':0}}]}],'nodes':[{'mesh':0}],'scenes':[{'nodes':[0]}],'scene':0}
    b=json.dumps(doc).encode();b+=b' '*((-len(b))%4);total=12+8+len(b)+8+len(coords)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,total)+struct.pack('<I4s',len(b),b'JSON')+b+struct.pack('<I4s',len(coords),b'BIN\0')+coords)
    return path
class Core(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.service=Service(self.root,Path.cwd());self.server,self.port=self.service.serve('test-token');self.bridge=Bridge(self.port,'test-token')
    def tearDown(self):
        self.service.cancel.set();self.service.pool.shutdown(wait=True);self.bridge.channel.close();self.server.stop(0).wait();self.tmp.cleanup()
    def rpc(self,method,**args):
        r=self.bridge.rpc(method,args);self.assertTrue(r['ok'],r);return r['result']
    def test_real_rpc_persistence_and_history(self):
        p=self.rpc('new',name='Teste')['id'];self.assertEqual(self.rpc('list')[0]['id'],p)
        f=fixture(self.root/'test.glb');self.assertEqual(self.rpc('import',project=p,path=str(f))['triangles'],1)
        self.rpc('import',project=p,path=str(f));self.assertEqual(self.rpc('state',project=p)['current'],2);self.rpc('select_revision',project=p,n=1);self.assertEqual(self.rpc('state',project=p)['current'],1)
        self.assertEqual(self.rpc('info',project=p)['vertices'],3);self.assertTrue(self.rpc('mesh',project=p));self.rpc('lock',project=p,selection={'center':[0,0,0],'radius':.1});self.assertEqual(len(self.rpc('state',project=p)['locks']),1)
        s2=Service(self.root,Path.cwd());self.assertEqual(s2.project(p)['current'],1);s2.pool.shutdown()
    def test_auth_and_events(self):
        unauth=Bridge(self.port,'wrong');self.assertFalse(unauth.rpc('list')['ok']);unauth.channel.close()
        self.service.emit('log','actual message');watch=self.bridge.watch(StringValue(value='0'),metadata=self.bridge.meta,timeout=3);self.assertEqual(json.loads(next(watch).value)['message'],'actual message');watch.cancel()
    def test_reference_and_invalid_image(self):
        import base64
        p=self.rpc('new',name='Refs')['id'];f=self.root/'photo.png';Image.new('RGB',(32,32),(20,30,40)).save(f);self.rpc('reference',project=p,angle='frente',path=str(f));self.rpc('reference',project=p,angle='costas',data=base64.b64encode(f.read_bytes()).decode());self.assertTrue(self.rpc('image',project=p,angle='costas'));self.assertFalse(self.bridge.rpc('reference',{'project':p,'angle':'../bad','path':str(f)})['ok']);self.assertFalse(self.bridge.rpc('generate',{'project':p,'engine':'sf3d','profile':'maximo'})['ok'])
    def test_validation(self):
        with self.assertRaises(ValueError):operation({'operation':'execute','axis':'all'})
        with self.assertRaises(ValueError):operation({'operation':'scale','factor':float('nan')})
        with self.assertRaises(ValueError):region({'center':[0,0,0],'radius':-1})
        f=self.root/'bad.glb';f.write_bytes(b'not a glb');self.assertRaises(ValueError,glb_info,f)
        self.assertEqual(len(set(PROFILES.values())),3)
    def test_engine_argv_real_cli_contract(self):
        b=self.root/'engines'/'sf3d';repo=b/'stable-fast-3d';repo.mkdir(parents=True);(repo/'run.py').touch();(b/'venv'/'Scripts').mkdir(parents=True);(b/'venv'/'Scripts'/'python.exe').touch();(b/'weights').mkdir();(b/'weights'/'config.yaml').touch()
        args,cwd,out,env=command(self.root,{},'sf3d','maximo',self.root/'photo.png',self.root/'out');self.assertEqual(args[args.index('--device')+1],'cpu');self.assertEqual(args[args.index('--texture-resolution')+1],'2048');self.assertEqual(out,self.root/'out'/'0'/'mesh.glb');self.assertEqual(env['CUDA_VISIBLE_DEVICES'],'')
    def test_multiview_manifest_and_triposr_profile(self):
        b=self.root/'engines'/'hunyuan-mv'; (b/'Hunyuan3D-2'/'hy3dgen'/'shapegen').mkdir(parents=True);(b/'venv'/'Scripts').mkdir(parents=True);(b/'venv'/'Scripts'/'python.exe').touch();(b/'weights').mkdir();out=self.root/'out';out.mkdir()
        with self.assertRaises(ValueError): command(self.root,{},'hunyuan-mv','maximo',self.root/'front.png',out)
        refs={'frente':str(self.root/'front.png'),'costas':str(self.root/'back.png'),'esquerda':str(self.root/'left.png'),'direita':str(self.root/'right.png')}
        args,_,expected,_=command(self.root,{},'hunyuan-mv','maximo',self.root/'front.png',out,refs)
        self.assertEqual(set(json.loads((out/'references.json').read_text())),{'front','back','left','right'});self.assertEqual(args[args.index('--model')+1],'mv');self.assertEqual(expected,out/'mesh.glb')
        b=self.root/'engines'/'triposr';(b/'TripoSR').mkdir(parents=True);(b/'TripoSR'/'run.py').touch();(b/'venv'/'Scripts').mkdir(parents=True);(b/'venv'/'Scripts'/'python.exe').touch();(b/'weights').mkdir();(b/'weights'/'model.ckpt').touch()
        args,_,_,_=command(self.root,{},'triposr','maximo',self.root/'front.png',out);self.assertEqual(args[args.index('--mc-resolution')+1],'384');self.assertEqual(args[args.index('--model-save-format')+1],'glb')
    def test_real_child_process_and_cancel(self):
        # Real child, not a mocked engine; verifies process runner only.
        self.service.run_process([sys.executable,'-c','print("worker output")'],self.root,os.environ.copy(),self.root/'worker.log');self.assertIn('worker output',(self.root/'worker.log').read_text())
        self.service.cancel.set()
        with self.assertRaisesRegex(RuntimeError,'Cancelado'):
            self.service.run_process([sys.executable,'-c','import time;time.sleep(20)'],self.root,os.environ.copy(),self.root/'cancel.log')
if __name__=='__main__':unittest.main()
