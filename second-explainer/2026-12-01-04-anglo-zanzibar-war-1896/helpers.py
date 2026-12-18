"""Native Blender helpers copied from the accepted isolated v1; no production imports. INR0."""
import bpy,math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]

def material(name,color,metal=0,rough=.6,emission=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emission
    return m

def box(name,location,size,mat,bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location);ob=bpy.context.object;ob.name=name
    ob.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(mat)
    if bevel:
        mod=ob.modifiers.new('Soft manufactured edges','BEVEL');mod.width=bevel;mod.segments=2
        ob.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
    return ob

def art(name,w,h,anchor,file,depth):
    ax,ay=anchor;w/=100;h/=100
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([(-ax*w,depth,ay*h),((1-ax)*w,depth,ay*h),
                     ((1-ax)*w,depth,-(1-ay)*h),(-ax*w,depth,-(1-ay)*h)],[],[(0,1,2,3)])
    mesh.update();uv=mesh.uv_layers.new(name='UVMap')
    for i,xy in enumerate([(0,1),(1,1),(1,0),(0,0)]): uv.data[i].uv=xy
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
    m=bpy.data.materials.new(name);m.use_nodes=True
    m.surface_render_method='BLENDED'
    n=m.node_tree.nodes;n.clear();l=m.node_tree.links
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(ROOT/'approved-v3/assets/parts'/file),check_existing=True);tex.image.pack()
    em=n.new('ShaderNodeEmission');em.inputs['Strength'].default_value=.85
    tr=n.new('ShaderNodeBsdfTransparent');mix=n.new('ShaderNodeMixShader');output=n.new('ShaderNodeOutputMaterial')
    l.new(tex.outputs['Color'],em.inputs['Color']);l.new(tex.outputs['Alpha'],mix.inputs[0])
    l.new(tr.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],output.inputs['Surface'])
    ob.data.materials.append(m);return ob

def area(name,location,energy,color,size,target):
    bpy.ops.object.light_add(type='AREA',location=location);ob=bpy.context.object;ob.name=name
    ob.data.energy=energy;ob.data.color=color;ob.data.shape='DISK';ob.data.size=size
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()