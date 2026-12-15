"""FORJA Workshop — Blender 4.2+; local, independent of reconstruction engines."""
bl_info = {'name':'FORJA | Oficina de produção','author':'FORJA','version':(0,7,0),'blender':(4,2,0),'location':'View3D > Sidebar > FORJA','category':'Object'}
import bpy, bmesh, math, json, sys, struct, re
from pathlib import Path
from mathutils import Vector
from bpy.props import FloatProperty, StringProperty, PointerProperty, EnumProperty


def selected_meshes(context):
    objs=[o for o in context.selected_objects if o.type=='MESH' and not o.get('forja_original')]
    if not objs: raise ValueError('Selecione uma ou mais malhas de trabalho.')
    return objs


def activate(context,obj):
    if context.object and context.object.mode!='OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); context.view_layer.objects.active=obj


def bounds(objs):
    pts=[o.matrix_world@Vector(p) for o in objs for p in o.bound_box]
    return Vector(tuple(min(p[i] for p in pts) for i in range(3))), Vector(tuple(max(p[i] for p in pts) for i in range(3)))


def stats(mesh):
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        return {'vertices':len(bm.verts),'faces':len(bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'loose_vertices':sum(not v.link_edges for v in bm.verts),'degenerate_faces':sum(f.calc_area()<1e-14 for f in bm.faces),'inconsistent_edges':sum(e.is_manifold and not e.is_contiguous for e in bm.edges)}
    finally: bm.free()


def report(context,objs):
    dg=context.evaluated_depsgraph_get(); data=[]
    for o in objs:
        ev=o.evaluated_get(dg); mesh=ev.to_mesh()
        try:
            s=stats(mesh); lo,hi=bounds([ev]); s.update(name=o.name,dimensions_mm=[round(x*context.scene.unit_settings.scale_length*1000,3) for x in hi-lo]);data.append(s)
        finally: ev.to_mesh_clear()
    return data


class SafeOperator:
    def execute(self,context):
        try:
            self.run(context);return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'},str(e));return {'CANCELLED'}

class FORJA_OT_repair(SafeOperator,bpy.types.Operator):
    bl_idname='forja.repair';bl_label='Limpeza conservadora';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        for o in selected_meshes(c):
            if o.data.users>1:o.data=o.data.copy()
            bm=bmesh.new()
            try:
                bm.from_mesh(o.data); d=max((o.dimensions.length),1e-6)*1e-6/max(max(abs(v) for v in o.scale),1e-8)
                bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=d)
                bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=d)
                loose=[v for v in bm.verts if not v.link_faces]
                if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
                bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);o.data.update()
            finally:bm.free()
        self.report({'INFO'},'Limpeza concluída. Não fecha buracos nem garante impressão.')

class FORJA_OT_polish(SafeOperator,bpy.types.Operator):
    bl_idname='forja.polish';bl_label='Lapidar seleção (bordas fixas)';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        o=c.edit_object
        if not o or o.type!='MESH' or o.get('forja_original'):raise ValueError('Edit Mode: selecione vértices da região a lapidar.')
        bm=bmesh.from_edit_mesh(o.data); vs=[v for v in bm.verts if v.select and not v.is_boundary and v.link_edges and all(e.other_vert(v).select and e.is_manifold and e.calc_face_angle(0)<math.radians(35) for e in v.link_edges)]
        if not vs:raise ValueError('Nenhum vértice interno elegível; preservei fronteiras e quinas.')
        for _ in range(3):
            targets={v:v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges),Vector())/len(v.link_edges),0.18) for v in vs}
            for v,co in targets.items():v.co=co
        bmesh.update_edit_mesh(o.data,loop_triangles=True,destructive=False)

class FORJA_OT_loose(SafeOperator,bpy.types.Operator):
    bl_idname='forja.loose';bl_label='Separar ilhas desconectadas';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        for o in selected_meshes(c):
            activate(c,o);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.separate(type='LOOSE');bpy.ops.object.mode_set(mode='OBJECT')
        self.report({'INFO'},'Separadas apenas ilhas reais; peças fundidas exigem seleção manual.')

