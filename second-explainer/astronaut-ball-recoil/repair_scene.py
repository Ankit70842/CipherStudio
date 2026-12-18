"""One authorized seven-second astronaut hybrid scene; isolated native bpy."""
import bpy,math,json,random,sys
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from helpers import art,box,material,area
from motion import pose,ease,rotate,FRAMES,FPS
OUT=HERE/'outputs/v2';WORK=HERE/'work/v2'
timing=json.loads((WORK/'timing.json').read_text());release=1.23
FRAMES=round(timing['duration']*FPS)
rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT';s.eevee.taa_render_samples=24
s.render.resolution_x=540;s.render.resolution_y=960;s.render.resolution_percentage=100
s.render.fps=FPS;s.frame_start=1;s.frame_end=FRAMES;s.render.image_settings.file_format='PNG'
s.world.color=(.006,.009,.018);s.view_settings.view_transform='Standard'
slate=material('Original spacecraft structure',(.16,.23,.29),metal=.35)
cream=material('Spacecraft thermal panels',(.48,.55,.57),metal=.15)
cyan=material('Quiet reference lights',(.09,.48,.56),emission=.6)
array=material('Original solar panel blue',(.025,.08,.16),metal=.3)
amber=material('Readable demonstration ball',(.94,.39,.075),rough=.38)
box('Station side panel',(-3,1.9,2.5),(1.8,.6,7),slate)
for z in [.4,1.8,3.2,4.6]:
    box('Original hull panel',(-2.85,1.55,z),(1.35,.08,1.1),cream)
box('Fixed station reference rail',(-1.85,1.45,2.7),(.055,.16,6.7),cyan,.015)
for z in [1,2,3,4,5]:box('Rail joint',(-1.85,1.4,z),(.22,.12,.065),cream,.01)
for z in [2,4.1]:
    box('Solar array',(3.7,4,z),(3.5,.13,1.9),array,.02)
    for x in [2.1,2.8,3.5,4.2,4.9,5.4]:box('Solar array cell seam',(x,3.92,z),(.025,.02,1.8),cream,.003)
box('Array support',(3.7,4,3.1),(.12,.20,4.3),slate)
planet=material('Original blue horizon',(.025,.10,.19),emission=.14)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=8,location=(1,18,-8))
bpy.context.object.name='Original distant planet shape';bpy.context.object.data.materials.append(planet);bpy.ops.object.shade_smooth()
star=material('Quiet stars',(.65,.77,.85),emission=.8);rng=random.Random(29)
for i in range(55):
    box('Distant star',(rng.uniform(-12,12),rng.uniform(19,22),rng.uniform(-3,14)),(.015,.015,.015),star,0)
objects={}
order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
for i,name in enumerate(order):
    _,w,h,anchor,_=rig['hierarchy'][name];ob=art(name,w,h,anchor,name+'.png',-.001*i);objects[name]=ob
    child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
    if child:
        rest=rig['hierarchy'][child+'_'+name.split('_')[1]][4]
        ob.data.transform(Matrix.Rotation(math.pi/2-math.atan2(rest[1],rest[0]),4,'Y'))
    if name!='head':
        # Source texture/alpha are untouched. Tonal mapping keeps source outlines
        # while replacing ordinary clothes with a simple cream space costume.
        mat=ob.data.materials[0];n=mat.node_tree.nodes;l=mat.node_tree.links
        tex=next(x for x in n if x.type=='TEX_IMAGE');em=next(x for x in n if x.type=='EMISSION')
        bw=n.new('ShaderNodeRGBToBW');ramp=n.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position=.008;ramp.color_ramp.elements[0].color=(.018,.028,.04,1)
        ramp.color_ramp.elements[1].position=.034;ramp.color_ramp.elements[1].color=(.70,.75,.73,1)
        l.new(tex.outputs['Color'],bw.inputs[0]);l.new(bw.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],em.inputs['Color'])
