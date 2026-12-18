"""Bounded in-engine structure check, no camera or rendering."""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE));import props
before=set(bpy.data.objects);mats={}
for key in ('body','trim','glass','wheel','cream'):mats[key]=bpy.data.materials.new('QA '+key)
checks=[]
for name in ('train_car','period_wagon','harbour_ship','palace_block','globe'):
 prior=set(bpy.data.objects);root=getattr(props,name)(name,mats);bpy.context.view_layer.update();made=set(bpy.data.objects)-prior
 assert root.type=='EMPTY' and root.parent is None and tuple(root.location)==(0.,0.,0.)
 meshes=[o for o in made if o.type=='MESH'];assert meshes
 bounds=[]
 for o in meshes:
  assert o.parent==root and o.name.startswith(name) and len(o.data.materials)==1 and o.data.materials[0] in mats.values()
  assert max(abs(v-1) for v in o.scale)<1e-7
  bounds += [o.matrix_world@Vector(v) for v in o.bound_box]
 low=[min(v[i] for v in bounds) for i in range(3)];high=[max(v[i] for v in bounds) for i in range(3)]
 if name!='harbour_ship':assert low[2]>=-1e-6,(name,low)
 if name=='train_car':assert abs(high[2]-2.5)<1e-6
 if name=='period_wagon':
  wheels=[o for o in meshes if o.get('role')=='wheel'];assert len(wheels)==4
  for wheel in wheels:
   assert abs(wheel['wheel_radius']-.4)<1e-7;axis=wheel.rotation_euler.to_matrix()@Vector((0,0,1));assert abs(abs(axis.y)-1)<1e-6
 checks.append({'prop':name,'meshes':len(meshes),'bounds':{'min':low,'max':high},'structure':'pass'})
assert not any(o.type in ('CAMERA','LIGHT') for o in set(bpy.data.objects)-before)
report={'result':'pass','checks':checks,'source_sha256':hashlib.sha256((HERE/'props.py').read_bytes()).hexdigest(),'limits':['Structure/material/parent/axis/scale/ground-envelope checks only','No render, animation, camera framing, character contacts or historical replication claim','Not scene commissioning or production release approval']}
(HERE/'props-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps({'props_checked':len(checks),'result':'pass','rendered':False}))
