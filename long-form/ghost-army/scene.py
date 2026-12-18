"""Original landscape historical reconstruction, native bpy and canonical Cipher.
Per-shot native scenes bound memory and retain editable sources/checkpoints.
"""
import bpy,math,json,sys,hashlib,random
from pathlib import Path
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent;sys.path.insert(0,str(HERE))
from helpers import art,box,material,area
from motion import *
WORK=HERE/'work/v1';OUT=HERE/'outputs/v1';EDIT=OUT/'editable-shots';EDIT.mkdir(exist_ok=True)
plan_path=Path(sys.argv[sys.argv.index('--plan')+1]) if '--plan' in sys.argv else WORK/'timing.json'
plan=json.loads(plan_path.read_text());rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text());checks=review(rig)
if checks['result']!='ok':raise ValueError(checks)
check_only='--check-only' in sys.argv;still='--still' in sys.argv
only=sys.argv[sys.argv.index('--only-shot')+1] if '--only-shot' in sys.argv else None
source=hashlib.sha256(b''.join((HERE/n).read_bytes() for n in ('scene.py','motion.py','story.json'))).hexdigest()
reports=[]
def key(ob,paths,f):
    for path in paths:ob.keyframe_insert(data_path=path,frame=f)
def sphere(name,location,scale,mat,segments=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=12,radius=1,location=location);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat);bpy.ops.object.shade_smooth();return o
def cylinder(name,location,radius,depth,mat,rotation=(math.pi/2,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=radius,depth=depth,location=location,rotation=rotation);o=bpy.context.object;o.name=name;o.data.materials.append(mat);return o
def text(body,location,mat,size=.42,flat=False):
    bpy.ops.object.text_add(location=location,rotation=(0,0,0) if flat else (math.pi/2,0,0));o=bpy.context.object;o.data.body=body;o.data.size=size;o.data.align_x='CENTER';o.data.materials.append(mat);return o
def group(name):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);return o
def tank(name,x=0,y=0,scale=1):
    parent=group(name);objects=[]
    objects.append(box(name+' rounded inflatable hull',(0,0,2.2),(10.0,2.4,2.6),olive,.5))
    objects.append(sphere(name+' soft turret',(-.4,0,4.55),(2.25,1.15,1.15),olive))
    objects.append(box(name+' short illustrative barrel',(2.2,0,4.7),(3.5,.38,.38),olive,.16))
    for yy in (-1.15,1.15):
        objects.append(box(name+' inflated track',(0,yy,.77),(10.5,.43,1.45),rubber,.38))
        for xx in (-4.1,-2.05,0,2.05,4.1):objects.append(cylinder(name+' dummy wheel',(xx,yy-.24,.77),.50,.05,trim))
    for xx in (-HANDLE_X,HANDLE_X):objects.append(box(name+' lifting handle',(xx,-1.272,HANDLE_Z),(.40,.08,.16),cream,.04))
    for xx in (-3,0,3):objects.append(box(name+' original seam',(xx,-1.215,2.25),(.025,.018,2.0),trim,.008))
    for o in objects:o.parent=parent
    parent.location=(x,y,0);parent.scale=(scale,)*3
    return parent,objects
def truck(x=0,y=0):
    p=group('Original speaker truck');obs=[]
    obs+=[box('Truck chassis',(0,0,1.1),(6.3,2.,.65),rubber),box('Truck cab',(-1.8,0,2.0),(2.1,2.,1.55),olive,.18),box('Cab windshield',(-1.8,-1.015,2.2),(1.4,.025,.7),slate,.04),box('Speaker body',(1.,0,2.0),(3.1,2.,1.25),olive)]
    for xx in (-2,2):
        for yy in (-1,1):obs.append(cylinder('Truck wheel',(xx,yy,.65),.62,.30,rubber))
    speakers=[]
    for xx in (.1,1.65):
        o=cylinder('Speaker rim',(xx,-1.08,3.3),.68,.18,trim);obs.append(o)
        o=sphere('Speaker diaphragm',(xx,-1.20,3.3),(.52,.06,.52),rubber);speakers.append(o);obs.append(o)
    for o in obs:o.parent=p
    p.location=(x,y,0);return p,obs,speakers
