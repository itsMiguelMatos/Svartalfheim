"""Isolated, cancelable local vision request. Executed by the scheduler."""
import json,sys,traceback
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent)]
from modeling import director
if __name__=="__main__":
    request,response=map(Path,sys.argv[1:3])
    data=json.loads(request.read_text(encoding="utf8"));data["project"]=Path(data["project"])
    try: result={"answer":director(**data)}
    except Exception as exc: result={"error":str(exc)}
    response.write_text(json.dumps(result,ensure_ascii=False),encoding="utf8")