class FORJA_OT_split(SafeOperator,bpy.types.Operator):
    bl_idname='forja.split';bl_label='Separar faces selecionadas';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if not c.edit_object or c.edit_object.type!='MESH' or c.edit_object.get('forja_original'):raise ValueError('Selecione faces em Edit Mode.')
        bm=bmesh.from_edit_mesh(c.edit_object.data)
        if not any(f.select for f in bm.faces):raise ValueError('Nenhuma face selecionada.')
        bpy.ops.mesh.separate(type='SELECTED');bpy.ops.object.mode_set(mode='OBJECT')

class FORJA_OT_rig(SafeOperator,bpy.types.Operator):
    bl_idname='forja.rig';bl_label='Criar guia humanoide editável';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        objs=selected_meshes(c);lo,hi=bounds(objs);h=hi.z-lo.z
        if h<=1e-6:raise ValueError('Altura inválida.')
        center=(lo+hi)/2
        # Template deliberately uses height rather than full width (weapon/cape bias).
        def p(x,z):return Vector((center.x+x*h,center.y,lo.z+z*h))
        arm=bpy.data.armatures.new('FORJA · armature');rig=bpy.data.objects.new('FORJA · rig guia',arm);c.collection.objects.link(rig);activate(c,rig);rig.show_in_front=True;arm.display_type='OCTAHEDRAL';bpy.ops.object.mode_set(mode='EDIT')
        def bone(name,a,b,parent=None):
            eb=arm.edit_bones.new(name);eb.head=a;eb.tail=b
            if parent:eb.parent=arm.edit_bones[parent]
        bone('root',p(0,.02),p(0,.13));bone('pelvis',p(0,.49),p(0,.56),'root');bone('spine',p(0,.56),p(0,.68),'pelvis');bone('chest',p(0,.68),p(0,.80),'spine');bone('neck',p(0,.80),p(0,.88),'chest');bone('head',p(0,.88),p(0,.99),'neck')
        for s,sgn in [('L',1),('R',-1)]:
            def q(x,z):return p(sgn*x,z)
            bone('clavicle.'+s,q(.02,.79),q(.15,.78),'chest');bone('upper_arm.'+s,q(.15,.78),q(.19,.62),'clavicle.'+s);bone('forearm.'+s,q(.19,.62),q(.20,.47),'upper_arm.'+s);bone('hand.'+s,q(.20,.47),q(.20,.41),'forearm.'+s)
            bone('thigh.'+s,q(.075,.50),q(.08,.28),'pelvis');bone('shin.'+s,q(.08,.28),q(.08,.065),'thigh.'+s);bone('foot.'+s,q(.08,.065),q(.08,.018),'shin.'+s)
        bpy.ops.object.mode_set(mode='OBJECT');c.scene.forja_rig=rig;c.scene.forja_bone='chest';self.report({'INFO'},'Guia aproximada: ajuste os ossos em Edit Mode antes de vincular peças.')

class FORJA_OT_bind(SafeOperator,bpy.types.Operator):
    bl_idname='forja.bind';bl_label='Vincular peças rígidas ao osso';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        rig=c.scene.forja_rig;name=c.scene.forja_bone
        if not rig or rig.type!='ARMATURE' or name not in rig.data.bones:raise ValueError('Escolha o rig e um nome de osso válido.')
        objs=selected_meshes(c)
        if any(o.parent or any(m.type=='ARMATURE' for m in o.modifiers) for o in objs):raise ValueError('Desvincule peças já parentadas/rigadas antes de alterar o vínculo.')
        for o in objs:
            w=o.matrix_world.copy();o.parent=rig;o.parent_type='BONE';o.parent_bone=name;o.matrix_world=w
        self.report({'INFO'},'Vínculo rígido criado. Teste a rotação no Pose Mode.')