def radio(drawing=False):
    obs=[box('Field table',(0,-.1,2.2),(5.,3.,.15),wood)]
    for xx in (-2,2):obs.append(box('Table leg',(xx,.2,1.05),(.15,1.6,2.1),wood))
    if drawing:
        obs+=[box('Drawing board',(0,-.25,2.36),(4.8,2.2,.06),cream),box('Original drawn tank diagram',(0,-.3,2.40),(2.,.45,.025),olive)]
    else:
        obs.append(box('Original radio cabinet',(-.3,.2,2.9),(4.,1.,1.25),olive))
        for xx in (-1.3,-.6,.1,.8):obs.append(cylinder('Radio control',(xx,-.34,2.75),.12,.12,cream))
        obs.append(box('Radio dial',(-.4,-.315,3.17),(2.6,.025,.28),slate))
        obs.append(box('Telegraph key',(-2.15,-1.272,2.42),(.40,.35,.18),rubber,.03))
        obs.append(box('Radio aerial',(1.5,.5,4.2),(.035,.035,1.4),trim,0))
    return obs
def actor_build(role):
    obs={};order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
    for i,name in enumerate(order):
        _,w,h,anchor,_=rig['hierarchy'][name];o=art(role+' '+name,w,h,anchor,name+'.png',-.001*i);obs[name]=o
        child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
        if child:
            rest=rig['hierarchy'][child+'_'+name.split('_')[1]][4];o.data.transform(Matrix.Rotation(math.pi/2-math.atan2(rest[1],rest[0]),4,'Y'))
        if name!='head':
            color=(.27,.32,.17) if not name.startswith(('shoe','hand')) else (.055,.075,.055)
            n=o.data.materials[0].node_tree.nodes;l=o.data.materials[0].node_tree.links;tex=next(v for v in n if v.type=='TEX_IMAGE');em=next(v for v in n if v.type=='EMISSION');bw=n.new('ShaderNodeRGBToBW');ramp=n.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position=.008;ramp.color_ramp.elements[0].color=(.012,.02,.025,1);ramp.color_ramp.elements[1].position=.034;ramp.color_ramp.elements[1].color=(*color,1)
            l.new(tex.outputs['Color'],bw.inputs[0]);l.new(bw.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],em.inputs['Color'])
    eyes={name:art(role+' eyes '+name,92,28,(.5,.5),'eyes_'+name+'.png',-.04) for name in ('neutral','surprised','happy')}
    verts=[];faces=[]
    for j in range(9):
        theta=j*math.pi/16
        for i in range(32):
            phi=i*math.tau/32;verts.append((.90*math.sin(theta)*math.cos(phi),.58*math.sin(theta)*math.sin(phi),.56*math.cos(theta)))
    for j in range(8):
        for i in range(32):faces.append((j*32+i,j*32+(i+1)%32,(j+1)*32+(i+1)%32,(j+1)*32+i))
    mesh=bpy.data.meshes.new(role+' helmet dome');mesh.from_pydata(verts,[],faces);mesh.update();helmet=bpy.data.objects.new(role+' illustrative field helmet',mesh);bpy.context.collection.objects.link(helmet);helmet.data.materials.append(olive)
    for polygon in mesh.polygons:polygon.use_smooth=True
    return dict(parts=obs,eyes=eyes,helmet=helmet)
def actor_apply(a,role,u,action,cx,frame,lower=False):
    tr,head,ha,d=pose(u,rig,role,action,lower)
    for name,(xy,angle,scale) in tr.items():
        o=a['parts'][name];o.location=(cx+(xy[0]-CENTER)/100,-1.30,-xy[1]/100);o.rotation_euler.y=math.radians(angle);o.scale=(1,1,scale);key(o,('location','rotation_euler','scale'),frame)
    gaze=rotate((d['gaze_x'],-63),ha)
    for name,o in a['eyes'].items():
        o.location=(cx+(head[0]+gaze[0]-CENTER)/100,-1.30,-(head[1]+gaze[1])/100);o.rotation_euler.y=math.radians(ha);o.hide_render=name!=('surprised' if action=='lift' and d['lift']>.4 else 'neutral');key(o,('location','rotation_euler','hide_render'),frame)
    o=a['helmet'];o.location=(cx+(head[0]-CENTER)/100,-1.38,-head[1]/100+1.32);key(o,('location',),frame)
