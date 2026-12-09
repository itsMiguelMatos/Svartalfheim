"""Integration and fault-path tests. LOW_RAM uses injected telemetry, never exhausts RAM."""
import sys,json,shutil,threading,time,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/"studio")]
import grpc
from desktop import Bridge
from server import start
from service import pb,rpc,uid
class Runtime(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.server,self.store,self.port,self.token=start(self.root)
        self.bridge=Bridge(self.port,self.token,self.root)
        self.p=self.bridge.call("CreateProject","",{"name":"teste"})["id"]
    def tearDown(self):
        self.store.close();self.store.thread.join(3);self.server.stop(0).wait();self.bridge._channel.close();self.store.db.close();self.temp.cleanup()
    def q(self,b):return self.bridge.call("StartJob",self.p,b)
    def wait(self,j,status):
        for _ in range(300):
            val=self.bridge.call("GetJob",self.p,{},"",j["id"])
            if val["status"]==status:return val
            time.sleep(.03)
        raise AssertionError(val)
    def test_token(self):
        with self.assertRaises(grpc.RpcError) as err:rpc.ProjectStub(self.bridge._channel).GetProject(pb.Request(project_id=self.p))
        self.assertEqual(err.exception.code(),grpc.StatusCode.UNAUTHENTICATED)
    def test_pause_resume_cancel_replay(self):
        with self.store.cv:
            j=self.store.enqueue(self.store.get("projects",self.p),"analyze",{},"")
            self.store.action(j,"pause")
        self.wait(j,"paused")
        seq=self.bridge.watch(self.p,0)
        seq2=self.bridge.watch(self.p,int(seq["seq"]))
        self.assertGreater(int(seq2["seq"]),int(seq["seq"]))
        with self.store.cv:
            self.store.action(j,"resume");self.store.action(j,"cancel")
        self.wait(j,"canceled")
    def test_low_ram(self):
        with patch("service.psutil.virtual_memory",return_value=SimpleNamespace(available=128)):
            j=self.q({"kind":"analyze"});r=self.wait(j,"paused")
        self.assertIn("RAM",r["detail"])
    def test_ollama_offline(self):
        with patch("quality.BASE","http://127.0.0.1:1"):
            r=self.bridge.call("GetCapabilities")
            self.assertEqual(r["ollama"],"offline")
            self.wait(self.q({"kind":"analyze"}),"failed")
            self.assertEqual(self.bridge.call("GetProject",self.p)["chat"],[])
    def test_blender_missing_and_rollback(self):
        k=uid();shutil.copyfile(ROOT/"evidencias"/"01-base.glb",self.root/self.p/"assets"/(k+".input"))
        with patch("service.blender_path",return_value=None):
            self.wait(self.q({"kind":"import","asset":k}),"failed")
        self.assertEqual(self.bridge.call("GetProject",self.p)["head"],"")
    def test_recover_interrupted(self):
        from service import Studio
        with tempfile.TemporaryDirectory() as temp:
            s=Studio(temp);s.close();s.thread.join(2)
            with s.cv:
                p=s.create("r");j=s.enqueue(p,"analyze",{},"");s.event(j,"running","before crash")
            s.db.close();second=Studio(temp)
            with second.cv:self.assertEqual(second.get("jobs",j["id"])["status"],"paused")
            second.close();second.thread.join(2);second.db.close()
    def test_unsupported_action(self):
        from modeling import command
        with self.assertRaises(ValueError):command({"part_id":"part","op":"unknown"},[{"id":"part"}],[])
if __name__=="__main__":unittest.main(verbosity=2)
