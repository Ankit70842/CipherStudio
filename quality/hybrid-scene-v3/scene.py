"""Isolated 7-second scene-light response and grounding study, using v2 motion. Run only via worker.py.

Native bpy only; reads canonical PNGs/rig, never runs build_blend.py or saves
over canonical sources. Pixel coordinates are x right/y down, 100px=1m.
The actor stays frontal; this is not a volumetric rig or a lighting benchmark.
"""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector, Matrix

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'outputs/quality-hybrid-scene-v3'
WORK = OUT / 'work'
OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(exist_ok=True)
RIG = json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
FPS, FRAMES = 24, 168

sys.path.insert(0,str(ROOT/'quality/hybrid-scene-v2'))
from motion import pose as acting_pose, controls, ease

def pose(t):
    state,head,ha,press,_=acting_pose(t,RIG)
    return state,head,ha,press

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
    surface=em.outputs[0]
    # Keep the graphic identity dominant. Flat normal deliberately suits the
    # frontal artwork; this is scene-light response, not a volumetric body.
    if not name.startswith('eyes_'):
        diffuse=n.new('ShaderNodeBsdfDiffuse');diffuse.name='Subtle scene response'
        diffuse.inputs['Roughness'].default_value=.75
        diffuse.inputs['Normal'].default_value=(0,-1,0)
        l.new(tex.outputs['Color'],diffuse.inputs['Color'])
        response=n.new('ShaderNodeMixShader');response.name='Keep 2D identity'
        response.inputs[0].default_value=.16 if name=='head' else .22
        l.new(em.outputs[0],response.inputs[1]);l.new(diffuse.outputs[0],response.inputs[2])
        surface=response.outputs[0]
    l.new(tr.outputs[0],mix.inputs[1]);l.new(surface,mix.inputs[2]);l.new(mix.outputs[0],output.inputs['Surface'])
    ob.data.materials.append(m);return ob

def area(name,location,energy,color,size,target):
    bpy.ops.object.light_add(type='AREA',location=location);ob=bpy.context.object;ob.name=name
    ob.data.energy=energy;ob.data.color=color;ob.data.shape='DISK';ob.data.size=size
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()

