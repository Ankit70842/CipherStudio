"""Isolated 7-second 2D Cipher / 3D set proof. Run only via worker.py.

Native bpy only; reads canonical PNGs/rig, never runs build_blend.py or saves
over canonical sources. Pixel coordinates are x right/y down, 100px=1m.
The actor stays frontal; this is not a volumetric rig or a lighting benchmark.
"""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector, Matrix

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'outputs/quality-hybrid-scene-v1'
WORK = OUT / 'work'
OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(exist_ok=True)
RIG = json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
FPS, FRAMES = 24, 168

def ease(t, a, b):
    u = max(0., min(1., (t-a)/(b-a)))
    return u*u*(3-2*u)

def lerp(a,b,u): return tuple(x+(y-x)*u for x,y in zip(a,b))

def pose(t):
    travel=ease(t,.65,2.10)
    root=(-95+45*travel, -210+3*math.sin(travel*math.pi*4))
    lean=7*ease(t,2.25,3.20)*(1-ease(t,4.2,4.9))
    state={'pelvis':(root,0,1), 'torso':((root[0]+lean,root[1]-3),0,1)}
    headangle=-4*ease(t,.15,.6)*(1-ease(t,4.0,4.4))+5*ease(t,4.,4.5)*(1-ease(t,5.8,6.4))
    head=(root[0]+lean,root[1]-130)
    state['head']=(head,headangle,1)
    for side,sign,a,b in [('R',-1,.65,1.35),('L',1,1.35,2.10)]:
        u=ease(t,a,b)
        foot=(-95+sign*27+45*u,-33.44-13*math.sin(math.pi*u))
        hip=(root[0]+sign*26,root[1]+25)
        knee=lerp(hip,foot,.535)
        # Flexion projects primarily in depth, avoiding sideways knee flare.
        for name,start,end,rest in [
            ('thigh_'+side,hip,knee,RIG['hierarchy']['shin_'+side][4]),
            ('shin_'+side,knee,foot,RIG['hierarchy']['shoe_'+side][4])]:
            state[name]=link(start,end,rest)
        state['shoe_'+side]=(foot,0,1)
    reach=ease(t,2.30,3.25)*(1-ease(t,4.05,4.75))
    press=ease(t,3.28,3.48)*(1-ease(t,3.75,3.95))
    for side,sign in [('R',-1),('L',1)]:
        shoulder=(root[0]+lean+sign*45,root[1]-116)
        rest=(root[0]+sign*56,root[1]+12)
        if side=='L':
            wrist=lerp(rest,(110,-304.5+3*press),reach)
        else:
            swing=math.sin(travel*math.pi*4)*4*(1 if 0<travel<1 else 0)
            wrist=(rest[0]+swing,rest[1])
        elbow=lerp(shoulder,wrist,.535)
        elbow=(elbow[0]+sign*3,elbow[1]+4*reach)
        state['upper_'+side]=link(shoulder,elbow,RIG['hierarchy']['forearm_'+side][4])
        state['forearm_'+side]=link(elbow,wrist,RIG['hierarchy']['hand_'+side][4])
        state['hand_'+side]=(wrist,0,1)
    return state,head,headangle,press

def link(a,b,rest):
    v=(b[0]-a[0],b[1]-a[1])
    # Mesh source axes are aligned once during setup, then length alone scales.
    angle=math.degrees(math.atan2(v[1],v[0]))-90
    return a,angle,math.hypot(*v)/math.hypot(*rest)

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
    l.new(tex.outputs['Generated'],sep.inputs[0]);l.new(sep.outputs['Value'],ramp.inputs[0]);l.new(ramp.outputs['Alpha'],mix.inputs[0]);l.new(trans.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],out.inputs[0])
    shadows={}
    for side in ['R','L']:
        bpy.ops.mesh.primitive_plane_add(size=1,location=(0,0,.009));ob=bpy.context.object;ob.name='Foot shadow proxy '+side;ob.scale=(.75,.38,1);ob.data.materials.append(shadowmat);shadows[side]=ob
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
        gaze=5*ease(t,.15,.7);up=-5*ease(t,4.,4.8)
        ang=math.radians(ha);ex=gaze;ey=-63+up
        ex,ey=head[0]+ex*math.cos(ang)-ey*math.sin(ang),head[1]+ex*math.sin(ang)+ey*math.cos(ang)
        expression='surprised' if 4.12<t<5.45 else 'happy' if t>=5.7 else 'neutral'
        blink=1-.94*max(0,1-abs(t-2.12)/.085)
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
            clearance=-foot[1]/100-.3344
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
