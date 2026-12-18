"""Deterministic recoil in a short local co-moving illustrative frame.

Massless limb articulation around a point-body mass approximation. Relative
mass units are illustrative, not claimed measurements of a real astronaut.
World distances are drawing units, not a real human scale. No external force.
"""
import math
FPS,FRAMES=24,168
MASS_ACTOR,MASS_BALL=80.,4.

def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)));return u*u*(3-2*u)

def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))

def rotate(v,a):
    a=math.radians(a);return v[0]*math.cos(a)-v[1]*math.sin(a),v[0]*math.sin(a)+v[1]*math.cos(a)

def link(a,b,rest):
    x,y=b[0]-a[0],b[1]-a[1]
    return a,math.degrees(math.atan2(y,x))-90,math.hypot(x,y)/math.hypot(*rest)

def dynamics(t,release):
    duration=.65;start=release-duration
    speed=(3.2+.15)/(7-release+.5*duration)
    if t<=start:travel=velocity=accel=0.
    elif t<release:
        u=(t-start)/duration
        travel=speed*duration*(.5*u-math.sin(math.pi*u)/(2*math.pi))
        velocity=speed*.5*(1-math.cos(math.pi*u))
        accel=speed*math.pi/(2*duration)*math.sin(math.pi*u)
    else:travel=speed*(.5*duration+t-release);velocity=speed;accel=0.
    ratio=MASS_BALL/MASS_ACTOR
    return {'actor_x':-.85-ratio*travel,'ball_x':-.15+travel,
            'actor_vx':-ratio*velocity,'ball_vx':velocity,
            'contact_force':MASS_BALL*accel,'contact':t<=release,
            'momentum':MASS_ACTOR*(-ratio*velocity)+MASS_BALL*velocity}

def pose(t,rig,release):
    d=dynamics(t,release);rx=d['actor_x']*100;ry=-210
    # Relaxed free-floating legs; no ground plant or repeated propulsion.
    state={'pelvis':((rx,ry),0,1),'torso':((rx,ry-3),0,1)}
    ha=-4*ease(t,release-.5,release)+5*ease(t,release+.15,release+.6)*(1-ease(t,release+1.5,release+2.2))
    head=(rx,ry-130);state['head']=(head,ha,1)
    for side,sign in [('R',-1),('L',1)]:
        hip=(rx+sign*26,ry+25);foot=(rx+sign*29,ry+178+(0 if side=='R' else -10))
        knee=lerp(hip,foot,.535)
        state['thigh_'+side]=link(hip,knee,rig['hierarchy']['shin_'+side][4])
        state['shin_'+side]=link(knee,foot,rig['hierarchy']['shoe_'+side][4])
        state['shoe_'+side]=(foot,sign*4,1)
        shoulder=(rx+sign*45,ry-116)
        surface=(d['ball_x']*100+sign*22,-280+math.sqrt(30**2-22**2))
        grip=(surface[0],surface[1]-14)
        release_blend=ease(t,release+.02,release+.95)
        # Freeze the departing contact target, never drag the released ball.
        if t>release:
            at_release=dynamics(release,release)['ball_x']*100
            grip=(at_release+sign*22,surface[1]-14)
        wrist=lerp(grip,(rx+sign*58,ry-4),release_blend)
        elbow=lerp(shoulder,wrist,.535);elbow=(elbow[0]+sign*3,elbow[1])
        state['upper_'+side]=link(shoulder,elbow,rig['hierarchy']['forearm_'+side][4])
        state['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4])
        state['hand_'+side]=(wrist,0,1)
    return state,head,ha,d

def snapshot(rig,release):
    frames=[]
    for i in range(FRAMES):
        t=i/FPS;state,head,ha,d=pose(t,rig,release)
        frames.append({'frame':i+1,'time':t,'parts':state,'dynamics':d,'ball_center_px':[d['ball_x']*100,-280]})
    return {'schema':'astronaut-hybrid-contact-1','fps':FPS,'frame_count':FRAMES,'release_time':release,
            'mass_units':{'actor':MASS_ACTOR,'ball':MASS_BALL},'ball_radius_px':30,'frames':frames,
            'limits':'Massless articulated limbs; approximate point-body COM, local co-moving frame; arbitrary drawing units.'}
