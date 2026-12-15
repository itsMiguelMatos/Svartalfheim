"""Blender headless worker. No generated code is executed."""
import bpy,bmesh,json,sys,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
j=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf-8'));action=j['action']
bpy.ops.wm.read_factory_settings(use_empty=True)
def imported(path):
    old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=path);return [o for o in bpy.data.objects if o not in old and o.type=='MESH']
objs=imported(j['source'])
if not objs:raise RuntimeError('Nenhuma malha')
def select(o):
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
def bounds(objects):
    vs=[o.matrix_world@Vector(v) for o in objects for v in o.bound_box];return Vector(tuple(min(v[i] for v in vs) for i in range(3))),Vector(tuple(max(v[i] for v in vs) for i in range(3)))
def world_apply(o):
    w=o.matrix_world.copy();o.parent=None;o.matrix_world=w;select(o);bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
def reject_rig():
    if any(o.type=='ARMATURE' for o in bpy.context.scene.objects):raise RuntimeError('Use revisão anterior ao rig para editar geometria.')
def sphere_selection():
    c=j['selection']['center'];return Vector((c[0],-c[2],c[1])),j['selection']['radius']
def mesh_stats(o):
    bm=bmesh.new();bm.from_mesh(o.data);r=(len(bm.faces),sum(not e.is_manifold for e in bm.edges));bm.free();return r
def export():
    bpy.ops.export_scene.gltf(filepath=j['dest'],export_format='GLB',export_animations=True)
def view(direction):
    lo,hi=bounds(objs);center=(lo+hi)/2;span=max(hi-lo)*1.15
    camdata=bpy.data.cameras.new('FORJA camera');cam=bpy.data.objects.new('FORJA camera',camdata);bpy.context.collection.objects.link(cam);cam.location=center+Vector(direction)*span*3;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();camdata.type='ORTHO';camdata.ortho_scale=span;camdata.clip_end=span*10;camdata.clip_start=max(span*.001,.00001);bpy.context.scene.camera=cam;bpy.context.view_layer.update();return cam,center,span
if action=='render':
    cam,center,span=view((0,-1,0));sc=bpy.context.scene;sc.render.engine='BLENDER_WORKBENCH';sc.render.resolution_x=768;sc.render.resolution_y=768;sc.render.resolution_percentage=100;sc.display.shading.light='STUDIO';sc.display.shading.color_type='SINGLE';sc.display.shading.show_shadows=True;sc.render.filepath=j['dest'];sc.render.image_settings.file_format='PNG';bpy.ops.render.render(write_still=True);Path(j['meta']).write_text(json.dumps({'center':list(center),'span':span}));sys.exit(0)
if action=='polish':
    reject_rig();c,r=sphere_selection();count=0
    for o in objs:
        world_apply(o);bm=bmesh.new();bm.from_mesh(o.data);bm.normal_update();vs=[v for v in bm.verts if (v.co-c).length<r*.94 and not v.is_boundary and all(e.is_manifold and e.calc_face_angle(0)<math.radians(35) for e in v.link_edges)]
        if vs:
            for _ in range(5):bmesh.ops.smooth_vert(bm,verts=vs,factor=.35,use_axis_x=True,use_axis_y=True,use_axis_z=True)
            count+=len(vs);bm.to_mesh(o.data);o.data.update()
        bm.free()
    if not count:raise RuntimeError('Nenhum vértice interno elegível')
    print('Vértices lapidados:',count);export()
elif action=='layers':
    reject_rig();before=len(objs)
    for o in objs:
        select(o);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.separate(type='LOOSE');bpy.ops.object.mode_set(mode='OBJECT')
    after=[o for o in bpy.context.scene.objects if o.type=='MESH'];print('Componentes:',before,'->',len(after))
    if len(after)==before:raise RuntimeError('Malha conectada: separação semântica necessária. Nenhuma peça fictícia gerada.')
    for i,o in enumerate(after):o.name=f'Componente_{i+1:03d}'
    export()
