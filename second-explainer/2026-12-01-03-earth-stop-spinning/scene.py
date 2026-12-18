"""Finite approved-topic scenes using original canonical Cipher and native primitives."""
import bpy,math,json,sys,hashlib,textwrap
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
BASE=Path(__file__).resolve().parent;PROJECT=BASE.parents[1];sys.path.insert(0,str(BASE))
from helpers import material,box,area
from actor import actor_build,actor_apply,key
from actor_motion import CENTER,endpoint
from motion_models import stop_state,rotation_stop_initial
import props
binding_path=Path(sys.argv[sys.argv.index('--binding')+1]) if '--binding' in sys.argv else BASE/'binding.json'
binding=json.loads(binding_path.read_text());DIR=Path(binding.get('production_dir',BASE));WORK=DIR/'work/v1';OUT=DIR/'outputs/v1';EDIT=OUT/'editable-shots'
for path in (WORK,OUT,EDIT):path.mkdir(parents=True,exist_ok=True)
story=json.loads((DIR/'story.json').read_text());plan=json.loads((WORK/'timing.json').read_text());rig=json.loads((PROJECT/'approved-v3/assets/rig.json').read_text());topic=story['topic_id'];FPS=24
source=hashlib.sha256(b''.join((BASE/n).read_bytes() for n in ('scene.py','actor.py','actor_motion.py','props.py','motion_models.py','helpers.py'))+json.dumps(story,sort_keys=True).encode()+json.dumps(plan,sort_keys=True).encode()).hexdigest();reports=[]

def text(body,loc,mat,size=.36):
 bpy.ops.object.text_add(location=loc,rotation=(math.pi/2,0,0));o=bpy.context.object;o.name=body;o.data.body=body;o.data.align_x='CENTER';o.data.size=size;o.data.materials.append(mat);return o

def group():
 o=bpy.data.objects.new('Marker group',None);bpy.context.collection.objects.link(o);return o

def beam(name,mat,radius=.015):
 bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=radius,depth=1);o=bpy.context.object;o.name=name;o.data.materials.append(mat);return o

def connect(o,a,b,frame):
 a,b=Vector(a),Vector(b);d=b-a;o.location=(a+b)/2;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.scale.z=max(1e-6,d.length);key(o,('location','rotation_euler','scale'),frame)

def arrow(name,mat):
 shaft=beam(name,mat,.035);bpy.ops.mesh.primitive_cone_add(vertices=12,radius1=.13,radius2=0,depth=.24);head=bpy.context.object;head.name=name+' arrowhead';head.data.materials.append(mat);return shaft,head

def setarrow(obs,a,b,frame):
 a,b=Vector(a),Vector(b);v=b-a
 connect(obs[0],a,b,frame);obs[1].location=b;obs[1].rotation_euler=v.to_track_quat('Z','Y').to_euler();key(obs[1],('location','rotation_euler'),frame)

def all_actor(a):return list(a['parts'].values())+list(a['eyes'].values())+[a['helmet']]

def cards(labels,dark,cream):
 count=len(labels);spacing={1:0,2:4.6,3:3.2,4:2.7}[count];width={1:8.5,2:4.4,3:3.,4:2.55}[count]
 size={1:.36,2:.30,3:.28,4:.25}[count];wrap={1:35,2:22,3:16,4:14}[count];objects=[]
 for j,label in enumerate(labels):
  x=1.+(j-(count-1)/2)*spacing;body='\n'.join(textwrap.wrap(label,width=wrap,break_long_words=False))
  objects.append(box('Story panel '+label,(x,1.,3.65),(width,.12,1.0),dark))
  objects.append(text(body,(x,.85,3.68 if '\n' in body else 3.55),cream,size))
 return objects

