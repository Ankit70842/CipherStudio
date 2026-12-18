"""Independent projected joint/support checks of the fixed actor, without Blender."""
import ast,importlib.util,math
from pathlib import Path
def validate(prod,rig,topic,plan):
 prod=Path(prod)
 spec=importlib.util.spec_from_file_location('approved_actor_motion_check',prod/'actor_motion.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 tree=ast.parse((prod/'actor.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pose')
 scope=dict(base_pose=m.pose,math=math,link=m.link,lerp=m.lerp,ease=m.ease,rotate=m.rotate,CENTER=m.CENTER)
 exec(compile(ast.Module(body=[node],type_ignores=[]),str(prod/'actor.py'),'exec'),scope)
 maximum=slide=bend=0.;count=0
 for shot in plan['shots']:
  length=round(shot['end']*24)-round(shot['start']*24)
  if length<1:raise ValueError('Empty motion interval')
  for i in range(length):
   tr,head,angle,d=scope['pose'](i/max(1,length-1),rig,'left','pull' if topic=='spiderman-train-stop' else 'present')
   for side,j in d['joints'].items():
    for part,child,target in [('thigh','shin','knee'),('shin','shoe','foot'),('upper','forearm','elbow'),('forearm','hand','wrist')]:
     a,b,c=tr[part+'_'+side];maximum=max(maximum,math.dist(m.endpoint(a,b,c,rig['hierarchy'][child+'_'+side][4]),j[target]))
    slide=max(slide,math.dist(j['foot'],(m.CENTER+(-30 if side=='R' else 30),m.GROUND)))
    knee=m.lerp(j['hip'],j['foot'],.535);bend=max(bend,math.dist(j['knee'],knee))
   count+=1
 if max(maximum,slide,bend)>1e-5:raise ValueError('Joint/support/bend check failed')
 return {'result':'ok','frames':count,'max_joint_error_px':maximum,'support_slide_px':slide,'knee_lateral_deviation_px':bend,
  'limits':'Projected frontal articulation and fixed planted support; not complete biomechanics or web strength simulation'}
