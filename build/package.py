"""python build/package.py [--cache ...] [--out ...]. Requires Python 3.12 and NSIS 3."""
import argparse,hashlib,json,os,shutil,subprocess,sys,urllib.request,zipfile
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument("--cache",type=Path,default=Path("build-cache"))
ap.add_argument("--out",type=Path,default=Path("dist"))
args=ap.parse_args()
here=Path(__file__).resolve().parent; src=here.parent
cache=args.cache.resolve(); out=args.out.resolve(); cache.mkdir(parents=True,exist_ok=True); out.mkdir(parents=True,exist_ok=True)
packages=cache/"wheels"; packages.mkdir(exist_ok=True)
requirements=(here/"requirements-win.txt").read_text().splitlines()
if not (cache/"python.zip").exists():
    urllib.request.urlretrieve("https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",cache/"python.zip")
if not list(packages.glob("grpcio-*.whl")):
    subprocess.run([sys.executable,"-m","pip","download","--dest",str(packages),"--only-binary=:all:","--no-deps","--platform","win_amd64","--python-version","312","--implementation","cp","--abi","cp312",*[r for r in requirements if not r.startswith("proxy_tools")]],check=True)
if not list(packages.glob("proxy_tools-*.whl")):
    subprocess.run([sys.executable,"-m","pip","wheel","--no-deps","-w",str(packages),"proxy_tools==0.1.0"],check=True)
for name,digest in json.loads((here/"runtime-sha256.json").read_text()).items():
    path=cache/name if name=="python.zip" else packages/name
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest: raise ValueError("Hash inesperado: "+name)
payload=out/"portable"
if payload.exists(): shutil.rmtree(payload)
runtime=payload/"runtime"; runtime.mkdir(parents=True)
with zipfile.ZipFile(cache/"python.zip") as z: z.extractall(runtime)
site=runtime/"Lib"/"site-packages";site.mkdir(parents=True)
for name in requirements:
    pkg,version=name.split("==")
    wheel,=packages.glob(pkg+"-"+version+"-*.whl")
    with zipfile.ZipFile(wheel) as z: z.extractall(site)
(runtime/"python312._pth").write_text("python312.zip\n.\nLib/site-packages\n../app\n../app/studio\nimport site\n")
app=payload/"app"; app.mkdir()
for f in ["engine.py","mesh.py","prep.py","quality.py","desktop.py","bootstrap.py"]: shutil.copyfile(src/f,app/f)
for folder in ["ui","assets","studio"]:
    shutil.copytree(src/folder,app/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
nsis=os.environ.get("MAKENSIS","makensis")
def compile(script,**opts):
    subprocess.run([nsis,*["-D"+k+"="+str(v) for k,v in opts.items()],str(here/script)],check=True)
compile("launcher.nsi",OUT=payload)
files=sorted(payload.rglob("*"),key=lambda p:len(p.parts),reverse=True)
with (out/"remove.nsh").open("w",encoding="utf8") as f:
    for path in files:
        rel=str(path.relative_to(payload)).replace("/","\\")
        f.write(('RMDir' if path.is_dir() else 'Delete')+' "$INSTDIR\\'+rel+'"\n')
compile("setup.nsi",OUT=out,PAYLOAD=payload)
shutil.make_archive(str(out/"FORJA_3D_0.5_Portatil_x64"),"zip",payload)
