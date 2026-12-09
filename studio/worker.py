"""Trusted Blender background worker. All distances are in object-local units unless stated."""
import bpy
import json
import hashlib
import numpy as np
import math
import sys
from pathlib import Path
from mathutils import Vector
from uuid import uuid4

job = json.loads(Path(sys.argv[-1]).read_text(encoding="utf8"))
out = Path(job["out"])
bpy.ops.wm.read_factory_settings(use_empty=True)
if Path(job["source"]).suffix == ".blend":
    bpy.ops.wm.open_mainfile(filepath=job["source"],load_ui=False,use_scripts=False)
else:
    bpy.ops.import_scene.gltf(filepath=job["source"])
scene = bpy.context.scene
objects = [o for o in scene.objects if o.type == "MESH"]
parts = {}
for obj in objects:
    key = obj.get("forja_id")
    if not isinstance(key, str) or key in parts:
        key = uuid4().hex
    obj["forja_id"] = key
    parts[key] = obj

def bbox(obj):
    return [obj.matrix_world @ Vector(point) for point in obj.bound_box]

def bounds(points):
    return tuple(Vector(tuple(fn(p[i] for p in points) for i in range(3))) for fn in (min,max))

def detach(obj):
    if obj.data.users > 1:
        obj.data = obj.data.copy()

for action in job.get("actions", []):
    obj = parts[action["part_id"]]
    detach(obj)
    kind = action["op"]
    if kind == "scale_region":
        axis = "xyz".index(action["axis"])
        lo,hi = bounds([v.co for v in obj.data.vertices])
        pivot = {"min":lo, "max":hi, "center":(hi+lo)*0.5}[action["pivot"]][axis]
        for v in obj.data.vertices:
            v.co[axis] = pivot + (v.co[axis]-pivot)*action["factor"]
    elif kind == "move_region":
        offset = Vector(action["vector"])
        for v in obj.data.vertices:
            v.co += offset
    elif kind == "set_material":
        mat = bpy.data.materials.new(obj.name+"_PBR")
        mat.use_nodes = True
        node = mat.node_tree.nodes.get("Principled BSDF")
        rgb = bytes.fromhex(action["color"][1:])
        linear = [((v/255+.055)/1.055)**2.4 if v/255>.04045 else v/255/12.92 for v in rgb]
        node.inputs["Base Color"].default_value = (*linear,1)
        node.inputs["Metallic"].default_value = action["metallic"]
        node.inputs["Roughness"].default_value = action["roughness"]
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        for p in obj.data.polygons: p.material_index = 0
    elif kind == "add_prop":
        # Decorative low-poly game prop. Origin is the clicked world-space grip.
        from mathutils import geometry
        grip=Vector(action["anchor"])
        lo,hi=bounds(bbox(obj))
        if any(grip[i]<lo[i]-.001 or grip[i]>hi[i]+.001 for i in range(3)): raise ValueError("Encaixe fora da peça")
        lo,hi=bounds([point for part in parts.values() for point in bbox(part)])
        length=(hi.z-lo.z)*action["length"]
        direction=Vector(action["direction"]).normalized()
        rot=Vector((0,0,1)).rotation_difference(direction)
        rings=[(-.55,.005),(-.52,.010),(.22,.010),(.26,.018),(.29,.012),(.31,.042),(.45,.001)]
        vertices=[];faces=[]
        for row,(z,r) in enumerate(rings):
            for i in range(8):
                t=i*math.tau/8
                vertices.append(tuple(rot @ Vector((math.cos(t)*r,math.sin(t)*r,z))*length))
                if row:
                    v=(row-1)*8+i;w=(row-1)*8+(i+1)%8
                    faces.append((v,w,w+8,v+8))
        faces.extend([tuple(reversed(range(8))),tuple(range(len(vertices)-8,len(vertices)))])
        data=bpy.data.meshes.new("Adereço de arena"); data.from_pydata(vertices,[],faces);data.update()
        prop=bpy.data.objects.new("Lança · adereço",data);scene.collection.objects.link(prop);prop.location=grip
        key=uuid4().hex;prop["forja_id"]=key;parts[key]=prop
    elif kind == "split_region":
        # Rectangle projected in normalized front-view object bounds; whole faces, all depths.
        import bmesh
        if obj.data.shape_keys or obj.modifiers: raise ValueError("Peça deformável: separação indisponível")
        lo,hi = bounds(bbox(obj))
        x0,z0,x1,z1 = action["rect"]
        def inside(face):
            p = obj.matrix_world @ face.calc_center_median() - lo
            return x0 <= p.x/max(hi.x-lo.x,1e-10) <= x1 and z0 <= p.z/max(hi.z-lo.z,1e-10) <= z1
        for keep, target in [(True,obj.copy()),(False,obj)]:
            if keep:
                target.data = obj.data.copy()
                scene.collection.objects.link(target)
                target.name = action["name"]
                target["forja_id"] = uuid4().hex
                parts[target["forja_id"]] = target
            bm = bmesh.new()
            bm.from_mesh(target.data)
            remove = [f for f in bm.faces if inside(f) != keep]
            if not remove or len(remove)==len(bm.faces): raise ValueError("Seleção vazia ou integral")
            bmesh.ops.delete(bm,geom=remove,context='FACES')
            bm.to_mesh(target.data)
            bm.free()
    else: raise ValueError("Operação desconhecida")
    obj.data.update()