elif action=='replace':
    reject_rig();c,r=sphere_selection();parts=imported(j['candidate']);
    if not parts:raise RuntimeError('Candidato vazio')
    # The selection is a spherical cut, not a semantic boundary. Preserve original as prior revision.
    for o in parts:world_apply(o)
    lo,hi=bounds(parts);mid=(lo+hi)/2;rad=max((v.co-mid).length for o in parts for v in o.data.vertices)
    if rad<=1e-9:raise RuntimeError('Candidato degenerado')
    for o in parts:
        for v in o.data.vertices:v.co=c+(v.co-mid)*(r/rad)
        o.data.update();o.name='FORJA candidato regional'
    # Use exact boolean to cap old mesh. Candidate remains independently editable; not claimed welded.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r,location=c);cutter=bpy.context.object;changed=0
    for o in objs:
        world_apply(o);lo,hi=bounds([o]);closest=Vector(tuple(max(lo[i],min(hi[i],c[i])) for i in range(3)))
        if (closest-c).length>=r:continue
        if not any((v.co-c).length<r for v in o.data.vertices):continue
        if mesh_stats(o)[1]:raise RuntimeError('Malha de origem aberta: corte booleano não validável. Use candidato independente no Blender.')
        select(o);mod=o.modifiers.new('FORJA corte regional','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter;bpy.ops.object.modifier_apply(modifier=mod.name)
        f,bad=mesh_stats(o)
        if not f or bad:raise RuntimeError('Corte gerou malha vazia ou aberta; revisão rejeitada')
        changed+=1
    bpy.data.objects.remove(cutter,do_unlink=True)
    if not changed:raise RuntimeError('Nenhuma malha cortada; amplie seleção')
    print('Candidato alinhado e separado. Valide encaixe e lacunas; não é fusão nem aprovação de impressão.');export()
elif action=='color':
    from bpy_extras.object_utils import world_to_camera_view
    # Projection uses orthographic fit and visible face test. Separate UV layer, no invented back color.
    scene=bpy.context.scene;lo,hi=bounds(objs);span=max(hi-lo)*1.15;center=(lo+hi)/2
    directions={'frente':(0,-1,0),'costas':(0,1,0),'esquerda':(-1,0,0),'direita':(1,0,0)}
    cams={};mats={}
    for name,path in j['refs'].items():
        if name not in directions:continue
        cam,_,_=view(directions[name]);cams[name]=cam
        im=bpy.data.images.load(path,check_existing=True);im.pack();m=bpy.data.materials.new('FORJA referência '+name);m.use_nodes=True;nd=m.node_tree.nodes;tex=nd.new('ShaderNodeTexImage');tex.name='FORJA_Reference_Image';tex.image=im;uv=nd.new('ShaderNodeUVMap');uv.uv_map='FORJA_Projection';m.node_tree.links.new(uv.outputs['UV'],tex.inputs['Vector']);m.node_tree.links.new(tex.outputs['Color'],nd.get('Principled BSDF').inputs['Base Color']);mats[name]=m
    neutral=bpy.data.materials.new('FORJA neutro sem referência');neutral.diffuse_color=(.38,.38,.38,1)
    # World-space BVH for occlusion across all objects.
    verts=[];faces=[]
    for o in objs:
        off=len(verts);verts.extend(o.matrix_world@v.co for v in o.data.vertices);faces.extend(tuple(off+i for i in f.vertices) for f in o.data.polygons)
    tree=BVHTree.FromPolygons(verts,faces,all_triangles=False);del verts,faces
    count=0;total=0
    for o in objs:
        uv=o.data.uv_layers.get('FORJA_Projection') or o.data.uv_layers.new(name='FORJA_Projection');o.data.uv_layers.active=uv;idx={}
        for name,m in mats.items():o.data.materials.append(m);idx[name]=len(o.data.materials)-1
        o.data.materials.append(neutral);blank=len(o.data.materials)-1;normalmat=o.matrix_world.to_3x3().inverted_safe().transposed()
        for f in o.data.polygons:
            total+=1;pt=o.matrix_world@f.center;n=(normalmat@f.normal).normalized();best=None
            for name in sorted(cams,key=lambda k:n.dot(Vector(directions[k])),reverse=True):
                direction=Vector(directions[name]);score=n.dot(direction)
                if score<.20:continue
                hit,_,_,_=tree.ray_cast(pt+direction*span*.0002,direction,span*4)
                if hit is not None:continue
                # Preserve image aspect: centered square fit with transparent/neutral outside.
                im=mats[name].node_tree.nodes.get('FORJA_Reference_Image').image;w,h=im.size;ratio=w/max(h,1);cam=cams[name]
                def coords(point):
                    # camera local coordinates, square orthographic mapping
                    v=cam.matrix_world.inverted()@point;u=.5+v.x/span;vv=.5+v.y/span
                    return (.5+(u-.5)/min(1,ratio),.5+(vv-.5)/min(1,1/ratio))
                values=[coords(o.matrix_world@o.data.vertices[o.data.loops[i].vertex_index].co) for i in f.loop_indices]
                if any(not 0<=x<=1 or not 0<=y<=1 for x,y in values):continue
                best=name
                for i,value in zip(f.loop_indices,values):uv.data[i].uv=value
                break
            f.material_index=idx[best] if best else blank;count+=bool(best)
    for cam in cams.values():bpy.data.objects.remove(cam,do_unlink=True)
    print(f'Faces projetadas: {count}/{total}. Restante neutro; alinhamento aproximado.');export()
elif action=='rig':
    reject_rig();lo,hi=bounds(objs);h=hi.z-lo.z;span=j['camera']['span'];center=Vector(j['camera']['center']);pts=j['landmarks'];verts=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
    # Fit estimated image landmarks to local cross-section depth using a 2D nearest-neighbor index.
    kd=KDTree(len(verts))
    for i,v in enumerate(verts):kd.insert(Vector((v.x,v.z,0)),i)
    kd.balance();fit={}
    for k,(u,v) in pts.items():
        x=center.x+(u-.5)*span;z=center.z+(.5-v)*span;near=kd.find_n(Vector((x,z,0)),min(160,len(verts)));dist=near[0][2]
        if dist>h*.09:raise RuntimeError('Landmark distante da malha: '+k)
        depth=sorted(verts[i].y for _,i,d in near);fit[k]=Vector((x,depth[len(depth)//2],z))
    arm=bpy.data.armatures.new('FORJA armature');rig=bpy.data.objects.new('FORJA visual rig',arm);bpy.context.collection.objects.link(rig);select(rig);rig.show_in_front=True;bpy.ops.object.mode_set(mode='EDIT')
    def bone(name,a,b,parent=None):
        if (a-b).length<h*.012:raise RuntimeError('Osso degenerado: '+name)
        e=arm.edit_bones.new(name);e.head=a;e.tail=b
        if parent:e.parent=arm.edit_bones[parent]
    bone('pelvis',fit['pelvis'],fit['chest']);bone('chest',fit['chest'],fit['neck'],'pelvis');bone('head',fit['neck'],fit['head'],'chest')
    for side in ('L','R'):
        k=lambda n:fit[n+'.'+side];s='.'+side
        bone('clavicle'+s,fit['chest'],k('shoulder'),'chest');bone('upper_arm'+s,k('shoulder'),k('elbow'),'clavicle'+s);bone('forearm'+s,k('elbow'),k('wrist'),'upper_arm'+s);bone('hand'+s,k('wrist'),k('hand'),'forearm'+s);bone('thigh'+s,k('hip'),k('knee'),'pelvis');bone('shin'+s,k('knee'),k('ankle'),'thigh'+s);bone('foot'+s,k('ankle'),k('toe'),'shin'+s)
    bpy.ops.object.mode_set(mode='OBJECT')
    # Use explicit normalized distance-based skinning; no claim of automatic semantic armor separation.
    bones=[(b.name,b.head_local.copy(),b.tail_local.copy()) for b in arm.bones]
    for o in objs:
        w=o.matrix_world.copy();o.parent=rig;o.matrix_world=w;mod=o.modifiers.new('FORJA skin','ARMATURE');mod.object=rig;groups={name:o.vertex_groups.new(name=name) for name,_,_ in bones}
        for v in o.data.vertices:
            p=w@v.co;ds=[]
            for name,a,b in bones:
                ab=b-a;t=max(0,min(1,(p-a).dot(ab)/ab.length_squared));ds.append(((p-a-t*ab).length_squared,name))
            ds.sort();near=ds[:3];ws=[1/(d+(h*.018)**2)**2 for d,_ in near];total=sum(ws)
            for (_,name),weight in zip(near,ws):groups[name].add([v.index],weight/total,'REPLACE')
    # Pose test clip; restore rest pose and leave animation available.
    sc=bpy.context.scene;sc.frame_start=1;sc.frame_end=40
    for frame,angle in [(1,0),(20,.35),(40,0)]:
        for name in ['forearm.L','forearm.R','shin.L','shin.R']:
            b=rig.pose.bones[name];b.rotation_mode='XYZ';b.rotation_euler=(angle,0,0);b.keyframe_insert('rotation_euler',frame=frame)
    sc.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=j['blend']);print('Rig com pesos normalizados e clip de teste; valide deformações e pivôs.');export()
else:raise RuntimeError('Ação desconhecida')
