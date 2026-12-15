"""Run inside Blender background mode. Uses generated fixtures, never Atos."""
import bpy, sys, tempfile, importlib.util, json, struct
from pathlib import Path
p=Path(__file__).resolve().parents[2]/'backend'/'forja_workshop.py'
spec=importlib.util.spec_from_file_location('forja_workshop_validation',p);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
bpy.ops.wm.read_factory_settings(use_empty=True);m.register();c=bpy.context
bpy.ops.mesh.primitive_cube_add(size=1);cube=c.object
assert 'FINISHED' in bpy.ops.forja.repair();assert m.stats(cube.data)['nonmanifold_edges']==0
assert 'FINISHED' in bpy.ops.forja.uv();assert len(cube.data.uv_layers)>0
c.scene.forja_height=180;assert 'FINISHED' in bpy.ops.forja.size();c.view_layer.update();assert abs(cube.dimensions.z-.18)<1e-5
assert 'FINISHED' in bpy.ops.forja.rig();rig=c.scene.forja_rig;assert len(rig.data.bones)==20
m.activate(c,cube);c.scene.forja_bone='chest';assert 'FINISHED' in bpy.ops.forja.bind();assert cube.parent==rig and cube.parent_bone=='chest'
assert 'FINISHED' in bpy.ops.forja.limit();assert len(rig.pose.bones['chest'].constraints)==1
assert 'FINISHED' in bpy.ops.forja.neutral();assert c.object!=cube and len(c.object.data.materials)==1
assert 'FINISHED' in bpy.ops.forja.joint();objs=m.selected_meshes(c);assert len(objs)==2
for o in objs:assert m.stats(o.data)['nonmanifold_edges']==0
with tempfile.TemporaryDirectory() as tmp:
    assert 'FINISHED' in bpy.ops.forja.export(directory=tmp)
    report=json.loads((Path(tmp)/'forja_manifest.json').read_text());assert len(report['parts'])==2
    for part in report['parts']:
        b=(Path(tmp)/part['file']).read_bytes();n=struct.unpack_from('<I',b,80)[0];assert n>0 and len(b)==84+50*n
print('FORJA SMOKE TEST: OK — fixture, UV, escala, rig, vínculo, limite, cópia neutra, conector e STL.')
