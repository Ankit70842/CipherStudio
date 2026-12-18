"""Renderer-independent, deterministic frontal acting study. Pixels, y down.

Source art is unchanged. Limbs use the same source-axis alignment as v1.
No imports from production, no renderer launch, and no writes on import.
"""
import math

FPS, FRAMES = 24, 168

def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)))
    return u*u*(3-2*u)

def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))

def track(t,keys):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:return x+(y-x)*ease(t,a,b)
    return keys[-1][1]

def rotate(v,angle):
    a=math.radians(angle);c,s=math.cos(a),math.sin(a)
    return (v[0]*c-v[1]*s,v[0]*s+v[1]*c)

def point(origin,offset,angle=0):
    v=rotate(offset,angle);return origin[0]+v[0],origin[1]+v[1]

def link(a,b,rest):
    v=(b[0]-a[0],b[1]-a[1])
    return a,math.degrees(math.atan2(v[1],v[0]))-90,math.hypot(*v)/math.hypot(*rest)

def controls(t):
    # Attention leads head; surprise follows the first visible orb movement.
    gaze_x=track(t,[(0,0),(.12,0),(.35,6),(3.95,6),(4.22,8),(5.35,7),(6.1,3),(6.8,0)])
    gaze_y=track(t,[(0,0),(.35,3),(3.95,3),(4.45,-7),(5.4,-7),(6.25,-3),(6.8,0)])
    expression='surprised' if 4.10<=t<5.48 else 'happy' if t>=5.85 else 'neutral'
    blink=1-.94*max(0.,1-abs(t-.52)/.09)-.85*max(0.,1-abs(t-5.7)/.08)
    return {'gaze_x':gaze_x,'gaze_y':gaze_y,'expression':expression,'blink':blink}

def pose(t,rig):
    rx=track(t,[(0,-95),(.35,-95),(.70,-104),(1.35,-53),(1.48,-36),
                (1.95,-38),(2.18,-50),(2.4,-50),(3.2,-47),(3.9,-47),
                (4.28,-57),(4.6,-54),(5.25,-50),(7,-50)])
    ry=track(t,[(0,-210),(.35,-210),(.70,-206),(1.05,-213),(1.35,-205),
                (1.60,-211),(2.1,-205),(2.4,-210),(3.2,-209),(3.9,-209),
                (4.25,-204),(4.65,-212),(5.25,-210),(7,-210)])
    lean=track(t,[(0,0),(.5,0),(.75,2),(1.2,-2),(1.5,2),(2.3,0),
                  (2.65,0),(3.2,-3),(3.95,-3),(4.3,4),(4.8,1),(5.5,0),(7,0)])
    root=(rx,ry);torso=(rx,ry-3)
    head=point(torso,(0,-127),lean)
    ha=lean+track(t,[(0,0),(.28,0),(.7,-4),(2.6,-4),(3.1,-7),(3.95,-7),
                     (4.42,7),(5.1,5),(5.9,-2),(6.7,0),(7,0)])
    state={'pelvis':(root,-lean*.35,1),'torso':(torso,lean,1),'head':(head,ha,1)}
    feet={}
    # Lead foot opens space first. The other foot stays planted until transfer.
    for side,sign,a,b in [('L',1,.75,1.35),('R',-1,1.50,2.10)]:
        u=ease(t,a,b);arc=math.sin(math.pi*u)
        angle=(-7 if side=='L' else 6)*arc
        bottom=max(rotate((x,y),angle)[1] for x in (-27.5,27.5) for y in (-10.56,33.44))
        foot=(-95+sign*27+45*u,-bottom-18*arc)
        hip=point(root,(sign*26,25),-lean*.35)
        knee=lerp(hip,foot,.535)
        state['thigh_'+side]=link(hip,knee,rig['hierarchy']['shin_'+side][4])
        state['shin_'+side]=link(knee,foot,rig['hierarchy']['shoe_'+side][4])
        state['shoe_'+side]=(foot,angle,1)
        feet[side]={'swing':a<t<b,'clearance_px':18*arc,'support':not a<t<b}
    reach=track(t,[(0,0),(2.35,0),(2.92,.84),(3.05,.84),(3.25,1),(4.0,1),(4.62,0),(7,0)])
    press=ease(t,3.28,3.48)*(1-ease(t,3.75,3.95))
    recoil=ease(t,4.0,4.32)*(1-ease(t,4.8,5.35))
    for side,sign in [('R',-1),('L',1)]:
        shoulder=point(torso,(sign*45,-113),lean)
        rest=(rx+sign*56,ry+12)
        if side=='L':
            wrist=lerp(rest,(110,-304.5+3*press),reach)
            # Arc clears console; correction fades before the contact hold.
            wrist=(wrist[0],wrist[1]-20*math.sin(math.pi*reach))
            handangle=-12*math.sin(math.pi*reach)
        else:
            wrist=lerp(rest,(rx-62,ry-50),recoil)
            handangle=8*recoil
        elbow=lerp(shoulder,wrist,.535)
        elbow=(elbow[0]+sign*(3+5*recoil if side=='R' else 3),elbow[1]+4*reach)
        state['upper_'+side]=link(shoulder,elbow,rig['hierarchy']['forearm_'+side][4])
        state['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4])
        state['hand_'+side]=(wrist,handangle,1)
    return state,head,ha,press,feet

def snapshot(rig):
    frames=[]
    for i in range(FRAMES):
        t=i/FPS;state,head,ha,press,feet=pose(t,rig)
        frames.append({'frame':i+1,'time':t,'parts':state,'controls':controls(t),'press':press,'feet':feet,
                       'button_palm_target':[110,-290.5+3*press]})
    return {'schema':'cipher-hybrid-motion-1','units':'pixels; x right, y down; angles degrees',
            'fps':FPS,'frame_count':FRAMES,'contact_window':[3.3,3.7],
            'swing_windows':{'L':[.75,1.35],'R':[1.5,2.1]},'frames':frames}
