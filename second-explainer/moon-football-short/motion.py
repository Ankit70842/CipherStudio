"""Original frontal acting and matched-launch physics. Stdlib, no renderer.
Physical coordinates are separate from anisotropic illustrative drawing.
"""
import math
FPS=24;G_MOON=1.62;G_EARTH=9.81;BALL_VX=8.;BALL_VZ=2.;BALL_LAUNCH_HEIGHT=.11
T_MOON=2*BALL_VZ/G_MOON;T_EARTH=2*BALL_VZ/G_EARTH
MOON_RANGE=BALL_VX*T_MOON;WORLD_X_MIN=-.44;WORLD_X_MAX=1.65
WORLD_Z_SCALE=2.2;BALL_RADIUS=.24;GROUND_FOOT_Y=-33.44
CENTER=-135.;KICKER_X=-1.505;KEEPER_X=1.5
KEEPER_JUMP_START=.95;KEEPER_TAKEOFF_VZ=1.6

def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)));return u*u*(3-2*u)
def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))
def rotate(v,a):
    r=math.radians(a);return v[0]*math.cos(r)-v[1]*math.sin(r),v[0]*math.sin(r)+v[1]*math.cos(r)
def link(a,b,rest):
    x,y=b[0]-a[0],b[1]-a[1];return a,math.degrees(math.atan2(y,x))-90,math.hypot(x,y)/math.hypot(*rest)
def reconstruct_endpoint(anchor,angle,scale,rest):
    d=rotate((0,math.hypot(*rest)*scale),angle);return anchor[0]+d[0],anchor[1]+d[1]
def ball_position(t,g=G_MOON):
    t=max(0.,min(t,2*BALL_VZ/g))
    return BALL_VX*t,BALL_LAUNCH_HEIGHT+BALL_VZ*t-.5*g*t*t
def ball_world_position(t,g=G_MOON):
    x,z=ball_position(t,g)
    return WORLD_X_MIN+x/MOON_RANGE*(WORLD_X_MAX-WORLD_X_MIN),BALL_RADIUS+(z-BALL_LAUNCH_HEIGHT)*WORLD_Z_SCALE
def keeper_jump_height(t,g=G_MOON):
    j=max(0.,t-KEEPER_JUMP_START);return max(0.,KEEPER_TAKEOFF_VZ*j-.5*g*j*j)
def keeper_landing_time(g=G_MOON):return KEEPER_JUMP_START+2*KEEPER_TAKEOFF_VZ/g
def keeper_velocity(t,g=G_MOON):
    return KEEPER_TAKEOFF_VZ-g*(t-KEEPER_JUMP_START) if KEEPER_JUMP_START<t<keeper_landing_time(g) else 0.
def kicker_foot(t):
    rest=(CENTER+30,GROUND_FOOT_Y);back=(CENTER+3,GROUND_FOOT_Y-28)
    contact=(CENTER+55,GROUND_FOOT_Y);follow=(CENTER+61,GROUND_FOOT_Y-15)
    if t<-.28:return lerp(rest,back,ease(t,-.75,-.28))
    if t<=0:return lerp(back,contact,ease(t,-.28,0))
    if t<.12:return lerp(contact,follow,ease(t,0,.12))
    return lerp(follow,rest,ease(t,.12,.72))
def action_clock(shot,local):
    u=max(0.,min(1.,local/(shot['end']-shot['start'])))
    return {'hook':-.75+3.45*u,'outcome':.3+1.6*u,'setup':-.85,
            'compare':-.35+3.15*u,'return':.05+2.8*u,
            'jump':.55+2.5*u,'arrival':2.+.66*u,'payoff':2.6+.9*u}[shot['id']]