for index,shot in enumerate(plan['shots']):
 first=round(shot['start']*FPS)+1;last=round(shot['end']*FPS);marker=WORK/('scene-'+shot['id']+'.json')
 if marker.exists():
  old=json.loads(marker.read_text());assert old['source']==source,'Retained scene source/timing changed'
  if all((WORK/f'frame-{i:04}.png').exists() for i in range(first,last+1)):reports.append(old['geometry']);continue
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 for blocks in (bpy.data.meshes,bpy.data.curves,bpy.data.materials,bpy.data.actions):
  for block in list(blocks):
   if block.users==0:blocks.remove(block)
 s=bpy.context.scene;s.render.engine='BLENDER_EEVEE_NEXT';s.eevee.taa_render_samples=20;s.render.resolution_x=story['width'];s.render.resolution_y=story['height'];s.render.resolution_percentage=100;s.render.fps=24;s.frame_start=first;s.frame_end=last;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='Standard';s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.06,.09,.13,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.5
 cream=material('Cream',(.83,.80,.66),emission=.15);cyan=material('Cyan',(.035,.56,.66),emission=.2);amber=material('Amber',(.85,.40,.08),emission=.15);dark=material('Slate',(.035,.075,.105));trim=material('Trim',(.10,.16,.19));glass=material('Glass',(.045,.17,.24));wood=material('Wood',(.31,.18,.075));wheel=material('Wheels',(.025,.035,.045))
 mats={'body':material('Prop body',(.12,.29,.40)),'trim':trim,'glass':glass,'cream':cream,'wheel':wheel};is_short=story['format']=='short';fg=[]
 winter=topic=='napoleon-russia-1812' and index>=9
 floor=material('Illustrative ground',(.63,.69,.71) if winter else (.20,.25,.18) if topic=='napoleon-russia-1812' else (.12,.20,.23));box('Ground',(0,5,-.12),(60,50,.24),floor,0)
 area('Warm key',(-8,-9,12),2300,(1,.86,.69),7,(0,0,2));area('Sky fill',(7,0,9),1200,(.52,.76,1),7,(0,0,2))
 bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type='ORTHO';cam.data.sensor_fit='HORIZONTAL';cam.data.ortho_scale=5.7 if is_short else 17.2;cam.location=(0,-30,10 if is_short else 11);target=Vector((0,0,3.35 if is_short else 2.6));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam
 palette={'body':(.68,.035,.04),'legs':(.035,.12,.37),'hands':(.58,.025,.035)} if topic=='spiderman-train-stop' else {'body':(.08,.19,.35),'legs':(.65,.62,.50),'hands':(.14,.15,.16)} if topic=='napoleon-russia-1812' else {'body':(.67,.65,.52),'legs':(.08,.16,.22),'hands':(.15,.17,.18)}
 a=actor_build('Cipher',rig,palette,'period' if topic=='napoleon-russia-1812' else None);fg+=all_actor(a);actor_x=-1.25 if is_short else -5.6;actor_scale=.60 if is_short else .85;action='pull' if topic=='spiderman-train-stop' else 'present'
 # Tiny static support shadows ground the unlit cutout without altering source art.
 for dx in (-.18,.18):
  bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=(actor_x+dx,-1.25,.008));o=bpy.context.object;o.scale=(.19,.13,.008);o.data.materials.append(wheel)
 trains=[];webs=[];globe=None;ground_marker=None;motion_arrow=None;gravity_arrow=None;wagon=None;route_arrow=None;accents=[]
 if topic=='spiderman-train-stop':
  labels=['FICTIONAL STRENGTH','ASSUME WEBS BRAKE','CHANGE IN MOMENTUM','SAME TRAIN + SPEED','STRETCHING WEBS','CONTACTS CARRY LOAD','FICTIONAL STRENGTH','LONGER STOP, LOWER AVG FORCE']
  fg.append(text(labels[index],(0,-1.7,7.2),cream,.27 if index==7 else .32))
  fg.append(text('ILLUSTRATIVE COMPARISON',(0,-1.7,7.65),cream,.19))
  for k,z in enumerate((3.45,5.45)):
   train=props.train_car('Comparison train '+str(k),mats);train.scale=(.48,)*3;train.location=(0,.8,z);trains.append(train);fg+=list(train.children)
   rail=box('Illustrative comparison rail',(0,.8,z-.04),(5.15,.55,.08),dark);fg.append(rail);fg.append(text('SHORTER STOP' if k==0 else 'LONGER STOP',(0,-.7,z-.40),cream,.24))
  post=box('Fixed anchor',(-2.35,-1.2,1.25),(.13,.22,2.5),wood);fg.append(post)
  webs=[beam('Web to train',cream),beam('Web to fixed anchor',cream)];fg+=webs
 elif topic=='earth-stop-spinning':
  fg.append(text('HYPOTHETICAL INSTANT STOP',(0,-1.7,7.2),cream,.30));fg.append(text('INITIAL VELOCITY',(0,-1.7,3.1),cream,.30))
  fg.append(text('GRAVITY STAYS ON' if index==7 else 'GROUND STOPS / LOOSE OBJECT RETAINS MOTION',(0,-1.7,6.65),cyan,.21 if index!=7 else .29))
  planet_mats=dict(mats,body=material('Schematic planet',(.03,.30,.48)));globe=props.globe('Schematic Earth',planet_mats);globe.scale=(1.25,)*3;globe.location=(0,1.,3.1);fg+=list(globe.children)
  # Visible meridian/equator markers indicate rotation without invented geography.
  for j in range(12):
   theta=j*math.tau/12;ob=box('Equatorial surface mark',(0,0,0),(.06,.06,.06),cream,0);ob.parent=globe;ob.location=(math.cos(theta),math.sin(theta),1.);fg.append(ob)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.09,location=(1.45,-.7,4.35));ground_marker=bpy.context.object;ground_marker.data.materials.append(amber);fg.append(ground_marker)
  motion_arrow=arrow('Initial tangential velocity',amber);gravity_arrow=arrow('Gravity retained',cyan);fg+=list(motion_arrow)+list(gravity_arrow)
 elif topic=='napoleon-russia-1812':
  headings=['BEFORE THE WINTER','A COALITION ARMY','RESISTANCE AND BATTLES','SUPPLIES MUST KEEP UP','FORAGING BECOMES HARDER','SUMMER ATTRITION','MOSCOW, SEPTEMBER','CITY OCCUPIED, NO SETTLEMENT','RETREAT, OCTOBER','WINTER WORSENS THE CRISIS','SUPPLY SYSTEM UNDER STRAIN','SEVERAL CAUSES TOGETHER']
  fg.append(text(headings[index],(1.0,-1.,5.8),cream,.43));fg.append(text('SCHEMATIC / ILLUSTRATIVE',(1.0,-1.,.55),cream,.24))
  road=box('Schematic campaign road',(1,1.,.012),(12,2.,.024),wood,0);fg.append(road)
  wagon_mats=dict(mats,body=wood,trim=wood);wagon=props.period_wagon('Supply wagon',wagon_mats);wagon.location=(0,0,0);fg+=list(wagon.children)
  for depot_i,x in enumerate((-2.,1.,4.)):
   if index in (4,8,9,10,11) and depot_i>0:continue
   fg.append(box('Supply depot',(x,3.,.7),(1.1,1.,1.4),wood))
  concepts={0:['ROADS','FOOD','RESISTANCE'],1:['A MULTINATIONAL FORCE'],2:['BATTLES DID NOT END RESISTANCE'],3:['DEPOTS','WAGONS','LONGER DELIVERY'],4:['DEPLETED SUPPLIES','GREATER DISTANCE'],5:['HEAT','MARCHING','DISEASE'],6:['MOSCOW','POPULATION LEAVES','FIRES'],7:['OCCUPATION IS NOT SURRENDER'],8:['BACK ALONG A DEPLETED ROAD'],9:['COLD','HUNGER','ILLNESS','FIGHTING'],10:['ARMY NEEDS A CONTINUOUS FLOW'],11:['SUPPLY','RESISTANCE','DISEASE','WEATHER']}[index]
  fg+=cards(concepts,dark,cream)
  if index in (3,10):
   for j in range(4):
    ob=box('Illustrative supply crate',(-2.+j*.9,1.2,.35),(.45,.45,.5),wood);fg.append(ob);accents.append(ob)
  if index in (6,7):
   for j in range(5):fg.append(box('Schematic Moscow building',(-.9+j,3.2,1.1),(.7,.65,2.2),wood))
   if index==6:
    for j in range(3):fg.append(box('Abstract fire marker',(.2+j,2.8,2.55),(.12,.12,.45),amber))
  route_arrow=arrow('Schematic route',cyan);fg+=list(route_arrow)
  if index==2:
   for x,name in [(-1.,'SMOLENSK'),(2.,'BORODINO'),(4.5,'MOSCOW')]:fg.append(text(name,(x,2.,2.65),cream,.28))
  if index==7:fg.append(text('NO AGREED PEACE',(1,-1.,4.9),amber,.38))
  if index in (9,11):fg.append(text('COLD + HUNGER + ILLNESS + FIGHTING',(1,-1.,4.9),cream,.32))
 else:
  headings=['UNDER AN HOUR','27 AUGUST 1896','A DISPUTED SUCCESSION','BRITISH PROTECTORATE, 1890','ULTIMATUM: 9:00 AM','OVERWHELMING NAVAL FORCE','SHORT DOES NOT MEAN HARMLESS','ACCOUNTS DIFFER: 38 TO 45 MINUTES','HAMOUD TAKES POWER','A LONGER POLITICAL STRUGGLE','COERCION AND SUFFERING']
  fg.append(text(headings[index],(1.,-1.,5.8),cream,.38));fg.append(text('ILLUSTRATIVE 1896 HARBOUR',(1.,-1.,.55),cream,.24))
  box('Cipher shore',(-5.6,-1.,-.04),(2.8,3.,.08),wood,0);box('Palace shore',(3.,2.7,-.04),(5.,4.5,.08),wood,0)
  palace=props.palace_block('Illustrative palace',mats);palace.location=(3.1,2.5,0);palace.scale=(.68,)*3;fg+=list(palace.children)
  ship=props.harbour_ship('Illustrative steam warship',mats);ship.location=(-1.,.1,.02);ship.scale=(.68,)*3;fg+=list(ship.children)
  fg.append(text('PALACE',(3.1,1.,2.6),cream,.30))
  concepts={0:['DEADLINE','NAVAL FORCE'],1:['27 AUGUST','MORNING'],2:['KHALID','BRITAIN PREFERS HAMOUD'],3:['PROTECTORATE','BRITISH INFLUENCE'],4:['LEAVE THE PALACE','BY 9:00 AM'],5:['UNEQUAL FIREPOWER'],6:['KILLED AND WOUNDED'],7:['38 MINUTES','45 MINUTES','SOURCES DIFFER'],8:['REFUGE','NEW SULTAN'],9:['SUCCESSION','OUTSIDE INTERFERENCE'],10:['SHORT FIGHTING','LASTING CONSEQUENCES']}[index]
  fg+=cards(concepts,dark,cream)
  if index in (1,5,6):
   for j in range(3):
    # Generic damage markers, no claim about exact historical shell paths.
    fg.append(box('Schematic palace damage',(2.5+j*.55,1.85,1.1+j*.2),(.16,.08,.55),dark))
  if index==4:
   route_arrow=arrow('Ultimatum countdown',cyan);fg+=list(route_arrow)
  if index==2:fg.append(text('KHALID CLAIMS POWER',(1.,-1.,4.7),amber,.36))
  if index==7:fg.append(text('TIMINGS VARY BY SOURCE',(1.,-1.,4.7),amber,.36))
  if index==8:fg.append(text('GERMAN CONSULATE: REFUGE',(1.,-1.,4.7),cream,.34))
  if index in (1,5):route_arrow=arrow('Schematic bombardment, not shell trajectory',amber);fg+=list(route_arrow)
 for frame in range(first,last+1):
  u=(frame-first)/max(1,last-first);palms=actor_apply(a,rig,u,action,actor_x,frame,scale=actor_scale)
  if trains:
   for k,train in enumerate(trains):
    state=stop_state(u*2,1 if k==0 else 2,speed=.70);train.location.x=-.4+state['x'];key(train,('location',),frame)
    for wheel_obj in train.children:
     if 'wheel' in wheel_obj.name:wheel_obj.rotation_euler.y=-state['x']/(.35*.48);key(wheel_obj,('rotation_euler',),frame)
   point=(trains[0].location.x+1.44,.8-.72*.48,3.45+1.0*.48);connect(webs[0],palms['L'],point,frame);connect(webs[1],palms['R'],(-2.35,-1.2,2.5),frame)
  if globe:
   globe.rotation_euler.z=min(u,.28)*2.;key(globe,('rotation_euler',),frame)
   # At the visible front equator, omega cross r points +x; gravity points inward +y.
   initial=rotation_stop_initial(-35,radius=1.25)
   # Rotate longitude -90 degrees for a front-facing schematic. The radial
   # arrow is offset forward so the opaque globe does not hide its direction.
   dt=max(0,u-.28)*.20
   marker_pos=Vector((initial['free_velocity_after'][1]*dt,1.-initial['position'][0],4.35+initial['position'][2]))
   ground_marker.location=marker_pos;key(ground_marker,('location',),frame)
   setarrow(motion_arrow,marker_pos,marker_pos+Vector((.8,0,0)),frame)
   gravity_origin=marker_pos+Vector((0,-.65,0))
   setarrow(gravity_arrow,gravity_origin,gravity_origin+Vector((0,initial['gravity'][0]*-.7,initial['gravity'][2]*.7)),frame)
  if wagon:
   wagon.location.x=(-1+2*u) if index<8 else (1-2*u);key(wagon,('location',),frame)
   for ob in wagon.children:
    if ob.get('role')=='wheel':ob.rotation_euler.y=-wagon.location.x/.4;key(ob,('rotation_euler',),frame)
   setarrow(route_arrow,(-2.5,-.5,2.3) if index<8 else (3.5,-.5,2.3),(3.5,-.5,2.3) if index<8 else (-2.5,-.5,2.3),frame)
   for j,ob in enumerate(accents):ob.location.x=-2.5+((u+j/4)%1)*6.;key(ob,('location',),frame)
  elif route_arrow:
   if index==4:setarrow(route_arrow,(-1.2,-.5,2.7),(-1.2+4*max(.05,1-u),-.5,2.7),frame)
   else:setarrow(route_arrow,(-.2,-.5,1.8),(2.,.8,2.1),frame)
 # Explicitly linear sampling avoids Blender's default bezier overshoot between checked frames.
 for ob in bpy.data.objects:
  if ob.animation_data and ob.animation_data.action:
   try:
    for curve in ob.animation_data.action.fcurves:
     for point in curve.keyframe_points:point.interpolation='LINEAR'
   except AttributeError:pass
 bounds=[1.,1.,0.,0.];bad=[]
 for frame in range(first,last+1):
  s.frame_set(frame);bpy.context.view_layer.update()
  for ob in fg:
   if ob.hide_render:continue
   for corner in ob.bound_box:
    p=world_to_camera_view(s,cam,ob.matrix_world@Vector(corner));bounds=[min(bounds[0],p.x),min(bounds[1],p.y),max(bounds[2],p.x),max(bounds[3],p.y)]
    if not(.025<=p.x<=.975 and .13<=p.y<=.96 and p.z>0) and len(bad)<12:bad.append({'frame':frame,'part':ob.name,'xy':[p.x,p.y]})
 geometry={'shot':shot['id'],'first':first,'last':last,'frames':last-first+1,'bounds':bounds,'violations':bad,'result':'fail' if bad else 'ok'};reports.append(geometry)
 if bad:
  (WORK/'geometry-review.json').write_text(json.dumps({'result':'fail','shots':reports},indent=2));raise ValueError('Source framing failed '+shot['id'])
 s.frame_set(first);bpy.ops.wm.save_as_mainfile(filepath=str(EDIT/(shot['id']+'.blend')))
 if '--stills' in sys.argv:
  for frame in (first,(first+last)//2,last):
   s.frame_set(frame);s.render.filepath=str(WORK/f'frame-{frame:04}.png');bpy.ops.render.render(write_still=True)
 elif '--check-only' not in sys.argv:s.render.filepath=str(WORK/'frame-');bpy.ops.render.render(animation=True)
 marker.write_text(json.dumps({'source':source,'geometry':geometry},indent=2))
(WORK/'geometry-review.json').write_text(json.dumps({'result':'ok','frames':sum(r['frames'] for r in reports),'shots':reports,'source':source,'limits':['Every-frame projected source bounds; not encoded review','Fixed illustrative native scenes; not exact historical reconstruction or complete Earth model']},indent=2))
