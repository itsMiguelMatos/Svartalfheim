"""Run with existing FORJA Python after installing: python <this file> --root D:\\Forja"""
import unittest,tempfile,sys,base64,json,struct,hashlib,argparse
from pathlib import Path
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('--root',default=str(Path(__file__).resolve().parents[2]));args,rest=p.parse_known_args();sys.path.insert(0,str(Path(args.root).resolve()));sys.argv=[sys.argv[0],*rest]
from backend.service import Service
from backend import production
from desktop import Bridge

def fixture(path):
    # Triangle fixture for RPC test only, not AI output.
    coords=struct.pack('<9f',0,0,0,1,0,0,0,1,0);doc={'asset':{'version':'2.0'},'buffers':[{'byteLength':len(coords)}],'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':len(coords)}],'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]}],'meshes':[{'primitives':[{'attributes':{'POSITION':0}}]}],'nodes':[{'mesh':0}],'scenes':[{'nodes':[0]}],'scene':0};b=json.dumps(doc).encode();b+=b' '*((-len(b))%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(b)+8+len(coords))+struct.pack('<I4s',len(b),b'JSON')+b+struct.pack('<I4s',len(coords),b'BIN\0')+coords);return path
class Production(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.s=Service(self.root,Path(args.root));self.server,port=self.s.serve('test');self.b=Bridge(port,'test');self.p=self.rpc('new',name='Test')['id'];self.rpc('import',project=self.p,path=str(fixture(self.root/'fixture.glb')));self.src=self.s.current(self.p);self.h=hashlib.sha256(self.src.read_bytes()).hexdigest()
    def tearDown(self):
        self.s.cancel.set();self.s.pool.shutdown(wait=True);self.b.channel.close();self.server.stop(0).wait();self.tmp.cleanup()
    def rpc(self,method,**kw):
        r=self.b.rpc(method,kw);self.assertTrue(r['ok'],r);return r['result']
    def bad(self,method,**kw):self.assertFalse(self.b.rpc(method,kw)['ok'])
    def test_candidate_persistent_and_scoped(self):
        d=self.s.folder(self.p)/'jobs'/('a'*32);d.mkdir(parents=True);f=fixture(d/'mesh.glb');Image.new('RGB',(20,20)).save(d/'base.png');(d/'candidate.json').write_text(json.dumps({'revision':1,'mesh':'mesh.glb','selection':{'center':[0,0,0],'radius':.1}}));rows=self.rpc('candidate_list08',project=self.p,revision=1);self.assertEqual(rows,[{'id':'a'*32,'triangles':1}]);self.assertEqual(base64.b64decode(self.rpc('candidate_mesh08',project=self.p,candidate='a'*32)),f.read_bytes());self.assertTrue(self.rpc('candidate_reference08',project=self.p,candidate='a'*32));self.assertEqual(self.rpc('candidate_list08',project=self.p,revision=2),[]);self.bad('candidate_mesh08',project=self.p,candidate='../');self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(),self.h)
    def test_protect_and_stale(self):
        self.bad('polish_region',project=self.p,revision=2,selection={'center':[0,0,0],'radius':.1});self.rpc('lock',project=self.p,selection={'center':[0,0,0],'radius':.1});self.bad('project_color',project=self.p,revision=1);self.bad('regional_apply',project=self.p,revision=1,candidate='a'*32);self.assertEqual(self.s.project(self.p)['current'],1)
    def test_invalid_input(self):
        self.bad('regional',project=self.p,revision=1,selection={'center':[0,0,0],'radius':.1},base='not image');self.bad('regional',project=self.p,revision=1,selection={'center':[0,0,0],'radius':-1},base='not image');self.assertEqual(self.s.project(self.p)['current'],1)
    def test_image_conversion(self):
        f=self.root/'im.png';Image.new('RGB',(23,15),(5,6,7)).save(f);production.image_file(base64.b64encode(f.read_bytes()).decode(),self.root/'out.png')
        with Image.open(self.root/'out.png') as im:self.assertEqual(im.mode,'RGBA')
if __name__=='__main__':unittest.main()
