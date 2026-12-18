"""Create a native editable Blender cutout scene; no rendering or downloads."""
import bpy, json, math
from pathlib import Path
from mathutils import Matrix
ROOT=Path(__file__).resolve().parent
data=json.loads((ROOT/'assets'/'rig.json').read_text())
animation=json.loads((ROOT/'assets'/'animation.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.render.fps=24;scene.frame_start=1;scene.frame_end=120
scene.render.resolution_x=540;scene.render.resolution_y=960;scene.render.resolution_percentage=100
scene.render.engine='BLENDER_EEVEE_NEXT';scene.render.film_transparent=True
bones={}
for name in ['root',*data['hierarchy'],'eyes']:
    ob=bpy.data.objects.new(name+'_pivot',None);scene.collection.objects.link(ob);ob.empty_display_size=.06;bones[name]=ob
for name,spec in data['hierarchy'].items():bones[name].parent=bones[spec[0]]
bones['eyes'].parent=bones['head']

def plane(name,w,h,anchor,file,bone,depth):
    x,y=anchor;w/=100;h/=100
    verts=[(-x*w,depth,y*h),((1-x)*w,depth,y*h),((1-x)*w,depth,-(1-y)*h),(-x*w,depth,-(1-y)*h)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    uv=mesh.uv_layers.new(name='UVMap')
    for i,pt in enumerate([(0,1),(1,1),(1,0),(0,0)]):uv.data[i].uv=pt
    ob=bpy.data.objects.new(name,mesh);scene.collection.objects.link(ob);ob.parent=bones[bone]
    mat=bpy.data.materials.new(name);mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear()
    tex=nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(ROOT/'assets'/'parts'/file),check_existing=True);tex.image.pack()
    emission=nodes.new('ShaderNodeEmission');transparent=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader');out=nodes.new('ShaderNodeOutputMaterial')
    opacity=nodes.new('ShaderNodeValue');opacity.name='Pose opacity';opacity.outputs[0].default_value=1.0
    multiply=nodes.new('ShaderNodeMath');multiply.operation='MULTIPLY'
    links=mat.node_tree.links;links.new(tex.outputs['Color'],emission.inputs['Color']);links.new(tex.outputs['Alpha'],multiply.inputs[0]);links.new(opacity.outputs[0],multiply.inputs[1]);links.new(multiply.outputs[0],mix.inputs[0]);links.new(transparent.outputs[0],mix.inputs[1]);links.new(emission.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],out.inputs['Surface'])
    ob.data.materials.append(mat);return ob

parts={}
for i,name in enumerate(data['draw_order']):
    if name=='eyes':continue
    _,w,h,anchor,_=data['hierarchy'][name]
    parts[name]=plane(name+'_art',w,h,anchor,name+'.png',name,-i*.001)
eyes={name:plane('eyes_'+name,92,28,(.5,.5),'eyes_'+name+'.png','eyes',-.021) for name in ['neutral','happy','surprised']}
point_spec=data['pointing_hand'];point=plane('pointing_hand',*point_spec['size'],point_spec['anchor'],'hand_point.png','hand_L',-.014);point.rotation_euler.y=math.radians(point_spec['rotation'])

for sample in animation:
    frame=sample['frame'];world=sample['world'];t=(frame-1)/24
    for name,ob in bones.items():
        a=Matrix(world[name]);parent=ob.parent
        if parent:
            parent_name=parent.name.removesuffix('_pivot');a=Matrix(world[parent_name]).inverted()@a
        ob.location=(a[0][2]/100,0,-a[1][2]/100);ob.rotation_euler.y=math.atan2(a[1][0],a[0][0])
        ob.keyframe_insert(data_path='location',frame=frame);ob.keyframe_insert(data_path='rotation_euler',frame=frame)
    bones['eyes'].scale.z=sample['blink'];bones['eyes'].keyframe_insert(data_path='scale',frame=frame)
    expression='surprised' if .8<t<1.22 else 'happy' if 2.4<t<3.15 else 'neutral'
    for name,ob in eyes.items():
        ob.hide_render=name!=expression;ob.hide_viewport=name!=expression
        ob.keyframe_insert(data_path='hide_render',frame=frame);ob.keyframe_insert(data_path='hide_viewport',frame=frame)
    weight=sample['hand_point_weight']
    for ob,alpha in [(point,weight),(parts['hand_L'],1-weight)]:
        output=ob.data.materials[0].node_tree.nodes['Pose opacity'].outputs[0]
        output.default_value=alpha;output.keyframe_insert(data_path='default_value',frame=frame)

bpy.ops.object.camera_add(location=(2.7,-15,-4.8),rotation=(math.pi/2,0,0));camera=bpy.context.object;camera.data.type='ORTHO';camera.data.ortho_scale=9.6;scene.camera=camera
scene.world.color=(.6,.6,.6);scene.frame_set(57)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.shading.type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets'/'cipher-rig.blend'))
print('Saved editable parented cutout rig, packed textures and 120-frame animation.')
