"""Canonical cutout actor; reused bind axes, new isolated costumes/pull pose."""
import bpy,math
from mathutils import Matrix
from helpers import art
from actor_motion import pose as base_pose,rotate,link,lerp,ease,CENTER

def key(ob,paths,frame):
 for path in paths:ob.keyframe_insert(data_path=path,frame=frame)

def pose(u,rig,role,action,lower=False):
 tr,head,ha,d=base_pose(u,rig,role,'present',False)
 if action=='pull':
  tr,head,ha,d=base_pose(u,rig,role,'idle',False)
  strain=math.sin(math.pi*u)**2
  for side in ('L','R'):
   j=d['joints'][side];wrist=(CENTER+70+(6 if side=='L' else 0),-220+(16 if side=='R' else 0)-4*strain)
   elbow=lerp(j['shoulder'],wrist,.535)
   tr['upper_'+side]=link(j['shoulder'],elbow,rig['hierarchy']['forearm_'+side][4]);tr['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4]);tr['hand_'+side]=(wrist,0,1)
   j.update(elbow=elbow,wrist=wrist)
 return tr,head,ha,d

def actor_build(role,rig,palette,hat=None):
    obs={};order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head']
    for i,name in enumerate(order):
        _,w,h,anchor,_=rig['hierarchy'][name];o=art(role+' '+name,w,h,anchor,name+'.png',-.001*i);obs[name]=o
        child={'thigh':'shin','shin':'shoe','upper':'forearm','forearm':'hand'}.get(name.split('_')[0])
        if child:
            rest=rig['hierarchy'][child+'_'+name.split('_')[1]][4];o.data.transform(Matrix.Rotation(math.pi/2-math.atan2(rest[1],rest[0]),4,'Y'))
        if name!='head':
            color=palette['legs'] if name.startswith(('thigh','shin','pelvis')) else palette['hands'] if name.startswith('hand') else (.035,.05,.06) if name.startswith('shoe') else palette['body']
            n=o.data.materials[0].node_tree.nodes;l=o.data.materials[0].node_tree.links;tex=next(v for v in n if v.type=='TEX_IMAGE');em=next(v for v in n if v.type=='EMISSION');bw=n.new('ShaderNodeRGBToBW');ramp=n.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position=.008;ramp.color_ramp.elements[0].color=(.012,.02,.025,1);ramp.color_ramp.elements[1].position=.034;ramp.color_ramp.elements[1].color=(*color,1)
            l.new(tex.outputs['Color'],bw.inputs[0]);l.new(bw.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],em.inputs['Color'])
    eyes={name:art(role+' eyes '+name,92,28,(.5,.5),'eyes_'+name+'.png',-.04) for name in ('neutral','surprised','happy')}
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.70,depth=.55)
    helmet=bpy.context.object;helmet.name=role+' period inspired cap';helmet.hide_render=hat is None
    material=bpy.data.materials.new(role+' cap');material.diffuse_color=(.025,.035,.05,1);helmet.data.materials.append(material)
    return dict(parts=obs,eyes=eyes,helmet=helmet)

def actor_apply(a,rig,u,action,cx,frame,lower=False,scale=1.,y=-1.3,z=0.):
    role="left"
    tr,head,ha,d=pose(u,rig,role,action,lower)
    for name,(xy,angle,part_scale) in tr.items():
        o=a['parts'][name];o.location=(cx+(xy[0]-CENTER)/100*scale,y,-xy[1]/100*scale+z);o.rotation_euler.y=math.radians(angle);o.scale=(scale,scale,scale*part_scale);key(o,('location','rotation_euler','scale'),frame)
    gaze=rotate((d['gaze_x'],-63),ha)
    for name,o in a['eyes'].items():
        o.location=(cx+(head[0]+gaze[0]-CENTER)/100*scale,y,-(head[1]+gaze[1])/100*scale+z);o.rotation_euler.y=math.radians(ha);o.scale=(scale,scale,scale);o.hide_render=name!=('surprised' if action=='lift' and d['lift']>.4 else 'neutral');key(o,('location','rotation_euler','hide_render'),frame)
    o=a['helmet'];o.location=(cx+(head[0]-CENTER)/100*scale,y-.08,-head[1]/100*scale+1.32*scale+z);o.scale=(scale,)*3;key(o,('location','scale'),frame)
    return {side:(cx+(j['wrist'][0]-CENTER)/100*scale,y,-(j['wrist'][1]+14)/100*scale+z) for side,j in d['joints'].items()}
