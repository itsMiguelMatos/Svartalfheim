import json,struct
def embedded_glb(path):
    """Only single-file, self-contained glTF may enter an offline modeling project."""
    with path.open("rb") as f:
        header=f.read(20)
        if len(header)!=20: raise ValueError("Arquivo truncado")
        magic,version,total,length,tag=struct.unpack("<4sIII4s",header)
        if magic!=b"glTF" or version!=2 or total!=path.stat().st_size or tag!=b"JSON" or length>32*1024**2: raise ValueError("Cabeçalho GLB inválido")
        doc=json.loads(f.read(length))
    for entry in doc.get("buffers",[])+doc.get("images",[]):
        uri=entry.get("uri")
        if uri and not uri.startswith("data:"): raise ValueError("O GLB contém recursos externos. Incorpore texturas e buffers.")