def actor_objects(a):return list(a['parts'].values())+list(a['eyes'].values())+[a['helmet']]
for shot in plan['shots']:
    sid=shot['id'];chapter,idx=sid.rsplit('-',1);idx=int(idx)
    if only and sid!=only:continue
    first=round(shot['start']*FPS)+1;last=round(shot['end']*FPS);marker=WORK/('scene-'+sid+'.json')
    if not check_only and not still and marker.exists():
        old=json.loads(marker.read_text())
        if old.get('source')!=source:raise ValueError('Retained scene source changed; scoped recovery required')
        if all((WORK/f'frame-{i:04d}.png').is_file() for i in range(first,last+1)):reports.append(old['geometry']);continue
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    # Remove previous per-shot orphan data; packed canonical textures stay safe.
    for datablocks in (bpy.data.meshes,bpy.data.materials,bpy.data.curves,bpy.data.cameras,bpy.data.lights,bpy.data.actions):
        for block in list(datablocks):
            if block.users==0:datablocks.remove(block)
    s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT';s.eevee.taa_render_samples=24;s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100;s.render.fps=FPS;s.frame_start=first;s.frame_end=last;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='Standard'
    s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.045,.065,.08,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.5
    olive=material('Illustrative olive canvas',(.22,.29,.12));rubber=material('Dark dummy tracks',(.045,.06,.05));cream=material('Cream',(.76,.78,.64));trim=material('Seams',(.13,.18,.10));slate=material('Slate',(.055,.10,.13));wood=material('Field desk wood',(.23,.16,.10));cyan=material('Real force cyan',(.09,.57,.65),emission=.25);amber=material('Decoy amber',(.88,.45,.10),emission=.2)
    floor=material('Quiet countryside',(.18,.22,.15));box('Ground',(0,4,-.12),(60,50,.24),floor)
    for x,y in [(-12,9),(9,11),(-2,16)]:
        box('Original camp tent',(x,y,1.5),(4,3,3),olive,.3)
    for x,y in [(-15,13),(14,15),(-7,19),(7,21)]:
        box('Tree trunk',(x,y,2),(.35,.35,4),wood,.05);sphere('Quiet tree crown',(x,y,5),(1.8,1.6,2.7),olive,16)
    area('Warm countryside key',(-8,-10,13),2300,(1,.89,.70),8,(0,0,2));area('Quiet sky fill',(8,-2,10),1100,(.53,.73,1),8,(0,0,2))
    bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=17.5;cam.location=(0,-30,8);target=Vector((0,0,3.25));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    foreground=[];actors=[];tank_group=None;diaphragms=[];map_arrows=[];tracks=[];unit_labels=[];action='present';lower=False
    map_mode=chapter=='viersen' or (chapter=='ending' and idx==2)
    lift_mode=(chapter=='reveal' and idx in (0,1)) or (chapter=='ending' and idx==3)
    if map_mode:
        cam.location=(0,-12,20);cam.data.ortho_scale=21;cam.rotation_euler=(Vector((0,0,0))-cam.location).to_track_quat('-Z','Y').to_euler()
        board=box('Schematic terrain',(0,0,.02),(15,9,.08),wood);river=box('Rhine schematic',(0,0,.09),(1.2,8.5,.05),cyan)
        foreground+=[board,river,text('RHINE',(0,4.3,.15),cream,.45,True),text('SCHEMATIC',(-4.7,-4.8,.15),cream,.30,True)]
        for y,mat,name in [(2.3,amber,'DECOY'),(-2.3,cyan,'REAL CROSSING')]:
            for i in range(4):foreground.append(box(name+' unit marker',(-3.7+i*.55,y,.25),(.36,.3,.3),mat,.06))
            foreground.append(text(name,(-3.0,y+.8,.15),cream,.45,True))
            mesh=bpy.data.meshes.new('Schematic movement');mesh.from_pydata([(0,-.09,0),(5,-.09,0),(5,-.35,0),(5.7,0,0),(5,.35,0),(5,.09,0),(0,.09,0)],[],[tuple(range(7))]);mesh.update();a=bpy.data.objects.new(name+' movement',mesh);s.collection.objects.link(a);a.data.materials.append(mat);a.location=(-3,y,.16);foreground.append(a);map_arrows.append(a)
    elif lift_mode:
        tank_group,parts=tank('Original inflatable tank');foreground+=parts;action='lift';lower=(chapter=='reveal' and idx==1)
        for role,cx in [('left',-SOLDIER_X),('right',SOLDIER_X)]:
            a=actor_build(role);actors.append((a,role,cx));foreground+=actor_objects(a)
    elif chapter=='sound' or (chapter=='reveal' and idx==3):
        if chapter=='sound' and idx==3:
            foreground+=radio();a=actor_build('left');actors.append((a,'left',-3.1));foreground+=actor_objects(a);action='radio';cam.data.ortho_scale=15
        else:
            _,obs,diaphragms=truck(.8);foreground+=obs;a=actor_build('left');actors.append((a,'left',-4.6));foreground+=actor_objects(a)
            foreground.append(text('SPEAKER TRUCK',(1,-1.3,4.35),cream,.38))
            if chapter=='sound' and idx==2:
                for a,_,_ in actors:
                    for o in actor_objects(a):bpy.data.objects.remove(o,do_unlink=True);foreground.remove(o)
                actors=[];cam.data.ortho_scale=15
    elif chapter=='people' and idx in (0,1):
        foreground+=radio(drawing=idx==1);a=actor_build('left');actors.append((a,'left',-3.1));foreground+=actor_objects(a);action='draw' if idx==1 else 'present';cam.data.ortho_scale=15
        foreground.append(text('23RD HQ SPECIAL TROOPS' if idx==0 else 'ILLUSTRATIVE WORKSHOP',(1,-.3,4.0),cream,.36))
    else:
        tank_group,parts=tank('Original tank illustration');foreground+=parts
        if chapter=='visual':
            cam.data.ortho_scale=20 if idx in (0,1) else 17.5
            for yy in [-2.6+i*.35 for i in range(14)]:
                for xx in (-3.8,3.8):tracks.append(box('Illustrative ground tracks',(xx,yy,.015),(.85,.12,.02),rubber,0))
            foreground.append(text('ILLUSTRATIVE RECONSTRUCTION',(0,-1.5,6.2),cream,.35))
        elif chapter=='impersonation':
            a=actor_build('left');actors.append((a,'left',-6.05));foreground+=actor_objects(a)
            foreground.append(text('ILLUSTRATIVE UNIT MARKINGS',(0,-1.5,6.2),cream,.35))
            foreground.append(box('Illustrative vehicle unit panel',(1,-1.23,2.4),(1.3,.04,.7),cream))
            unit_labels=[text('UNIT A',(1,-1.30,2.28),slate,.30),text('UNIT B',(1,-1.30,2.28),slate,.30)];foreground+=unit_labels
            if idx>=2:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.18
        if chapter in ('reveal','people','ending'):
            for x in (-8,8):
                _,extra=tank('Distant dummy',x,7,.45)
    if cam.data.ortho_scale==15:
        cam.rotation_euler=(Vector((0,0,2.65))-cam.location).to_track_quat('-Z','Y').to_euler()
    bounds=[1.,1.,0.,0.];bad=[]
    for frame in range(first,last+1):
        u=(frame-first)/max(1,last-first)
        for a,role,cx in actors:actor_apply(a,role,u,action,cx,frame,lower)
        if tank_group:
            tank_group.location.z=lift_state(u,lower)['lift'] if lift_mode else 0.;key(tank_group,('location',),frame)
        for o in diaphragms:o.scale.y=.06+.003*math.sin(u*math.pi*12);key(o,('scale',),frame)
        for i,o in enumerate(unit_labels):o.hide_render=(i==0 and u>=.5) or (i==1 and u<.5);key(o,('hide_render',),frame)
        for o in foreground:
            if o.name=='Telegraph key':
                o.location.z=2.42-.035*ease(u,.32,.4)*(1-ease(u,.6,.7));key(o,('location',),frame)
        for i,o in enumerate(map_arrows):o.scale.x=.03+.97*ease(u,.05 if i==0 else .35,.5 if i==0 else .9);key(o,('scale',),frame)
        for o in tracks:o.hide_render=(chapter=='visual' and idx==3 and u<.45);key(o,('hide_render',),frame)
    for frame in range(first,last+1):
        s.frame_set(frame);bpy.context.view_layer.update()
        for o in foreground:
            if o.hide_render:continue
            for v in o.bound_box:
                p=world_to_camera_view(s,cam,o.matrix_world@Vector(v));bounds=[min(bounds[0],p.x),min(bounds[1],p.y),max(bounds[2],p.x),max(bounds[3],p.y)]
                if not(.025<=p.x<=.975 and .13<=p.y<=.97 and p.z>0) and len(bad)<12:bad.append(dict(frame=frame,part=o.name,xy=[p.x,p.y]))
    geometry=dict(shot=sid,first=first,last=last,frames=last-first+1,bounds=bounds,violations=bad,result='fail' if bad else 'ok');reports.append(geometry)
    if bad:
        (WORK/'geometry-review.json').write_text(json.dumps(dict(result='fail',numeric=checks,shots=reports),indent=2));raise ValueError('Source crop in '+sid)
    if not check_only:
        s.frame_set(first+round((last-first)*.65) if still else first);bpy.ops.wm.save_as_mainfile(filepath=str(EDIT/(sid+'.blend')))
        if still:s.render.filepath=str(OUT/('setup-'+sid+'.png'));bpy.ops.render.render(write_still=True)
        else:
            s.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True);marker.write_text(json.dumps(dict(source=source,geometry=geometry),indent=2))
(WORK/'geometry-review.json').write_text(json.dumps(dict(result='ok',frames=sum(x['frames'] for x in reports),numeric=checks,shots=reports,limits=['Every active source bounding box checked on every frame, not actual encoded review','Original approximate props/uniforms, not exact equipment replicas; schematic map, no measured geography','Two original Cipher soldiers illustrate lifting, not a claim about historical crew size']),indent=2))