class FORJA_OT_limit(SafeOperator,bpy.types.Operator):
    bl_idname='forja.limit';bl_label='Limitar dobradiça digital';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        s=c.scene;rig=s.forja_rig;name=s.forja_bone
        if not rig or rig.type!='ARMATURE' or name not in rig.pose.bones:raise ValueError('Escolha o rig e um osso válido.')
        if s.forja_min>s.forja_max:raise ValueError('Ângulo mínimo maior que máximo.')
        pb=rig.pose.bones[name];con=pb.constraints.get('FORJA · dobradiça') or pb.constraints.new('LIMIT_ROTATION');con.name='FORJA · dobradiça';con.owner_space='LOCAL';con.use_transform_limit=True
        for axis in 'xyz':
            setattr(con,'use_limit_'+axis,True);setattr(con,'min_'+axis,math.radians(s.forja_min) if axis==s.forja_axis.lower() else 0);setattr(con,'max_'+axis,math.radians(s.forja_max) if axis==s.forja_axis.lower() else 0)
        self.report({'INFO'},'Limite aplicado ao eixo local do osso. Não verifica colisões físicas.')

class FORJA_OT_neutral(SafeOperator,bpy.types.Operator):
    bl_idname='forja.neutral';bl_label='Criar cópia neutra para pintura';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        objs=selected_meshes(c);dg=c.evaluated_depsgraph_get();col=bpy.data.collections.new('FORJA · Pintura neutra');c.scene.collection.children.link(col);mat=bpy.data.materials.new('FORJA · Argila neutra');mat.diffuse_color=(.62,.62,.62,1);mat.use_nodes=True;mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.62,.62,.62,1)
        copies=[]
        for o in objs:
            ev=o.evaluated_get(dg);mesh=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=dg);mesh.materials.clear();mesh.materials.append(mat)
            for face in mesh.polygons:face.material_index=0
            clone=bpy.data.objects.new(o.name+' · neutro',mesh);col.objects.link(clone);clone.matrix_world=ev.matrix_world.copy();copies.append(clone)
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:o.hide_set(True);o.hide_render=True
        for o in copies:o.select_set(True)
        c.view_layer.objects.active=copies[0]
        self.report({'INFO'},'Cópia neutra da geometria avaliada; materiais originais preservados e objetos originais ocultos na viewport e render; reative no Outliner.')

class FORJA_OT_uv(SafeOperator,bpy.types.Operator):
    bl_idname='forja.uv';bl_label='Criar UV onde estiver ausente';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        for o in selected_meshes(c):
            if len(o.data.uv_layers):continue
            activate(c,o);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(island_margin=0.03);bpy.ops.object.mode_set(mode='OBJECT')

class FORJA_OT_clay(SafeOperator,bpy.types.Operator):
    bl_idname='forja.clay';bl_label='Alternar argila / materiais';bl_options={'REGISTER'}
    def run(self,c):
        sh=c.space_data.shading
        if sh.type=='SOLID' and sh.color_type=='SINGLE':sh.type='MATERIAL'
        else:sh.type='SOLID';sh.color_type='SINGLE';sh.single_color=(.62,.62,.62)

class FORJA_OT_size(SafeOperator,bpy.types.Operator):
    bl_idname='forja.size';bl_label='Definir altura real (mm)';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        objs=selected_meshes(c)
        if any(o.parent or any(m.type=='ARMATURE' for m in o.modifiers) for o in objs):raise ValueError('Defina a escala antes do rig.')
        lo,hi=bounds(objs);h=hi.z-lo.z
        if h<=1e-6:raise ValueError('Altura inválida.')
        factor=c.scene.forja_height/(1000*c.scene.unit_settings.scale_length*h);center=(lo+hi)/2
        for o in objs:o.location=center+(o.location-center)*factor;o.scale*=factor
        c.scene.unit_settings.system='METRIC';c.scene.unit_settings.length_unit='MILLIMETERS'

class FORJA_OT_report(SafeOperator,bpy.types.Operator):
    bl_idname='forja.report';bl_label='Relatório de malhas';bl_options={'REGISTER'}
    def run(self,c):
        rows=report(c,selected_meshes(c));t=bpy.data.texts.get('FORJA · análise') or bpy.data.texts.new('FORJA · análise');t.clear();t.write(json.dumps({'notice':'Teste topológico básico. Não verifica autointerseções, espessura, resistência ou suportes.','parts':rows},indent=2,ensure_ascii=False));self.report({'INFO'},'Relatório em Text Editor > FORJA · análise')


