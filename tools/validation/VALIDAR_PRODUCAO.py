"""Windows smoke test using a synthetic mesh, never modifies a user project."""
import subprocess,sys,tempfile,json,argparse,sqlite3,os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(r'D:\Forja'));p.add_argument('--blender',type=Path);a=p.parse_args();root=a.root.resolve();exe=a.blender
if exe is None:
    with sqlite3.connect(root/'projects.sqlite') as c:row=c.execute('SELECT value FROM settings WHERE key=?',('blender',)).fetchone()
    if not row:raise SystemExit('Configure Blender em Motores ou passe --blender.')
    exe=Path(row[0])
if not exe.is_file():raise SystemExit('Blender.exe não encontrado')
source=Path(__file__).resolve().parents[2];sys.path.insert(0,str(source));from backend.engines import glb_info
from PIL import Image
folder=root/'validation'/('production08_'+__import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S'));folder.mkdir(parents=True)
fixture=folder/'fixture.py';fixture.write_text('''import bpy,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.3,location=(1.8,0,0))
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.join()
bpy.ops.export_scene.gltf(filepath=sys.argv[-1],export_format='GLB')
''',encoding='utf-8')
def run(name,cmd):
    log=folder/(name+'.log');print('Teste:',name,flush=True)
    with log.open('wb') as f:r=subprocess.run([str(x) for x in cmd],stdout=f,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError(f'{name} falhou: {log}')
base=folder/'base.glb';prefix=[exe,'-b','-t','2','--factory-startup','--disable-autoexec','--python-exit-code','1','--python'];run('fixture',prefix+[fixture,'--',base]);glb_info(base)
ref=folder/'ref.png';Image.new('RGB',(512,512),(120,40,25)).save(ref)
for action,extra in [('polish',{'selection':{'center':[0,0,0],'radius':1.5}}),('layers',{}),('color',{'refs':{'frente':str(ref)}}),('render',{'meta':str(folder/'camera.json')})]:
    dest=folder/(action+('.png' if action=='render' else '.glb'));job=folder/(action+'.json');job.write_text(json.dumps({'action':action,'source':str(base),'dest':str(dest),**extra}),encoding='utf-8');run(action,prefix+[source/'backend'/'production_blender.py','--',job]);assert dest.is_file();
    if action!='render':print(glb_info(dest))
print('Smoke test Blender concluído. Não valida qualidade visual, IA ou rigging. Logs:',folder)