def actor(t,rig,role='kicker',jump=True):
    keeper=role=='keeper';lift=keeper_jump_height(t)*WORLD_Z_SCALE if keeper and jump else 0.
    prepare=ease(t,.58,.82)*(1-ease(t,.82,.95)) if keeper and jump else 0.
    land=keeper_landing_time();absorb=ease(t,land,land+.12)*(1-ease(t,land+.12,land+.45)) if keeper and jump else 0.
    crouch=12*prepare+14*absorb;shift=0. if keeper else -5*ease(t,-.75,-.28)*(1-ease(t,.12,.8))
    root=(CENTER+shift,-210-100*lift+crouch);tr={'pelvis':(root,0,1),'torso':((root[0],root[1]-3),0,1)}
    ball=ball_world_position(t);attention=min(1.,max(0.,(ball[1]-.24)/2.7))
    ha=(3 if keeper else -3)*attention;head=(root[0],root[1]-130);tr['head']=(head,ha,1)
    joints={};raise_arms=ease(t,.7,1.12)*(1-ease(t,land,land+.4)) if keeper and jump else 0.
    for side,sign in [('R',-1),('L',1)]:
        hip=(root[0]+sign*26,root[1]+25);foot=(CENTER+sign*30,GROUND_FOOT_Y-100*lift)
        if not keeper and side=='L':foot=kicker_foot(t)
        knee=lerp(hip,foot,.535)
        tr['thigh_'+side]=link(hip,knee,rig['hierarchy']['shin_'+side][4])
        tr['shin_'+side]=link(knee,foot,rig['hierarchy']['shoe_'+side][4]);tr['shoe_'+side]=(foot,0,1)
        shoulder=(root[0]+sign*45,root[1]-116);rest=(root[0]+sign*56,root[1]+12)
        wrist=lerp(rest,(root[0]+sign*65,root[1]-190),raise_arms)
        if not keeper:
            swing=ease(t,-.7,0)*(1-ease(t,.12,.85));wrist=(wrist[0]+sign*7*swing,wrist[1]-14*swing)
        elbow=lerp(shoulder,wrist,.535);elbow=(elbow[0]+sign*2*(1-raise_arms),elbow[1])
        tr['upper_'+side]=link(shoulder,elbow,rig['hierarchy']['forearm_'+side][4])
        tr['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4]);tr['hand_'+side]=(wrist,0,1)
        joints[side]={'hip':hip,'knee':knee,'foot':foot,'shoulder':shoulder,'elbow':elbow,'wrist':wrist}
    return tr,head,ha,{'lift':lift,'joints':joints,'gaze_x':-5 if keeper else 5,'gaze_y':-3*attention}
def numeric_review(rig):
    worst=0.;floor=0.;slide=0.;last=None
    for i in range(901):
        t=-1+i/200
        for role in ('kicker','keeper'):
            tr,head,angle,d=actor(t,rig,role)
            for side,j in d['joints'].items():
                for part,child,a,b in [('thigh','shin','hip','knee'),('shin','shoe','knee','foot'),('upper','forearm','shoulder','elbow'),('forearm','hand','elbow','wrist')]:
                    p,ang,sc=tr[part+'_'+side];q=reconstruct_endpoint(p,ang,sc,rig['hierarchy'][child+'_'+side][4])
                    worst=max(worst,math.dist(q,j[b]))
                floor=max(floor,j['foot'][1]+33.44)
            if role=='kicker':
                foot=d['joints']['R']['foot'];last=foot if last is None else last;slide=max(slide,math.dist(last,foot))
    toe=KICKER_X+(kicker_foot(0)[0]-CENTER+27.5)/100
    contact=abs(toe-(WORLD_X_MIN-BALL_RADIUS))*100
    clearance=keeper_jump_height(T_MOON)*WORLD_Z_SCALE-2*BALL_RADIUS
    errors=[]
    if worst>1e-5:errors.append('joint reconstruction')
    if floor>1e-5:errors.append('shoe floor penetration')
    if slide>1e-5:errors.append('support foot slide')
    if contact>1e-5:errors.append('release toe contact')
    if clearance<=0 or keeper_velocity(T_MOON)>=0:errors.append('arrival clearance/descent')
    return dict(result='fail' if errors else 'ok',errors=errors,max_joint_error_px=worst,max_floor_penetration_px=floor,max_support_slide_px=slide,release_contact_error_px=contact,keeper_arrival_clearance_world=clearance,limits='Source kinematics only; visual acting and encoded fidelity require actual review')