def ring_geometry(n,inner,outer,h):
    verts=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for z,r in [(0,outer),(h,outer),(0,inner),(h,inner)] for i in range(n)]
    faces=[]
    for i in range(n):
        j=(i+1)%n;faces.extend([(i,j,n+j,n+i),(2*n+j,2*n+i,3*n+i,3*n+j),(j,i,2*n+i,2*n+j),(n+i,n+j,3*n+j,3*n+i)])
    return verts,faces

class FORJA_OT_joint(SafeOperator,bpy.types.Operator):
    bl_idname='forja.joint';bl_label='Gerar pino + anel de teste';bl_options={'REGISTER','UNDO'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        s=c.scene;unit=1/(1000*s.unit_settings.scale_length);r=s.forja_diameter*.5*unit;inner=r+s.forja_clearance*unit;outer=inner+s.forja_wall*unit;h=s.forja_joint_length*unit;origin=s.cursor.location.copy()
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=h,location=origin+Vector((0,0,h/2)));pin=c.object;pin.name='FORJA · pino teste'
        v,f=ring_geometry(64,inner,outer,h);mesh=bpy.data.meshes.new('FORJA · anel');mesh.from_pydata(v,[],f);mesh.update();ring=bpy.data.objects.new('FORJA · encaixe teste',mesh);c.collection.objects.link(ring);ring.location=origin+Vector((r+outer+2*unit,0,0));ring.select_set(True)
        self.report({'INFO'},'Par de calibração gerado. Não é encaixe automático no personagem.')

class FORJA_OT_export(SafeOperator,bpy.types.Operator):
    bl_idname='forja.export';bl_label='Exportar STL por peça (mm)';bl_options={'REGISTER'}
    directory:StringProperty(subtype='DIR_PATH')
    def invoke(self,c,event):
        c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def run(self,c):
        if c.mode!='OBJECT':raise ValueError('Use Object Mode.')
        objs=selected_meshes(c);rows=report(c,objs)
        if any(r['nonmanifold_edges'] or r['degenerate_faces'] or r['inconsistent_edges'] or not r['faces'] for r in rows):raise ValueError('Há peças abertas, degeneradas ou com orientação inconsistente. Gere o relatório e repare antes.')
        root=Path(self.directory).resolve();root.mkdir(parents=True,exist_ok=True);dg=c.evaluated_depsgraph_get();unit=1000*c.scene.unit_settings.scale_length
        targets=[]
        for i,o in enumerate(objs):
            name=re.sub(r'[^a-zA-Z0-9_-]+','_',o.name).strip('_') or 'peca';targets.append(root/f'{i+1:03d}_{name}.stl')
        manifest=root/'forja_manifest.json'
        if manifest.exists() or any(p.exists() for p in targets):raise ValueError('Escolha uma pasta vazia para evitar sobrescritas.')
        for o,path in zip(objs,targets):
            ev=o.evaluated_get(dg);m=ev.to_mesh()
            try:
                m.calc_loop_triangles();w=ev.matrix_world;flip=w.to_3x3().determinant()<0
                with path.open('xb') as f:
                    f.write(b'FORJA STL millimeters'.ljust(80,b'\0'));f.write(struct.pack('<I',len(m.loop_triangles)))
                    for t in m.loop_triangles:
                        idx=list(t.vertices);idx=idx[::-1] if flip else idx;a,b,d=[(w@m.vertices[k].co)*unit for k in idx];n=(b-a).cross(d-a).normalized();f.write(struct.pack('<12fH',*n,*a,*b,*d,0))
            finally:ev.to_mesh_clear()
        manifest.write_text(json.dumps({'unit':'mm','warning':'Topologia básica apenas; revise espessuras, interseções e suportes no fatiador.','parts':[dict(r,file=p.name) for r,p in zip(rows,targets)]},indent=2,ensure_ascii=False),encoding='utf-8');self.report({'INFO'},f'{len(targets)} STL exportados em milímetros.')

