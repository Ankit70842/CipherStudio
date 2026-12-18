"""Reusable native hybrid cart demonstrations. Runs only in a materialized job."""
import bpy,json,math,sys
from pathlib import Path
from mathutils import Matrix,Vector
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent
sys.path.insert(0,str(HERE));from helpers import art,box,material,area
from motion import actor,state,action_clock,ease
STORY=json.loads((HERE/'story.json').read_text());MECHANISM=STORY['mechanism']
WORK=HERE/'work/v1';OUT=HERE/'outputs/v1';plan=json.loads((WORK/'timing.json').read_text())
rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text());FPS=24;FRAMES=round(plan['duration']*FPS)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT';s.eevee.taa_render_samples=24
s.render.resolution_x=540;s.render.resolution_y=960;s.render.resolution_percentage=100;s.render.fps=FPS;s.frame_start=1;s.frame_end=FRAMES
s.render.image_settings.file_format='PNG';s.view_settings.view_transform='Standard';s.world.color=(.1,.13,.16)
slate=material('Slate studio',(.13,.22,.27));floor=material('Quiet floor',(.25,.30,.32));trim=material('Architectural trim',(.4,.51,.53),metal=.2)
dark=material('Prop chassis',(.055,.10,.13),metal=.2);cyan=material('Cyan',(.10,.55,.60),emission=.4);amber=material('Amber',(.90,.38,.08),rough=.45)
box('Floor',(0,1,-.12),(12,12,.24),floor);box('Rear wall',(0,3.1,3.2),(10,.25,6.4),slate);box('Ceiling',(0,1,6.55),(10,10,.24),slate)
for x in [-3,-1.8,1.8,3]:box('Wall rib',(x,2.9,3.1),(.06,.16,6),trim,.01)
for y in [-3,-1,1,2.7]:box('Floor seam',(0,y,.003),(8,.015,.006),dark,0)
for x in [-2,0,2]:box('Floor seam',(x,0,.004),(.012,8,.006),dark,0)
def cart(name,color,y):
    group=bpy.data.objects.new(name,None);s.collection.objects.link(group)
    parts=[box(name+' tray',(0,y,2.42),(1.02,.65,.16),color),box(name+' chassis',(0,y,1.35),(.85,.56,2.0),dark)]
    for x in [-.35,.35]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.26,location=(x,y-.27,.26));wheel=bpy.context.object;wheel.scale.y=.32;wheel.data.materials.append(trim);parts.append(wheel)
    for ob in parts:ob.parent=group
    return group
carts=[cart('Light cart',cyan,0)]
if MECHANISM=='cart-force':
    carts.append(cart('Loaded cart',amber,1.25));load=box('Visible load',(0,1.25,2.8),(.64,.5,.6),trim);load.parent=carts[1]
if MECHANISM=='cart-force':
    for x,y,color in [(-.35,0,cyan),(1.65,1.25,amber)]:box('Fixed starting reference',(x,y,.012),(.035,.9,.018),color,0)
ball=None
if MECHANISM=='cart-inertia':
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.25);ball=bpy.context.object;ball.name='Loose demonstration ball';ball.data.materials.append(amber);bpy.ops.object.shade_smooth()
arrows=[]
for y in [0,1.25]:
    mesh=bpy.data.meshes.new('Equal force arrow');mesh.from_pydata([(0,0,-.025),(.38,0,-.025),(.38,0,-.08),(.52,0,0),(.38,0,.08),(.38,0,.025),(0,0,.025)],[],[tuple(range(7))]);mesh.update()
    ob=bpy.data.objects.new('Equal net force',mesh);s.collection.objects.link(ob);ob.data.materials.append(cyan);arrows.append(ob)
objects={}
order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
for i,name in enumerate(order):
    _,w,h,anchor,_=rig['hierarchy'][name];ob=art(name,w,h,anchor,name+'.png',-.001*i);objects[name]=ob
    child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
    if child:
        rest=rig['hierarchy'][child+'_'+name.split('_')[1]][4];ob.data.transform(Matrix.Rotation(math.pi/2-math.atan2(rest[1],rest[0]),4,'Y'))
