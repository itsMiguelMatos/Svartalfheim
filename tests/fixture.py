"""Reproducible two-box GLB fixture for regional editing in the desktop."""
import sys,json,struct,hashlib,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import mesh
def main():
    vertices=[[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]]
    faces=[[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)/"box.glb";mesh.save_glb(tmp,mesh.Mesh(vertices,faces));raw=tmp.read_bytes()
    ln=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+ln]);binary=raw[20+ln:]
    doc["nodes"]=[{"mesh":0,"name":"Base","scale":[1,.25,.5]}, {"mesh":0,"name":"Placa","translation":[.375,.25,.125],"scale":[.25,.75,.25]}]
    doc["scenes"][0]["nodes"]=[0,1]
    meta=json.dumps(doc,separators=(',',':')).encode();meta+=b' '*(-len(meta)%4)
    glb=struct.pack('<4sIII4s',b'glTF',2,20+len(meta)+len(binary),len(meta),b'JSON')+meta+binary
    (ROOT/"evidencias"/"fixture-duas-pecas.glb").write_bytes(glb)
if __name__=="__main__":main()
