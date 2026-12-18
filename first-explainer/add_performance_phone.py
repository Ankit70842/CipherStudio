"""Add the carried prop to the accepted native rig after build_edit.py."""
from pathlib import Path
import bpy,json,os
from mathutils import Matrix

ROOT=Path(__file__).resolve().parent;WORK=Path(os.environ['CIPHER_WORK_DIR']);OUT=Path(os.environ['CIPHER_OUTPUT_DIR'])
rig=bpy.data.scenes['Cipher v3 - editable rig animation']
hand=rig.objects['hand_L_pivot']
w,h=.34,.68;depth=-.0125
mesh=bpy.data.meshes.new('Phone prop mesh')
mesh.from_pydata([(-w/2,depth,h/2),(w/2,depth,h/2),(w/2,depth,-h/2),(-w/2,depth,-h/2)],[],[(0,1,2,3)])
uv=mesh.uv_layers.new(name='UVMap')
for i,pt in enumerate([(0,1),(1,1),(1,0),(0,0)]):uv.data[i].uv=pt
phone=bpy.data.objects.new('Phone - attached to grasp',mesh);rig.collection.objects.link(phone);phone.parent=hand
material=bpy.data.materials.new('Phone screen and casing');material.use_nodes=True
nodes=material.node_tree.nodes;nodes.clear();links=material.node_tree.links
texture=nodes.new('ShaderNodeTexImage');texture.image=bpy.data.images.load(str(WORK/'phone-prop.png'));texture.image.pack()
emission=nodes.new('ShaderNodeEmission');transparent=nodes.new('ShaderNodeBsdfTransparent')
mix=nodes.new('ShaderNodeMixShader');output=nodes.new('ShaderNodeOutputMaterial')
links.new(texture.outputs['Color'],emission.inputs['Color']);links.new(texture.outputs['Alpha'],mix.inputs[0])
links.new(transparent.outputs[0],mix.inputs[1]);links.new(emission.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface'])
phone.data.materials.append(material)
actors=json.loads((WORK/'rig-motion.json').read_text());props=json.loads((WORK/'prop-motion.json').read_text())
for actor,prop in zip(actors,props):
    # Before grasp, local compensation holds the prop still on the table.
    # After grasp, this local matrix stays constant: the phone rides the hand.
    a=Matrix(actor['world']['hand_L']).inverted()@Matrix(prop['world'])
    phone.matrix_basis=Matrix(((a[0][0],0,-a[0][1],a[0][2]/100),(0,1,0,0),
                              (-a[1][0],0,a[1][1],-a[1][2]/100),(0,0,0,1)))
    for path in ('location','rotation_euler','scale'):phone.keyframe_insert(data_path=path,frame=actor['frame'])
phone['grasp_seconds']=1.8;phone['release']='Remains held at end of excerpt'
phone['source']='Existing relaxed-hand artwork; code-native phone prop. No character repainting.'
depth_file=WORK/'foreground-depths.json'
if depth_file.exists():
    for sample in json.loads(depth_file.read_text()):
        for name,offset in sample['parts'].items():
            art=rig.objects[name];art.location.y=offset
            art.keyframe_insert(data_path='location',frame=sample['frame'])
rig.frame_set(1)
bpy.context.scene['review_status']=os.environ.get('CIPHER_REVIEW_LABEL','Silent performance excerpt; actual rendered-motion review pending')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/os.environ['CIPHER_BLEND_NAME']))
print('Added independently editable phone parented to corrected v3 wrist hierarchy.')
