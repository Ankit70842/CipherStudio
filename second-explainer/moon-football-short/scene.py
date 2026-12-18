"""Original 2D-Cipher / native 3D lunar football short. Codex scene direction.
Existing frontal rig axis convention; no canonical asset mutation.
"""
import bpy,json,math,sys,random
from pathlib import Path
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent
sys.path.insert(0,str(HERE))
from helpers import art,box,material,area
from motion import *
WORK=HERE/'work/v1';OUT=HERE/'outputs/v1'
plan_path=Path(sys.argv[sys.argv.index('--plan')+1]) if '--plan' in sys.argv else WORK/'timing.json'
plan=json.loads(plan_path.read_text());rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
FRAMES=round(plan['duration']*FPS);checks=numeric_review(rig)
if checks['result']!='ok':raise ValueError(checks)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT';s.eevee.taa_render_samples=24
s.render.resolution_x=540;s.render.resolution_y=960;s.render.resolution_percentage=100
s.render.fps=FPS;s.frame_start=1;s.frame_end=FRAMES;s.render.image_settings.file_format='PNG'
s.view_settings.view_transform='Standard';s.world.color=(.006,.009,.018)
ground=material('Gray lunar regolith',(.25,.27,.28));rock=material('Crater rims',(.16,.18,.20))
line=material('Pitch markings',(.57,.61,.59));white=material('Goal paint',(.65,.70,.68),metal=.18)
netmat=material('Quiet net',(.26,.32,.35));amber=material('Moon ball',(.95,.55,.09),rough=.48)
# Original procedural panel seams make the large prop read as a football.
n=amber.node_tree.nodes;l=amber.node_tree.links;v=n.new('ShaderNodeTexVoronoi');v.feature='DISTANCE_TO_EDGE';v.inputs['Scale'].default_value=5.5
ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.025;ramp.color_ramp.elements[0].color=(.025,.035,.045,1)
ramp.color_ramp.elements[1].position=.045;ramp.color_ramp.elements[1].color=(.95,.76,.38,1)
l.new(v.outputs['Distance'],ramp.inputs[0]);l.new(ramp.outputs[0],n.get('Principled BSDF').inputs['Base Color'])
blue=material('Earth comparison ball',(.12,.63,.86),emission=.1)
box('Regolith',(0,3,-.14),(32,36,.28),ground)
for x in [-3.3,3.3]:box('Pitch sideline',(x,1,.006),(.025,10,.012),line,0)
for y in [-1.7,3.0]:box('Pitch end line',(0,y,.006),(6.6,.025,.012),line,0)
for x,y,r in [(-5,3,.8),(4.7,4,.65),(-3.9,7,1.3),(6,7,1.1)]:
    bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=.09,major_segments=32,minor_segments=8,location=(x,y,.015))
    bpy.context.object.data.materials.append(rock)
rng=random.Random(30)
for i in range(22):
    x,y=rng.uniform(-8,8),rng.uniform(3.4,12)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=rng.uniform(.06,.16),location=(x,y,.04))
    bpy.context.object.scale.z=.6;bpy.context.object.data.materials.append(rock)
# A rear goal establishes the game. The ball/keeper illustration is a side-on
# compressed distance diagram, not a measured goal-mouth trajectory simulation.
for x in [.45,3.35]:box('Goal upright',(x,1.05,1.65),(.07,.07,3.3),white,.02)
box('Goal crossbar',(1.9,1.05,3.3),(2.97,.07,.07),white,.02)
for x in [.45,3.35]:
    box('Goal rear upright',(x,2.0,1.35),(.04,.04,2.7),netmat,.01)
    box('Goal base side',(x,1.55,.025),(.045,1.0,.05),white,.01)