eyes={name:art('eyes_'+name,92,28,(.5,.5),'eyes_'+name+'.png',-.03) for name in ['neutral','surprised','happy']}
backpack=box('Simple suit backpack',(0,.28,2.65),(1.12,.50,1.45),cream)
panel=box('Suit chest panel',(0,-.08,2.95),(.46,.035,.30),slate,.025)
indicator=box('Suit cyan detail',(0,-.11,2.97),(.25,.025,.04),cyan,.008)
collar=box('Helmet collar',(0,-.015,3.39),(.93,.17,.15),cream,.05)
bpy.ops.mesh.primitive_torus_add(major_radius=1.08,minor_radius=.024,major_segments=64,minor_segments=8,rotation=(math.pi/2,0,0))
rim=bpy.context.object;rim.name='Transparent helmet rim';rim.data.materials.append(cream)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=1.065)
glass=bpy.context.object;glass.name='Clear helmet shell';glass.scale.y=.43
mat=bpy.data.materials.new('Quiet transparent helmet');mat.use_nodes=True;mat.surface_render_method='BLENDED'
n=mat.node_tree.nodes;n.clear();l=mat.node_tree.links
tr=n.new('ShaderNodeBsdfTransparent');em=n.new('ShaderNodeEmission');em.inputs[0].default_value=(.25,.58,.65,1)
f=n.new('ShaderNodeFresnel');f.inputs['IOR'].default_value=1.2
alpha=n.new('ShaderNodeMath');alpha.operation='MULTIPLY';alpha.inputs[1].default_value=.13
mix=n.new('ShaderNodeMixShader');output=n.new('ShaderNodeOutputMaterial')
l.new(f.outputs[0],alpha.inputs[0]);l.new(alpha.outputs[0],mix.inputs[0]);l.new(tr.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],output.inputs[0]);glass.data.materials.append(mat)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.30)
ball=bpy.context.object;ball.name='Ball';ball.data.materials.append(amber);bpy.ops.object.shade_smooth()
area('Warm sunlight',(-4,-5,7),1100,(1,.88,.74),4,(0,0,3))
area('Quiet cool fill',(4,-1,5),650,(.48,.76,1),4,(0,0,3))
bpy.ops.object.camera_add(location=(0,-16,5.4));cam=bpy.context.object;s.camera=cam
cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=32
cam.rotation_euler=(Vector((.35,0,2.65))-cam.location).to_track_quat('-Z','Y').to_euler()
force_arrows=[]
force_mat=material('Equal contact force cues',(.13,.65,.72),emission=.8)
for sign in [-1,1]:
    mesh=bpy.data.meshes.new('force arrow mesh')
    # Equal-length graphic arrows in the character plane, opposite directions.
    verts=[(sign*x,0,z) for x,z in [(0,-.025),(.30,-.025),(.30,-.08),(.43,0),(.30,.08),(.30,.025),(0,.025)]]
    mesh.from_pydata(verts,[],[tuple(range(7))]);mesh.update()
    ob=bpy.data.objects.new('Opposite contact force',mesh);s.collection.objects.link(ob);ob.data.materials.append(force_mat);force_arrows.append(ob)

for frame in range(1,FRAMES+1):
    global_t=(frame-1)/FPS
    shot=next(x for x in timing['shots'] if x['start']<=global_t<x['end'])
    local=global_t-shot['start'];u=local/(shot['end']-shot['start']);mode=shot['id']
    if mode=='hook':t=0
    elif mode=='outcome':t=.45+local
    elif mode=='contact':t=release-.60+.48*u
    elif mode=='forces':t=release-.32+.20*u
    elif mode=='mass':t=release+.6+2.8*u
    elif mode=='release':
        cue=min(shot['end']-shot['start']-.2,max(.2,timing['release_detail_cue']))
        t=release-.35+.35*local/cue if local<=cue else release+.7*(local-cue)
    elif mode=='coast':t=release+1.6+1.1*u
    else:t=release+2.7+(6.8-release-2.7)*u
    state,head,ha,d=pose(t,rig,release)
    for name,(xy,angle,scale) in state.items():
        ob=objects[name];ob.location=(xy[0]/100,0,-xy[1]/100);ob.rotation_euler.y=math.radians(angle);ob.scale=(1,1,scale)
        for path in ('location','rotation_euler','scale'):ob.keyframe_insert(data_path=path,frame=frame)
    gaze=5*ease(t,.15,.6);up=-3*ease(t,release+.1,release+.6)
    offset=rotate((gaze,-63+up),ha);ex,ey=head[0]+offset[0],head[1]+offset[1]
    expression='surprised' if release+.12<t<release+.9 else 'happy' if t>release+1.65 else 'neutral'
    for name,ob in eyes.items():
        ob.location=(ex/100,0,-ey/100);ob.rotation_euler.y=math.radians(ha);ob.hide_render=name!=expression
        for path in ('location','rotation_euler','hide_render'):ob.keyframe_insert(data_path=path,frame=frame)
    cx,cy=rotate((0,-76.12),ha);helmet=( (head[0]+cx)/100,-.015,-(head[1]+cy)/100 )
    for ob in (rim,glass):
        ob.location=helmet;ob.keyframe_insert(data_path='location',frame=frame)
    for ob in (backpack,panel,indicator,collar):
        ob.location.x=d['actor_x'];ob.keyframe_insert(data_path='location',frame=frame)
    ball.location=(d['ball_x'],0,2.8);ball.keyframe_insert(data_path='location',frame=frame)
    # One motivated clean cut after release reveals the paths, no card orbit.
    close=mode in ('contact','forces','release')
    wide=mode in ('mass','coast','finish') or (mode=='outcome' and t>=release+.42)
    cam.data.lens=66 if close else 43 if wide else 58
    cam.location=(-.15 if close else .10 if wide else 0,-16,5.4)
    target=Vector((.05 if close else .35,0,2.85 if close else 2.65))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.keyframe_insert(data_path='rotation_euler',frame=frame)
    for arrow,sign in zip(force_arrows,[-1,1]):
        arrow.hide_render=not(close and d['contact'] and d['contact_force']>0)
        arrow.location=(d['ball_x']+sign*.42,-.38,2.45)
        arrow.keyframe_insert(data_path='hide_render',frame=frame);arrow.keyframe_insert(data_path='location',frame=frame)
    cam.keyframe_insert(data_path='location',frame=frame);cam.data.keyframe_insert(data_path='lens',frame=frame)
s.frame_set(round(timing['shots'][2]['start']*FPS)+1)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'astronaut-full-v2.blend'))
if '--still' in sys.argv:
    s.render.filepath=str(OUT/'composition.png');bpy.ops.render.render(write_still=True)
else:
    for shot in timing['shots']:
        if shot['id'] not in ('contact','forces','release'):continue
        s.frame_start=math.ceil(shot['start']*FPS)+1;s.frame_end=math.ceil(shot['end']*FPS)
        s.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True)
