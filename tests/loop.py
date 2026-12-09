"""A deterministic critic ONLY in this test; the gRPC scheduler, metrics and Blender are real."""
import base64,json,shutil,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/"studio")]
from server import start
from desktop import Bridge
from service import uid
from modeling import score
def test():
    with tempfile.TemporaryDirectory() as name:
        root=Path(name);srv,store,port,token=start(root);bridge=Bridge(port,token,root)
        pid=bridge.call("CreateProject","",{"name":"Teste do critério de aceitação"})["id"]
        assets=root/pid/"assets"
        def state():return bridge.call("GetProject",pid)
        def run(rpc,b):
            j=bridge.call(rpc,pid,b,state()["head"]);end=time.monotonic()+120
            while time.monotonic()<end:
                q=bridge.call("GetJob",pid,{},"",j["id"])
                if q["status"]=="done":return
                if q["status"] in ("paused","failed","canceled"):raise AssertionError(q)
                time.sleep(.05)
            raise TimeoutError()
        k=uid();shutil.copyfile(ROOT/"assets"/"referencia-svartalfheim.webp",assets/(k+".input"))
        p=bridge.call("UpdateProject",pid,{"op":"sheet","asset":k})
        for a,r in p["refs"].items():
            bridge.call("UpdateProject",pid,{"op":"approve","angle":int(a),"mask":base64.b64encode((assets/r["mask"]).read_bytes()).decode(),"alignment":r["alignment"],"calibrated":True})
        run("StartJob",{"kind":"generate","provider":"hull","resolution":128})
        p=state();part=p["revisions"][p["head"]]["parts"][0]["id"]
        def action(n):return dict(op="scale_region",part_id=part,axis="z",factor=n,pivot="center")
        run("ApplyEdit",{"actions":[action(.8)]})
        vals=[]
        for factor in [1.25,1.4]:
            def critic(work,folder,state,msg,selected,model):
                return {"message":"Resposta controlada do teste de regressão","critical":[],"actions":[] if "Verifique" in msg else [action(factor)]}
            with patch.object(store,"consult",side_effect=critic):
                run("StartJob",{"kind":"iterate","cycles":1,"weights":[1,0,0,0]})
            vals.append(state()["attempts"][-1])
        assert vals[0]["accepted"] and not vals[1]["accepted"],vals
        assert state()["head"]==vals[0]["id"]
        (ROOT/"evidencias"/"loop-teste.json").write_text(json.dumps(dict(critic="CONTROLADO SOMENTE EM TESTE; Ollama não executado",attempts=vals),indent=2))
        store.close();store.thread.join(3);srv.stop(0).wait();bridge._channel.close();store.db.close()
if __name__=="__main__":test()