for x in [.45+i*.29 for i in range(11)]:box('Net vertical',(x,2.,1.35),(.012,.012,2.7),netmat,0)
for z in [.3+i*.3 for i in range(9)]:box('Net horizontal',(1.9,2.,z),(2.9,.012,.012),netmat,0)
earthmat=material('Distant Earth blue',(.035,.16,.27),emission=.22)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1.4,location=(-3.8,12,6.7))
bpy.context.object.name='Distant Earth';bpy.context.object.data.materials.append(earthmat);bpy.ops.object.shade_smooth()
area('Lunar key',(-4,-5,9),1300,(1,.91,.78),4,(0,0,2))
area('Quiet fill',(4,-1,6),450,(.47,.68,1),4,(0,0,2))
order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
def create_actor(role):
    objects={};keeper=role=='keeper'
    for i,name in enumerate(order):
        _,w,h,anchor,_=rig['hierarchy'][name];ob=art(role+' '+name,w,h,anchor,name+'.png',-.001*i);objects[name]=ob
        child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
        if child:
            rest=rig['hierarchy'][child+'_'+name.split('_')[1]][4]
            ob.data.transform(Matrix.Rotation(math.pi/2-math.atan2(rest[1],rest[0]),4,'Y'))
        if name!='head':
            # Keep source alpha/tonal contours; head and eyes are unchanged.
            color=(.08,.43,.46) if keeper else (.65,.075,.075)
            if name in ('pelvis','thigh_L','thigh_R'):color=(.035,.22,.12) if not keeper else (.035,.17,.22)
            if name.startswith(('shoe','hand')):color=(.55,.62,.57) if keeper and name.startswith('hand') else (.055,.08,.09)
            mat=ob.data.materials[0];n=mat.node_tree.nodes;l=mat.node_tree.links
            tex=next(x for x in n if x.type=='TEX_IMAGE');em=next(x for x in n if x.type=='EMISSION')
            bw=n.new('ShaderNodeRGBToBW');ramp=n.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position=.008;ramp.color_ramp.elements[0].color=(.012,.018,.025,1)
            ramp.color_ramp.elements[1].position=.034;ramp.color_ramp.elements[1].color=(*color,1)
            l.new(tex.outputs['Color'],bw.inputs[0]);l.new(bw.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],em.inputs['Color'])
    eyes={name:art(role+' eyes '+name,92,28,(.5,.5),'eyes_'+name+'.png',-.035) for name in ('neutral','happy','surprised')}
    bpy.ops.mesh.primitive_torus_add(major_radius=1.08,minor_radius=.022,major_segments=48,minor_segments=8,rotation=(math.pi/2,0,0))
    rim=bpy.context.object;rim.name=role+' life-support helmet rim';rim.data.materials.append(white)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1.065)
    glass=bpy.context.object;glass.name=role+' transparent helmet';glass.scale.y=.43
    mat=bpy.data.materials.new(role+' transparent helmet');mat.use_nodes=True;mat.surface_render_method='BLENDED'
    n=mat.node_tree.nodes;n.clear();l=mat.node_tree.links
    tr=n.new('ShaderNodeBsdfTransparent');em=n.new('ShaderNodeEmission');em.inputs[0].default_value=(.25,.58,.65,1)
    f=n.new('ShaderNodeFresnel');f.inputs['IOR'].default_value=1.2
    alpha=n.new('ShaderNodeMath');alpha.operation='MULTIPLY';alpha.inputs[1].default_value=.10
    mix=n.new('ShaderNodeMixShader');out=n.new('ShaderNodeOutputMaterial')
    l.new(f.outputs[0],alpha.inputs[0]);l.new(alpha.outputs[0],mix.inputs[0]);l.new(tr.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],out.inputs[0]);glass.data.materials.append(mat)
    pack=box(role+' imaginary support pack',(0,.25,2.5),(.85,.38,1.25),white)
    collar=box(role+' helmet collar',(0,-.015,3.4),(.85,.18,.12),white)
    return {'parts':objects,'eyes':eyes,'rim':rim,'glass':glass,'pack':pack,'collar':collar}
actors={role:create_actor(role) for role in ('kicker','keeper')}
def sphere(name,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=BALL_RADIUS)
    ob=bpy.context.object;ob.name=name;ob.data.materials.append(mat);bpy.ops.object.shade_smooth();return ob
ball=sphere('Moon football',amber);earthball=sphere('Matched Earth comparison',blue)
def label(text,location,color):
    bpy.ops.object.text_add(location=location,rotation=(math.pi/2,0,0));ob=bpy.context.object
    ob.data.body=text;ob.data.size=.20;ob.data.align_x='CENTER';ob.data.materials.append(color);return ob
labels=[label('EARTH',(-.1,-.15,.85),blue),label('MOON',(.7,-.15,3.75),amber)]
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=32
frame_states=[]
def key(ob,paths,frame):
    for path in paths:ob.keyframe_insert(data_path=path,frame=frame)