bpy.context.view_layer.update()
meta = []
for key,obj in parts.items():
    lo,hi=bounds(bbox(obj))
    coords=np.empty(len(obj.data.vertices)*3,np.float32)
    obj.data.vertices.foreach_get("co",coords)
    loops=np.empty(len(obj.data.loops),np.int32)
    obj.data.loops.foreach_get("vertex_index",loops)
    fingerprint=hashlib.sha256(coords.tobytes()+loops.tobytes()+np.asarray(obj.matrix_world,dtype=np.float32).tobytes()).hexdigest()
    meta.append(dict(geometry_sha256=fingerprint,id=key,name=obj.name,vertices=len(obj.data.vertices),faces=sum(len(p.vertices)-2 for p in obj.data.polygons),
                     degenerate=sum(p.area<1e-12 for p in obj.data.polygons),bounds=[list(lo),list(hi)],
                     materials=[m.name for m in obj.data.materials if m]))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"source.blend"),compress=True)
bpy.ops.export_scene.gltf(filepath=str(out/"mesh.glb"),export_format="GLB",export_extras=True,export_cameras=False,export_lights=False)
# One fixed orthographic calibration for all revisions of this reconstruction.
lo,hi=bounds([p for obj in parts.values() for p in bbox(obj)])
cal=job.get("camera") or dict(center=list((hi+lo)*.5),scale=max(hi.z-lo.z,math.hypot(hi.x-lo.x,hi.y-lo.y),.001)*1.10)
center=Vector(cal["center"])
scale=cal["scale"]
for o in list(scene.objects):
    if o.type in ('CAMERA','LIGHT'): bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.object.camera_add()
cam=bpy.context.object
scene.camera=cam
cam.data.type='ORTHO'
cam.data.ortho_scale=scale
cam.data.clip_start=max(.00001,scale*.0001)
cam.data.clip_end=scale*12
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=12
scene.cycles.use_denoising=False
scene.world=bpy.data.worlds.new("Neutral")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(1,1,1,1)
scene.render.film_transparent=True
scene.render.resolution_x=scene.render.resolution_y=320
scene.render.resolution_percentage=100
scene.view_settings.view_transform='Standard'
for degree in [0,45,90,180]:
    a=math.radians(degree)
    cam.location=center+Vector((math.sin(a),-math.cos(a),0))*scale*3
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/f"{degree}.png")
    bpy.ops.render.render(write_still=True)
has_lod=sum(p["faces"] for p in meta)>35000
if has_lod:
    ratio=24000/sum(p["faces"] for p in meta)
    for obj in parts.values():
        if len(obj.data.polygons)>150:
            mod=obj.modifiers.new("Viewport LOD","DECIMATE")
            mod.ratio=ratio
    bpy.ops.export_scene.gltf(filepath=str(out/"lod.glb"),export_format="GLB",export_apply=True,export_extras=True,export_cameras=False,export_lights=False)
(out/"meta.json").write_text(json.dumps(dict(parts=meta,camera=cal,lod=has_lod)),encoding="utf8")
