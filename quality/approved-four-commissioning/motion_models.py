"""Reusable illustrative physics contracts, not measured film/geophysical predictions."""
import math

def positive(value,name):
    if type(value) not in (int,float) or not math.isfinite(value) or value<=0:raise ValueError(name)
    return value

def stop_state(t,duration,speed=1.,mass=1.):
    """Smooth velocity decrease: fixed momentum change, duration controls average force.

    Named units must be consistent; defaults are arbitrary illustration units.
    No claim about Spider-Man, train specifications or web material strength.
    """
    positive(duration,'duration');positive(speed,'speed');positive(mass,'mass')
    if type(t) not in (int,float) or not math.isfinite(t) or t<0:raise ValueError('time')
    u=min(1.,t/duration)
    v=speed*(1-3*u*u+2*u*u*u)
    acceleration=speed/duration*(-6*u+6*u*u) if t<duration else 0.
    return {'x':speed*duration*(u-u**3+.5*u**4),'velocity':v,'force':mass*acceleration,
            'momentum':mass*v,'average_stopping_force':-mass*speed/duration,
            'scope':'Illustrative net braking force; contact/strength/energy dissipation not solved'}

def rotation_stop_initial(latitude,radius=1.,omega=1.,gravity=1.):
    """Initial instant of a fictional ground-only stop; no subsequent trajectory.

    Rotation axis +z; longitude zero. Free marker retains tangential velocity.
    Radius/omega/gravity are illustrative, not Earth measurements or forecasts.
    """
    for value,name in ((radius,'radius'),(omega,'omega'),(gravity,'gravity')):positive(value,name)
    if type(latitude) not in (int,float) or not math.isfinite(latitude) or not -90<=latitude<=90:raise ValueError('latitude')
    a=math.radians(latitude);position=(radius*math.cos(a),0.,radius*math.sin(a))
    velocity=(0.,omega*position[0],0.);down=tuple(-gravity*x/radius for x in position)
    return {'position':position,'ground_velocity_before':velocity,'ground_velocity_after':(0.,0.,0.),
            'free_velocity_after':velocity,'gravity':down,'scope':'Fictional t=0 initial condition only; no long-term geophysical/flight model'}