for frame in range(1,FRAMES+1):
    gt=(frame-1)/FPS;shot=next(x for x in plan['shots'] if x['start']<=gt<x['end']);mode=shot['id'];t=action_clock(shot,gt-shot['start'])
    close=mode in ('jump','arrival','payoff');comparison=mode=='compare';jump=mode in ('hook','jump','arrival','payoff')
    for role,a in actors.items():
        tr,head,ha,d=actor(t,rig,role,jump=jump);cx=KICKER_X if role=='kicker' else KEEPER_X
        hidden=close and role=='kicker'
        for name,(xy,angle,scale) in tr.items():
            ob=a['parts'][name];ob.location=((xy[0]-CENTER)/100+cx,0,-xy[1]/100);ob.rotation_euler.y=math.radians(angle);ob.scale=(1,1,scale);ob.hide_render=hidden
            key(ob,('location','rotation_euler','scale','hide_render'),frame)
        expression='surprised' if role=='keeper' and mode in ('arrival','payoff') else 'happy' if mode=='payoff' else 'neutral'
        offset=rotate((d['gaze_x'],-63+d['gaze_y']),ha)
        for name,ob in a['eyes'].items():
            ob.location=((head[0]+offset[0]-CENTER)/100+cx,0,-(head[1]+offset[1])/100);ob.rotation_euler.y=math.radians(ha);ob.hide_render=hidden or name!=expression
            key(ob,('location','rotation_euler','hide_render'),frame)
        hx,hy=rotate((0,-76.12),ha)
        for ob in (a['rim'],a['glass']):
            ob.location=((head[0]+hx-CENTER)/100+cx,-.015,-(head[1]+hy)/100);ob.hide_render=hidden;key(ob,('location','hide_render'),frame)
        root=tr['pelvis'][0]
        for name,dz in [('pack',.2),('collar',1.28)]:
            ob=a[name];ob.location.x=(root[0]-CENTER)/100+cx;ob.location.z=-root[1]/100+dz;ob.hide_render=hidden;key(ob,('location','hide_render'),frame)
    bx,bz=ball_world_position(t);ball.location=(bx,-.10,bz);key(ball,('location',),frame)
    ex,ez=ball_world_position(t,G_EARTH);earthball.location=(ex,-.10,ez);earthball.hide_render=not comparison;key(earthball,('location','hide_render'),frame)
    for ob in labels:ob.hide_render=not comparison;key(ob,('hide_render',),frame)
    cam.location=(1.25 if close else .05,-16,5.4);cam.data.lens=50 if close else 43
    cam.rotation_euler=(Vector((1.25 if close else .05,0,3.05 if close else 3.15))-cam.location).to_track_quat('-Z','Y').to_euler()
    key(cam,('location','rotation_euler'),frame);cam.data.keyframe_insert(data_path='lens',frame=frame)
    frame_states.append({'frame':frame,'shot':mode,'physical_time':t,'comparison':comparison,'jump':jump})
# Conservative projected bounding boxes contain every mesh vertex; inspect each
# active object's box on EVERY frame after evaluating animation/depsgraph.
bounds=[1.,1.,0.,0.];bad=[];min_ball_px=1e9
foreground=[ball,earthball]+labels
for a in actors.values():foreground+=list(a['parts'].values())+list(a['eyes'].values())+[a[x] for x in ('rim','glass','pack','collar')]
for frame in range(1,FRAMES+1):
    s.frame_set(frame);bpy.context.view_layer.update()
    for ob in foreground:
        if ob.hide_render:continue
        qs=[world_to_camera_view(s,cam,ob.matrix_world@Vector(v)) for v in ob.bound_box]
        for q in qs:
            bounds=[min(bounds[0],q.x),min(bounds[1],q.y),max(bounds[2],q.x),max(bounds[3],q.y)]
            if not(.025<=q.x<=.975 and .12<=q.y<=.98 and q.z>0) and len(bad)<25:bad.append({'frame':frame,'part':ob.name,'xy':[q.x,q.y]})
        if ob==ball:min_ball_px=min(min_ball_px,(max(q.x for q in qs)-min(q.x for q in qs))*540)
report=dict(result='fail' if bad else 'ok',frames=FRAMES,foreground_screen_bounds=bounds,violations=bad,minimum_ball_width_px=min_ball_px,numeric=checks,limits=['All-frame conservative source bounding boxes, not encoded motion approval','Horizontal field distance compressed independently of height','Rear goal establishes setting; not a measured net/ball collision simulation'])
(WORK/'geometry-review.json').write_text(json.dumps(report,indent=2));(WORK/'motion-samples.json').write_text(json.dumps(frame_states))
if bad:raise ValueError('Active character/prop composition outside safe area')
s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'editable-hybrid.blend'))
if '--check-only' in sys.argv:pass
elif '--still' in sys.argv:
    s.render.filepath=str(OUT/'setup-frame.png');bpy.ops.render.render(write_still=True)
else:s.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True)