class FORJA_PT_workshop(bpy.types.Panel):
    bl_label='FORJA / Oficina';bl_idname='FORJA_PT_workshop';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='FORJA'
    def draw(self,c):
        l=self.layout;s=c.scene
        col=l.box();col.label(text='01 / Lapidação');col.operator('forja.repair');col.operator('forja.polish');col.operator('forja.loose');col.operator('forja.split')
        col=l.box();col.label(text='02 / Escala e esqueleto');col.prop(s,'forja_height');col.operator('forja.size');col.operator('forja.rig');col.prop(s,'forja_rig');col.prop(s,'forja_bone');col.operator('forja.bind');col.prop(s,'forja_axis');col.prop(s,'forja_min');col.prop(s,'forja_max');col.operator('forja.limit')
        col=l.box();col.label(text='03 / Materiais');col.operator('forja.uv');col.operator('forja.clay');col.operator('forja.neutral')
        col=l.box();col.label(text='04 / Fabricação');col.prop(s,'forja_diameter');col.prop(s,'forja_clearance');col.prop(s,'forja_wall');col.prop(s,'forja_joint_length');col.operator('forja.joint');col.operator('forja.report');col.operator('forja.export')

CLASSES=(FORJA_OT_repair,FORJA_OT_polish,FORJA_OT_loose,FORJA_OT_split,FORJA_OT_rig,FORJA_OT_bind,FORJA_OT_limit,FORJA_OT_neutral,FORJA_OT_uv,FORJA_OT_clay,FORJA_OT_size,FORJA_OT_report,FORJA_OT_joint,FORJA_OT_export,FORJA_PT_workshop)
PROPS={'forja_height':FloatProperty(name='Altura mm',default=180,min=10,max=2000),'forja_rig':PointerProperty(name='Rig',type=bpy.types.Object),'forja_bone':StringProperty(name='Osso',default='chest'),'forja_axis':EnumProperty(name='Eixo local',items=[(a,a,'') for a in 'XYZ'],default='X'),'forja_min':FloatProperty(name='Mínimo °',default=0,min=-180,max=180),'forja_max':FloatProperty(name='Máximo °',default=120,min=-180,max=180),'forja_diameter':FloatProperty(name='Diâmetro mm',default=4,min=1,max=30),'forja_clearance':FloatProperty(name='Folga radial mm',default=.25,min=.05,max=2),'forja_wall':FloatProperty(name='Parede mm',default=2,min=.5,max=10),'forja_joint_length':FloatProperty(name='Comprimento mm',default=8,min=2,max=40)}
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    for k,v in PROPS.items():setattr(bpy.types.Scene,k,v)
def unregister():
    for k in PROPS:delattr(bpy.types.Scene,k)
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)


def launch(source,dest):
    # Started with --factory-startup; never execute scripts embedded in source files.
    register();bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(source));c=bpy.context;objs=[o for o in c.scene.objects if o.type=='MESH'];
    if not objs:raise ValueError('GLB sem malhas.')
    c.scene.unit_settings.system='METRIC';c.scene.unit_settings.scale_length=1
    original=bpy.data.collections.new('00 · Referência original (oculta)');c.scene.collection.children.link(original)
    for o in objs:
        clone=o.copy();clone.data=o.data.copy();clone.parent=None;clone.matrix_world=o.matrix_world.copy();clone['forja_original']=True;original.objects.link(clone);clone.hide_render=True
    original.hide_viewport=True;original.hide_render=True
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        world=o.matrix_world.copy();o.parent=None;o.matrix_world=world;o.select_set(True)
    c.view_layer.objects.active=objs[0]
    c.view_layer.update()
    lo,hi=bounds(objs)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.show_region_ui=True;space.region_3d.view_location=(lo+hi)/2;space.region_3d.view_distance=max((hi-lo).length*1.5,.01)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest))

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if len(args)==2:launch(Path(args[0]),Path(args[1]))
    else:register()
