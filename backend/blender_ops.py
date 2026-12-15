# Executed only by Blender, never by the language model.
import bpy, json, sys, math
from mathutils import Vector
from pathlib import Path
j=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=j['source'])
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
if not meshes:raise RuntimeError('Nenhuma malha')
def gltf(v):return Vector((v.x,v.z,-v.y))
def inside(v,r):return (v-Vector(r['center'])).length<=r['radius']
def color_linear(c):return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
if j['action']=='edit':
    op=j['operation'];r=j['selection'];locks=j['locks'];changed=0
    mat=None
    if op['operation']=='material':
        mat=bpy.data.materials.new('FORJA · material local');mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');c=op['color'].lstrip('#');bs.inputs['Base Color'].default_value=tuple(color_linear(int(c[i:i+2],16)/255) for i in (0,2,4))+(1,);bs.inputs['Metallic'].default_value=op['metallic'];bs.inputs['Roughness'].default_value=op['roughness']
    for obj in meshes:
        if obj.data.users>1:obj.data=obj.data.copy()
        world=obj.matrix_world.copy();inv=world.inverted();mesh=obj.data
        coords=[gltf(world@v.co) for v in mesh.vertices]
        chosen={i for i,v in enumerate(coords) if inside(v,r) and not any(inside(v,k) for k in locks)}
        if not chosen:continue
        if mat:
            mesh.materials.append(mat);idx=len(mesh.materials)-1
            for f in mesh.polygons:
                if all(i in chosen for i in f.vertices):f.material_index=idx;changed+=1
        else:
            center=Vector(r['center']);axes=range(3) if op['axis']=='all' else ['xyz'.index(op['axis'])]
            for i in chosen:
                v=coords[i].copy();dist=(v-center).length/r['radius'];w=(1-dist*dist)**2
                for a in axes:
                    if op['operation']=='scale':v[a]+= (v[a]-center[a])*(op['factor']-1)*w
                    else:v[a]+=op['delta']*w
                mesh.vertices[i].co=inv@Vector((v.x,-v.z,v.y));changed+=1
        mesh.update()
    if not changed:raise RuntimeError('Nenhum vértice/face elegível; amplie ou desloque a seleção')
    print('Elementos alterados:',changed)
else:
    target=j.get('triangles',0)
    if target:
        total=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes);ratio=min(1,target/max(1,total))
        if ratio<1:
            for obj in meshes:
                bpy.context.view_layer.objects.active=obj;mod=obj.modifiers.new('FORJA · decimate','DECIMATE');mod.ratio=ratio;bpy.ops.object.modifier_apply(modifier=mod.name)
dest=j['dest'];ext=Path(dest).suffix.lower()
if ext=='.glb':bpy.ops.export_scene.gltf(filepath=dest,export_format='GLB')
elif ext=='.gltf':bpy.ops.export_scene.gltf(filepath=dest,export_format='GLTF_SEPARATE')
elif ext=='.obj':bpy.ops.wm.obj_export(filepath=dest,export_materials=True)
elif ext=='.stl':bpy.ops.wm.stl_export(filepath=dest)
elif ext=='.fbx':bpy.ops.export_scene.fbx(filepath=dest,path_mode='COPY',embed_textures=True)
else:raise RuntimeError('Formato inválido')