eyes={name:art('eyes_'+name,92,28,(.5,.5),'eyes_'+name+'.png',-.03) for name in ('neutral','happy','surprised')}
area('Warm key',(-3,-4,7),1200,(1,.86,.68),5,(0,0,2));area('Cool fill',(3,1,6),950,(.5,.8,1),4,(0,0,2))
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=32
for frame in range(1,FRAMES+1):
    global_t=(frame-1)/FPS;shot=next(x for x in plan['shots'] if x['start']<=global_t<x['end']);clock=action_clock(shot,global_t-shot['start']);d=state(MECHANISM,clock)
    pose,head,ha=actor(clock,rig,MECHANISM)
    for name,(xy,angle,scale) in pose.items():
        ob=objects[name];ob.location=(xy[0]/100,0,-xy[1]/100);ob.rotation_euler.y=math.radians(angle);ob.scale=(1,1,scale)
        for path in ('location','rotation_euler','scale'):ob.keyframe_insert(data_path=path,frame=frame)
    for name,ob in eyes.items():
        a=math.radians(ha);ob.location=((head[0]+5*math.cos(a)+63*math.sin(a))/100,0,-(head[1]+5*math.sin(a)-63*math.cos(a))/100);ob.rotation_euler.y=a
        expression='surprised' if MECHANISM=='cart-inertia' and clock>1.3 else 'neutral'
        ob.hide_render=name!=expression
        for path in ('location','rotation_euler','hide_render'):ob.keyframe_insert(data_path=path,frame=frame)
    for group,cart_state in zip(carts,d['carts']):group.location.x=cart_state['x'];group.keyframe_insert(data_path='location',frame=frame)
    if ball:ball.location=d['ball'];ball.keyframe_insert(data_path='location',frame=frame)
    for i,ob in enumerate(arrows):
        ob.hide_render=not(MECHANISM=='cart-force' and d['force']);ob.location=(d['carts'][min(i,len(carts)-1)]['x']-.25,[-.5,.75][i],1.65)
        ob.keyframe_insert(data_path='hide_render',frame=frame);ob.keyframe_insert(data_path='location',frame=frame)
    close=shot['id'] in ('contact','release');cam.location=(.1,-16,5.4);cam.data.lens=56 if close else 43
    target=Vector((.1,0,2.5 if close else 2.65));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    for path in ('location','rotation_euler'):cam.keyframe_insert(data_path=path,frame=frame)
    cam.data.keyframe_insert(data_path='lens',frame=frame)
# Check every projected character vertex, not just numeric joint anchors.
from bpy_extras.object_utils import world_to_camera_view
bounds=[1.,1.,0.,0.];bad=[]
for frame in range(1,FRAMES+1):
    s.frame_set(frame);bpy.context.view_layer.update()
    foreground=list(objects.values())+[child for group in carts for child in group.children]+([ball] if ball else [])+[ob for ob in arrows if not ob.hide_render]
    for ob in foreground:
        for vertex in ob.data.vertices:
            q=world_to_camera_view(s,cam,ob.matrix_world@vertex.co)
            bounds=[min(bounds[0],q.x),min(bounds[1],q.y),max(bounds[2],q.x),max(bounds[3],q.y)]
            if not(.025<=q.x<=.975 and .12<=q.y<=.98 and q.z>0):
                if len(bad)<20:bad.append({'frame':frame,'part':ob.name})
report={'result':'ok' if not bad else 'fail','frames':FRAMES,'foreground_screen_bounds':bounds,'violations':bad,'limits':'Projected source character/props bounds only; encoded review still required'}
(WORK/'geometry-review.json').write_text(json.dumps(report,indent=2))
if bad:raise ValueError('Character composition outside safe area')
s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'editable-hybrid.blend'))
if '--check-only' in sys.argv:pass
elif '--still' in sys.argv:
    s.render.filepath=str(OUT/'setup-frame.png');bpy.ops.render.render(write_still=True)
else:s.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True)
