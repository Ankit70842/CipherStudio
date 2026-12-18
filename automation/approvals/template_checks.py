"""Numeric invariants of fixed commissioned scene mechanisms; not acting ratings."""
import math

def validate(motion,rig,mechanism,times):
    max_joint=0.;max_floor=-1e9
    for t in times:
        pose,_,_=motion.actor(t,rig,mechanism)
        for side in ('L','R'):
            for first,second in [('thigh','shin'),('shin','shoe'),('upper','forearm'),('forearm','hand')]:
                a,angle,scale=pose[first+'_'+side];b=pose[second+'_'+side][0]
                length=math.hypot(*rig['hierarchy'][second+'_'+side][4])*scale;rad=math.radians(angle+90)
                error=math.hypot(a[0]+math.cos(rad)*length-b[0],a[1]+math.sin(rad)*length-b[1]);max_joint=max(max_joint,error)
                if not math.isfinite(error) or error>1e-5:raise ValueError('Broken limb endpoint')
            foot,angle,scale=pose['shoe_'+side]
            if angle!=0 or scale!=1:raise ValueError('Uncommissioned foot rotation')
            _,w,h,anchor,_=rig['hierarchy']['shoe_'+side];lowest=foot[1]+h*(1-anchor[1]);max_floor=max(max_floor,lowest)
            if abs(lowest)>1e-5:raise ValueError('Shoe leaves/crosses floor')
        state=motion.state(mechanism,t)
        values=[c['x'] for c in state['carts']]+list(state['ball'] or [])
        if not all(math.isfinite(x) for x in values):raise ValueError('Nonfinite mechanism state')
        if mechanism=='cart-inertia':
            if abs(state['ball'][0]-(-.35+1.1*max(t,0)))>1e-5:raise ValueError('Ball horizontal inertia changed')
            if t>=1.25 and abs(state['carts'][0]['x']-.75)>1e-5:raise ValueError('Cart did not stop')
        elif mechanism=='cart-force':
            a,b=state['carts']
            if a['x']+.35<b['x']+.35-2.0-1e-5 or state['force']!=(0<t<.8):raise ValueError('Force/mass comparison changed')
        else:raise ValueError('Unsupported mechanism')
    return {'result':'ok','max_joint_error_px':max_joint,'max_floor_y_px':max_floor,'limits':'Fixed template invariants only'}