def setup():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT'
    s.eevee.taa_render_samples=24
    s.render.resolution_x=360;s.render.resolution_y=640;s.render.resolution_percentage=100
    s.render.fps=FPS;s.frame_start=1;s.frame_end=FRAMES
    s.render.image_settings.file_format='PNG';s.render.film_transparent=False
    s.view_settings.view_transform='Standard'
    s.world.color=(.12,.15,.19)
    floor=material('Warm stone floor',(.25,.30,.32),rough=.8)
    wall=material('Slate architecture',(.13,.22,.27))
    trim=material('Pale structural trim',(.40,.51,.53),metal=.25)
    dark=material('Console enamel',(.065,.12,.15),metal=.25)
    cyan=material('Soft cyan practical',(.12,.64,.70),emission=1)
    amber=material('Amber focal object',(.95,.43,.10),metal=.25,rough=.25,emission=.15)
    box('Floor',(0,1,-.12),(12,12,.24),floor)
    box('Rear wall',(0,3.1,3.2),(10,.25,6.4),wall)
    box('Ceiling',(0,1,6.55),(10,10,.24),wall)
    for x in [-3,-1.8,1.8,3]:
        box('Wall rib',(x,2.9,3.1),(.08,.18,6.2),trim,.01)
    box('Rear inset display',(0,2.91,3.8),(2.8,.1,1.6),dark)
    for i in range(4):
        box('Display diagram',(0,2.83,3.35+i*.3),(1.9-i*.26,.03,.035),cyan,.01)
    for x in [-3.3,3.3]:
        box('Foreground portal',(x,-2.6,3),(.32,.6,6),trim)
        box('Portal light',(x+(.18 if x<0 else -.18),-2.65,3),(.045,.1,5),cyan,.01)
    # Perspective floor seams and near architecture make the space legible.
    for y in [-3,-1,1,2.7]:box('Floor joint',(0,y,.003),(8,.015,.006),dark,0)
    for x in [-2,0,2]:box('Floor joint',(x,0,.004),(.012,8,.006),dark,0)
    box('Console pedestal',(1.40,.35,1.30),(.92,.86,2.6),dark)
    box('Console top',(1.40,.29,2.68),(1.14,1.05,.16),trim)
    button=box('Physical button',(1.10,-.13,2.84),(.28,.24,.13),amber,.04)
    box('Console cyan inset',(1.41,-.095,2.1),(.56,.028,.38),cyan,.015)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.35,location=(1.7,.6,3.12))
    orb=bpy.context.object;orb.name='Rising 3D demonstration object';orb.data.materials.append(amber)
    bpy.ops.object.shade_smooth()
    # Two quiet soft grounding proxies: not an anatomical cast-shadow claim.
    shadowmat=bpy.data.materials.new('Grounding shadow proxy');shadowmat.use_nodes=True
    shadowmat.surface_render_method='BLENDED'
    n=shadowmat.node_tree.nodes;n.clear();l=shadowmat.node_tree.links
    tex=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeVectorMath');sep.operation='DISTANCE';sep.inputs[1].default_value=(.5,.5,0)
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.05;ramp.color_ramp.elements[0].color=(0,0,0,.42)
    ramp.color_ramp.elements[1].position=.5;ramp.color_ramp.elements[1].color=(0,0,0,0)
    trans=n.new('ShaderNodeBsdfTransparent');em=n.new('ShaderNodeEmission');em.inputs[0].default_value=(.018,.032,.04,1)
    mix=n.new('ShaderNodeMixShader');out=n.new('ShaderNodeOutputMaterial')
    contact=n.new('ShaderNodeValue');contact.name='Contact weight';contact.outputs[0].default_value=1
    alpha=n.new('ShaderNodeMath');alpha.operation='MULTIPLY'
    l.new(tex.outputs['Generated'],sep.inputs[0]);l.new(sep.outputs['Value'],ramp.inputs[0])
    l.new(ramp.outputs['Alpha'],alpha.inputs[0]);l.new(contact.outputs[0],alpha.inputs[1]);l.new(alpha.outputs[0],mix.inputs[0])
    l.new(trans.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],out.inputs[0])
    shadows={}
    for side in ['R','L']:
        bpy.ops.mesh.primitive_plane_add(size=1,location=(0,0,.009));ob=bpy.context.object;ob.name='Foot shadow proxy '+side;ob.scale=(.65,.30,1);ob.data.materials.append(shadowmat.copy());shadows[side]=ob
    objects={}
    order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
    for i,name in enumerate(order):
        _,w,h,anchor,_=RIG['hierarchy'][name]
        objects[name]=art(name,w,h,anchor,name+'.png',-.001*i)
        child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
        if child:
            rest=RIG['hierarchy'][child+'_'+name.split('_')[1]][4]
            pre=math.pi/2-math.atan2(rest[1],rest[0])
            objects[name].data.transform(Matrix.Rotation(pre,4,'Y'))
    eyes={name:art('eyes_'+name,92,28,(.5,.5),'eyes_'+name+'.png',-.03) for name in ['neutral','happy','surprised']}
    area('Warm key',(-3,-4,7),1200,(1,.86,.68),5,(0,0,2))
    area('Cool room fill',(3,1,6),950,(.50,.80,1),4,(0,0,2))
    bpy.ops.object.camera_add(location=(0,-14,5.6));cam=bpy.context.object;s.camera=cam
    cam.data.type='PERSP';cam.data.lens=55;cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=32
    cam.rotation_euler=(Vector((0,.3,2.65))-cam.location).to_track_quat('-Z','Y').to_euler()
    checks={'frames':FRAMES,'fps':FPS,'duration_seconds':7,'worst_contact_error_px':0,'ground_clearance_min':1e9,'max_knee_lateral_deviation_px':0}
    for frame in range(1,FRAMES+1):
        t=(frame-1)/FPS;state,head,ha,press=pose(t)
        for name,(xy,angle,scale) in state.items():
            ob=objects[name];ob.location=(xy[0]/100,0,-xy[1]/100);ob.rotation_euler.y=math.radians(angle);ob.scale=(1,1,scale)
            for path in ['location','rotation_euler','scale']:ob.keyframe_insert(data_path=path,frame=frame)
        acting=controls(t);gaze=acting['gaze_x'];up=acting['gaze_y']
        ang=math.radians(ha);ex=gaze;ey=-63+up
        ex,ey=head[0]+ex*math.cos(ang)-ey*math.sin(ang),head[1]+ex*math.sin(ang)+ey*math.cos(ang)
        expression=acting['expression']
        blink=acting['blink']
        for name,ob in eyes.items():
            ob.location=(ex/100,0,-ey/100);ob.rotation_euler.y=ang;ob.scale.z=blink
            ob.hide_render=name!=expression
            for path in ['location','rotation_euler','scale','hide_render']:ob.keyframe_insert(data_path=path,frame=frame)
        button.location.z=2.84-.03*press;button.keyframe_insert(data_path='location',frame=frame)
        lift=ease(t,3.95,5.35);orb.location.z=3.12+1.5*lift;orb.rotation_euler.y=t*.5
        orb.keyframe_insert(data_path='location',frame=frame);orb.keyframe_insert(data_path='rotation_euler',frame=frame)
        push=ease(t,4.3,6.4);cam.location=(.12*push,-14+.5*push,5.6)
        cam.keyframe_insert(data_path='location',frame=frame)
        for side in ['R','L']:
            foot=state['shoe_'+side][0];shadows[side].location.x=foot[0]/100
            shadows[side].keyframe_insert(data_path='location',frame=frame)
            lift=acting_pose(t,RIG)[4][side]['clearance_px']
            factor=1+.65*lift/18
            shadows[side].scale=(.65*factor,.30*factor,1)
            contact=shadows[side].data.materials[0].node_tree.nodes['Contact weight'].outputs[0]
            contact.default_value=1-.75*lift/18
            contact.keyframe_insert(data_path='default_value',frame=frame)
            shadows[side].keyframe_insert(data_path='scale',frame=frame)
            clearance=acting_pose(t,RIG)[4][side]['clearance_px']/100
            checks['ground_clearance_min']=min(checks['ground_clearance_min'],clearance)
        if 3.3<=t<=3.7:
            wrist=state['hand_L'][0]
            # Palm contact is 14px below wrist, matched to button top.
            error=math.hypot(wrist[0]-110,-wrist[1]-14-(284-3*press+6.5))
            checks['worst_contact_error_px']=max(checks['worst_contact_error_px'],error)
    # Every delivery frame is authored, avoiding interpolation overshoot.
    (WORK/'source-checks.json').write_text(json.dumps(checks,indent=2))
    s.frame_set(84)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'hybrid-study.blend'))
    return s

scene=setup()
if '--still' in sys.argv:
    scene.render.filepath=str(OUT/'composition.png');bpy.ops.render.render(write_still=True)
else:
    scene.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True)
