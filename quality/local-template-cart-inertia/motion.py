"""Bounded cart mechanisms and a frontal Cipher demonstration actor.
No generative code. Distances/time scales are illustrative, not measurements.
"""
import math

def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)));return u*u*(3-2*u)
def lerp(a,b,u):return tuple(x+(y-x)*u for x,y in zip(a,b))
def link(a,b,rest):
    x,y=b[0]-a[0],b[1]-a[1];return a,math.degrees(math.atan2(y,x))-90,math.hypot(x,y)/math.hypot(*rest)

def cart_inertia(t):
    # Constant cart/ball speed before braking; smooth deceleration of cart.
    speed=1.1;start=.75;duration=.5
    if t<=start:cart=-.35+speed*max(t,0)
    elif t<start+duration:
        u=(t-start)/duration;cart=-.35+speed*start+speed*duration*(u-u**3+.5*u**4)
    else:cart=-.35+speed*(start+.5*duration)
    ball=-.35+speed*max(t,0)
    # Solve when the unattached ball reaches the front edge of the tray.
    lo,hi=1.,2.
    for _ in range(30):
        mid=(lo+hi)/2;cx=-.35+speed*(start+.5*duration)
        if -.35+speed*mid-cx>.48:hi=mid
        else:lo=mid
    off=(lo+hi)/2
    height=2.75 if t<=off else max(.25,2.75-3*(t-off)**2)
    return {'carts':[{'x':cart,'y':0,'heavy':False}],'ball':(ball,0,height),'force':False,'clock':t,'off_time':off}

def cart_force(t):
    stop=.8
    carts=[]
    for acceleration,y,heavy in [(1.4,0,False),(.5,1.25,True)]:
        elapsed=max(t,0)
        distance=.5*acceleration*elapsed**2 if elapsed<=stop else .5*acceleration*stop**2+acceleration*stop*(elapsed-stop)
        carts.append({'x':-.35+distance+(2.0 if heavy else 0),'y':y,'heavy':heavy})
    return {'carts':carts,'ball':None,'force':0<t<stop,'clock':t}

def state(mechanism,t):
    if mechanism=='cart-inertia':return cart_inertia(t)
    if mechanism=='cart-force':return cart_force(t)
    raise ValueError('Unsupported scene mechanism')

def action_clock(shot,local):
    u=max(0,min(1,local/(shot['end']-shot['start'])));mode=shot['id']
    return {'hook':0,'outcome':2*u,'contact':.65+.65*u,'forces':.1+.65*u,
            'mass':.4+1.5*u,'release':.65+.65*u,'coast':1.3+.6*u,'finish':2*u}[mode]

def actor(t,rig,mechanism):
    root=(-135,-210);tr={'pelvis':(root,0,1),'torso':((-135,-213),0,1)}
    head=(-135,-340);tr['head']=(head,-3*ease(t,0,.6),1)
    for side,sign in [('R',-1),('L',1)]:
        hip=(-135+sign*26,-185);foot=(-135+sign*30,-33.44);knee=lerp(hip,foot,.535)
        tr['thigh_'+side]=link(hip,knee,rig['hierarchy']['shin_'+side][4]);tr['shin_'+side]=link(knee,foot,rig['hierarchy']['shoe_'+side][4]);tr['shoe_'+side]=(foot,0,1)
        shoulder=(-135+sign*45,-326);rest=(-135+sign*56,-198)
        # One restrained presenting gesture toward the active mechanism.
        present=.85*ease(t,0,.35)*(1-ease(t,1.4,1.9)) if side=='L' else .15*ease(t,1,1.5)
        wrist=lerp(rest,(-43 if side=='L' else -182,-287 if side=='L' else -240),present)
        elbow=lerp(shoulder,wrist,.535);elbow=(elbow[0]+sign*3,elbow[1])
        tr['upper_'+side]=link(shoulder,elbow,rig['hierarchy']['forearm_'+side][4]);tr['forearm_'+side]=link(elbow,wrist,rig['hierarchy']['hand_'+side][4]);tr['hand_'+side]=(wrist,0,1)
    return tr,head,-3*ease(t,0,.6)
