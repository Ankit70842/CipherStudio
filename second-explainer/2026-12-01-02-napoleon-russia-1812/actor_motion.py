"""Frontal Cipher acting for an original historical reconstruction.
Illustrative prop dimensions; two soldiers do not assert historical crew size.
"""
import math
CENTER=-135.;GROUND=-33.44;SOLDIER_X=6.05;HANDLE_X=5.15;HANDLE_Z=1.5
FPS=24
def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)));return u*u*(3-2*u)
def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))
def rotate(v,a):
    r=math.radians(a);return v[0]*math.cos(r)-v[1]*math.sin(r),v[0]*math.sin(r)+v[1]*math.cos(r)
def link(a,b,rest):
    x,y=b[0]-a[0],b[1]-a[1];return a,math.degrees(math.atan2(y,x))-90,math.hypot(x,y)/math.hypot(*rest)
def endpoint(anchor,angle,scale,rest):
    d=rotate((0,math.hypot(*rest)*scale),angle);return anchor[0]+d[0],anchor[1]+d[1]
def lift_state(u,lower=False):
    if lower:
        lift=.8*(1-ease(u,.25,.8));grasp=1.;crouch=35*(1-lift/.8)
    else:
        grasp=ease(u,.08,.32);lift=.8*ease(u,.43,.85);crouch=35*ease(u,.04,.25)*(1-lift/.8)
    return dict(lift=lift,grasp=grasp,crouch=crouch)
def pose(u,rig,role='left',action='present',lower=False):
    sign=1 if role=='left' else -1
    lift=lift_state(u,lower) if action=='lift' else dict(lift=0.,grasp=0.,crouch=0.)
    root=(CENTER-sign*3*lift['grasp'],-210+lift['crouch'])
    tr={'pelvis':(root,0,1),'torso':((root[0],root[1]-3),0,1)}
    head=(root[0],root[1]-130);ha=-sign*3*ease(u,.15,.65);tr['head']=(head,ha,1);joints={}
    for side,s in [('R',-1),('L',1)]:
        hip=(root[0]+s*26,root[1]+25);foot=(CENTER+s*30,GROUND);knee=lerp(hip,foot,.535)
        tr['thigh_'+side]=link(hip,knee,rig['hierarchy']['shin_'+side][4]);tr['shin_'+side]=link(knee,foot,rig['hierarchy']['shoe_'+side][4]);tr['shoe_'+side]=(foot,0,1)
        shoulder=(root[0]+s*45,root[1]-116);rest=(root[0]+s*56,root[1]+12);wrist=rest
        inner=(s==sign)
        if action=='lift' and inner:
            # Wrist endpoint +14px gives the hand-palm contact at the handle.
            target=(CENTER+sign*(SOLDIER_X-HANDLE_X)*100,-(HANDLE_Z+lift['lift'])*100-14)
            wrist=lerp(rest,target,lift['grasp'])
        elif action in ('radio','draw') and inner:
            press=ease(u,.32,.4)*(1-ease(u,.6,.7))
            target=(CENTER+95,-265+3.5*press if action=='radio' else -254)
            amount=ease(u,.06,.3)*(1-.15*ease(u,.78,1));wrist=lerp(rest,target,amount)
        elif inner and action=='present':
            wrist=lerp(rest,(root[0]+s*87,root[1]-65),.75*ease(u,.1,.4)*(1-ease(u,.72,1)))
        elbow=lerp(shoulder,wrist,.535);elbow=(elbow[0]+s*2,elbow[1])
        tr['upper_'+side]=link(shoulder,elbow,rig['hierarchy']['forearm_'+side][4]);tr['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4]);tr['hand_'+side]=(wrist,0,1)
        joints[side]=dict(hip=hip,knee=knee,foot=foot,shoulder=shoulder,elbow=elbow,wrist=wrist)
    return tr,head,ha,dict(**lift,joints=joints,gaze_x=sign*5)
def review(rig):
    joint=slide=contact=floor=0.;errors=[]
    for lower in (False,True):
        for i in range(241):
            u=i/240
            for role in ('left','right'):
                tr,head,ha,d=pose(u,rig,role,'lift',lower);sgn=1 if role=='left' else -1
                for side,j in d['joints'].items():
                    for part,child,target in [('thigh','shin','knee'),('shin','shoe','foot'),('upper','forearm','elbow'),('forearm','hand','wrist')]:
                        a,b,c=tr[part+'_'+side];joint=max(joint,math.dist(endpoint(a,b,c,rig['hierarchy'][child+'_'+side][4]),j[target]))
                    floor=max(floor,j['foot'][1]+33.44);slide=max(slide,math.dist(j['foot'],(CENTER+(-30 if side=='R' else 30),GROUND)))
                if d['grasp']==1:
                    wrist=d['joints']['L' if role=='left' else 'R']['wrist'];cx=-SOLDIER_X if role=='left' else SOLDIER_X
                    palm=(cx+(wrist[0]-CENTER)/100,-(wrist[1]+14)/100)
                    contact=max(contact,math.dist(palm,(-sgn*HANDLE_X,HANDLE_Z+d['lift']))*100)
                if d['lift']>0 and d['grasp']<1:errors.append('prop moves before grasp')
    if joint>1e-5:errors.append('joint contact')
    if contact>1e-5:errors.append('grasp contact')
    if floor>1e-5 or slide>1e-5:errors.append('support floor/slide')
    return dict(result='fail' if errors else 'ok',errors=errors,max_joint_error_px=joint,max_palm_error_px=contact,max_floor_penetration_px=floor,max_support_slide_px=slide,limits='Source frontal projected articulation, not measured human biomechanics or encoded acting approval')
