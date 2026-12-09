"""Verificações locais sem baixar modelos nem usar a GPU: python verificar.py."""
import os, sys, tempfile, threading, unittest
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import engine, mesh, prep, quality
from unittest.mock import patch

class ForjaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.m = mesh.Mesh([[0,0,0],[1,0,0],[0,1,0],[0,0,1]], [[0,2,1],[0,1,3],[0,3,2],[1,2,3]], np.ones((4,3),np.float32)*.5)
    def tearDown(self): self.tmp.cleanup()
    def test_glb(self):
        p=self.root/'a.glb'; mesh.save_glb(p,self.m); self.assertEqual(engine.glb_stats(p),(4,4))
        m=mesh.load_glb(p); np.testing.assert_allclose(m.v,self.m.v); np.testing.assert_array_equal(m.f,self.m.f)
        for name,saver in mesh.SAVERS.items():
            path=self.root/('out.'+name.lower()); saver(path,m); self.assertGreater(path.stat().st_size,0)
    def test_cloud(self):
        c=mesh.build_cloud(self.m,5000); self.assertEqual(len(c.P),5000)
        for shade in ('Cor','Argila','Normais'):
            im=mesh.render(c,.8,.2,1.2,240,180,shade); self.assertEqual(im.shape,(180,240,3)); self.assertTrue(np.isfinite(im).all())
    def test_preparation(self):
        p=self.root/'in.png'; q=self.root/'out.png'; im=Image.new('RGBA',(2400,1800)); ImageDraw.Draw(im).rectangle((700,100,1500,1700),fill=(255,0,0,255)); im.save(p)
        info=prep.prepare(p,q); self.assertTrue(info['cropped'])
        with Image.open(q) as im: self.assertEqual(im.size,(768,768))
    def test_cmd_cache(self):
        args=engine.command('test','a.png','b.glb',None,128,'cpu-light'); self.assertIn('--light',args); self.assertNotIn('--models',args); self.assertEqual(args[args.index('--provider')+1],'cpu')
        p=self.root/'file'; p.write_bytes(b'x'); self.assertNotEqual(engine.file_key(p,128,False,provider='cpu'),engine.file_key(p,128,False,provider='cpu-light'))
    @unittest.skipIf(os.name=='nt','Simulação usa shebang POSIX; CLI real não é testada aqui')
    def test_fallback(self):
        p=self.root/'model.glb'; mesh.save_glb(p,self.m)
        exe=self.root/'fake-cli'; exe.write_text('#!'+sys.executable+'\nimport sys,shutil\na=sys.argv\nif a[a.index("--provider")+1]=="dml": sys.exit(2)\nshutil.copyfile('+repr(str(p))+', a[a.index("-o")+1])\nprint("100%")\n'); exe.chmod(0o755)
        ref=[]; result=engine.run_job(exe,p,self.root/'job',None,128,'dml',False,lambda *a:None,threading.Event(),ref.append,timeout=10)
        self.assertEqual(result['provider'],'cpu'); self.assertEqual(result['faces'],4); self.assertIsNone(ref[-1])
    def test_cleanup(self):
        m=mesh.place_on_ground(self.m); self.assertEqual(m.v[:,1].min(),0); self.assertEqual(mesh.remove_floaters(m).nf,4)
    def test_quality_variants(self):
        self.assertEqual(quality.variants(16,320),[(25,256),(16,320),(30,320)])
        self.assertEqual(quality.variants(34,384),[(25,256),(19,384),(34,384)])
        cmd=engine.command('x','a','b',None,320,'cpu',threshold=19,high=True)
        self.assertEqual(cmd[cmd.index('--threshold')+1],'19'); self.assertIn('--high',cmd)
    def test_crop(self):
        p=self.root/'in.png'; q=self.root/'out.png'; Image.new('RGB',(1000,500)).save(p)
        quality.prepare_reference(p,q,(.1,.1,.9,.9))
        with Image.open(q) as im: self.assertEqual(im.size,(800,400))
    def test_local_review_payload(self):
        p=self.root/'in.png'; Image.new('RGB',(32,32)).save(p)
        with patch('quality.request',return_value={'message':{'content':'{"threshold": 999}'}}) as r:
            t,_=quality.plan('vision:3b',p,'Preservar a lança'); self.assertEqual(t,25)
            endpoint,body=r.call_args.args; self.assertEqual(endpoint,'/api/chat'); self.assertEqual(body['keep_alive'],0); self.assertEqual(body['options']['num_gpu'],0); self.assertTrue(body['messages'][1]['images'])
    def test_review_pipeline(self):
        src=self.root/'in.png'; Image.new('RGB',(100,100)).save(src)
        def fake(exe,source,folder,models,res,provider,keep,emit,stop,ref,**kw):
            folder.mkdir(parents=True); mesh.save_glb(folder/'mesh.glb',self.m)
            return {'vertices':4,'faces':4,'resolution':res,'provider':provider,'seconds':1,'file':str(folder/'mesh.glb')}
        o={'ollama':True,'model':'vision:3b','notes':'Preservar lança','res':320,'provider':'auto','keep':False,'name':'Svartalfheim'}
        root=self.root/'project'; root.mkdir()
        with patch('quality.choose_model',return_value='vision:3b'),patch('quality.plan',return_value=(18,{})),patch('quality.ask',return_value={'best':2,'reason':'Teste'}),patch('engine.run_job',side_effect=fake) as run:
            meta=quality.run('fake',src,root,None,o,lambda *a:None,threading.Event(),lambda p:None)
            self.assertEqual(meta['selected'],2); self.assertEqual(run.call_count,3); self.assertEqual(run.call_args_list[1].args[5],'cpu')
        self.assertEqual(engine.glb_stats(root/'mesh.glb'),(4,4)); self.assertTrue((root/'alternativas/3/vistas.jpg').exists())
        root2=self.root/'fallback'; root2.mkdir()
        with patch('quality.choose_model',side_effect=ConnectionError('offline')),patch('engine.run_job',side_effect=fake):
            meta=quality.run('fake',src,root2,None,o,lambda *a:None,threading.Event(),lambda p:None)
            self.assertEqual(meta['selected'],1)
if __name__=='__main__': unittest.main(verbosity=2)
