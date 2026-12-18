"""Five-second controlled thruster-hop study, preserving accepted art/pivots.

This is a frontal 2.5D performance, not a claim of a new three-dimensional rig.
Root translation drives the action. Ground contact is solved in screen space;
leg foreshortening represents flexion in depth instead of sideways knee splay.
"""
from flight_scene import FlightMovie, ROOT, v3, np, Image, ImageDraw, W, H, FPS, S, rect, line, ellipse, font, blit
import json, math

DURATION=5.0
# time, pelvis height, vertical velocity. Positive screen Y points down.
# Continuous first derivative; launch/landing preserve incoming velocity.
HEIGHT=[(0,635,0),(.36,640,24),(.72,666,0),(.98,625,-245),
        (1.42,489,-280),(1.92,425,0),(2.40,470,170),
        (2.91,625,290),(3.20,670,0),(3.58,642,-90),
        (4.05,638,8),(4.65,635,0),(5,635,0)]

def curve(t,points):
    if t<=points[0][0]:return points[0][1]
    if t>=points[-1][0]:return points[-1][1]
    for (a,x,dx),(b,y,dy) in zip(points,points[1:]):
        if a<=t<=b:
            u=(t-a)/(b-a);dt=b-a
            return (2*u**3-3*u*u+1)*x+(u**3-2*u*u+u)*dt*dx+(-2*u**3+3*u*u)*y+(u**3-u*u)*dt*dy

def channel(t,points):
    """Monotone Hermite tangents; extrema stop, passing poses do not."""
    nodes=[]
    for i,(at,value) in enumerate(points):
        slope=0
        if 0<i<len(points)-1:
            p,q=points[i-1],points[i+1]
            l=(value-p[1])/(at-p[0]);r=(q[1]-value)/(q[0]-at)
            if l*r>0:slope=2*l*r/(l+r)
        nodes.append((at,value,slope))
    return curve(t,nodes)

def stretch_link(origin,base_offset,target):
    """Affine segment projection, mapping the original child pivot exactly.

    Width remains constant; only length along the segment is foreshortened.
    No artwork or approved local pivot coordinates are changed.
    """
    base=np.asarray(base_offset,float);dest=np.asarray(target,float)-origin
    theta=math.atan2(dest[1],dest[0])-math.atan2(base[1],base[0])
    unit=base/np.linalg.norm(base);factor=np.linalg.norm(dest)/np.linalg.norm(base)
    projection=np.eye(2)+(factor-1)*np.outer(unit,unit)
    out=v3.mat(*origin,math.degrees(theta));out[:2,:2]=out[:2,:2]@projection
    return out

class BodyMovie(FlightMovie):
    def __init__(self):
        super().__init__();self.duration=DURATION
        self.timing={'duration':DURATION,'shots':[{'id':'coordinated-thruster-hop','start':0,'end':DURATION}]}
        self.shots=self.timing['shots']

    def signals(self,t):
        y=curve(t,HEIGHT)
        # Body phases are staggered purposefully; no repeating idle loops.
        lean=channel(t,[(0,0),(.42,2),(.76,5),(1.13,-2),(1.9,0),(2.60,-2),(3.27,5),(3.68,-1),(4.5,0),(5,0)])
        head=channel(t,[(0,0),(.22,-3),(.63,-5),(1.24,2),(1.92,0),(2.52,3),(3.34,-4),(3.9,1),(4.5,0),(5,0)])
        arms=channel(t,[(0,9),(.4,13),(.79,30),(1.10,7),(1.8,12),(2.47,18),(3.28,38),(3.76,17),(4.5,9),(5,9)])
        elbows=channel(t,[(0,8),(.52,16),(.84,35),(1.25,12),(2.3,13),(3.38,39),(3.91,15),(4.5,8),(5,8)])
        power=channel(t,[(0,0),(.65,.1),(.95,1),(1.5,.78),(1.95,.45),(2.4,.22),(2.71,.55),(2.91,.7),(3.14,0),(5,0)])
        # Pelvis drift stays inside the support polygon while planted.
        x=265+channel(t,[(0,0),(.73,-3),(.98,0),(1.6,4),(2.3,5),(2.91,0),(3.24,-3),(4.4,0),(5,0)])
        return x,y,lean,head,arms,elbows,power

    def pose(self,t):
        x,y,lean,head,arms,elbows,_=self.signals(t)
        tr={'root':v3.mat(x,y)}
        rotations={'torso':lean,'head':head,'upper_R':arms,'upper_L':-arms*.92,
                   'forearm_R':-elbows,'forearm_L':elbows*.9,'hand_R':-5,'hand_L':5}
        for name,spec in v3.SPECS.items():
            tr[name]=tr[spec[0]]@v3.mat(*spec[4],rotations.get(name,0))
        # Feet stay planted until extension completes, then share the same
        # airborne translation; ground contact precedes absorption/recovery.
        if t<=.98 or t>=2.91:ankle_y=826
        else:
            # Retraction peaks after takeoff, relaxes before contact.
            tuck=channel(t,[(.98,0),(1.43,14),(1.95,19),(2.50,5),(2.91,0)])
            ankle_y=y+201-tuck
        knee_depth=channel(t,[(0,2),(.72,10),(.98,1),(1.8,5),(2.91,1),(3.20,11),(4.25,2),(5,2)])
        for side,sign in [('R',-1),('L',1)]:
            hip=np.array([x+sign*26,y+25])
            ankle=np.array([265+sign*26 if t<=.98 or t>=2.91 else x+sign*26,ankle_y])
            knee=hip+(ankle-hip)*.535+np.array([sign*knee_depth,0])
            tr['thigh_'+side]=stretch_link(hip,v3.SPECS['shin_'+side][4],knee)
            tr['shin_'+side]=stretch_link(knee,v3.SPECS['shoe_'+side][4],ankle)
            toe=channel(t,[(0,0),(.83,0),(.98,7),(1.25,10),(2.45,5),(2.91,0),(5,0)])
            tr['shoe_'+side]=v3.mat(*ankle,sign*toe)
        # Gaze prepares the landing before hips and arms respond.
        gaze_y=channel(t,[(0,0),(.25,-3),(1.9,-1),(2.50,5),(3.1,3),(3.8,0),(5,0)])
        tr['eyes']=tr['head']@v3.mat(1,-63+gaze_y)
        blink=1-.94*v3.pulse(t,3.04,3.08,3.12,3.18)
        return tr,blink,'neutral',0,0

    def graphics(self,t):
        im=self.sky.copy();d=ImageDraw.Draw(im)
        for x,y,w in [(0,690,70),(75,725,65),(410,700,58),(478,657,62)]:
            rect(d,(x,y,x+w,860),'#334d5c',2)
            for at in (y+20,y+52):line(d,[(x+12,at),(x+w-12,at)],'#496571',2)
        rect(d,(0,860,540,960),'#263c49');line(d,[(0,860),(540,860)],'#79919a',3)
        ellipse(d,(182,849,348,873),fill='#142c38',outline='#4e8e9b',width=2)
        x,y,*_=self.signals(t);width=45+40*max(0,min(1,(y-425)/245))
        ellipse(d,(265-width,856,265+width,867),fill='#17333f')
        return im

    def character(self,t):
        tr,blink,expression,_,_=self.pose(t);power=self.signals(t)[-1]
        if t<=.98 or t>=2.91:power=0
        im=Image.new('RGBA',(W,H))
        for side in ('R','L'):
            boot=tr['shoe_'+side]
            # Both jets drive the same vertical trajectory, no sideways brake.
            self.jet(im,(boot@np.array([0,35,1]))[:2],[0,1],power,t)
        order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
               'upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']
        for name in order:
            if name=='eyes':art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            else:art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            blit(im,art,matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return im

def preview():
    movie=BodyMovie();out=ROOT/'review/body-v2';out.mkdir(parents=True,exist_ok=True)
    times=[0,.72,1.05,1.7,2.65,2.91,3.20,4.65]
    sheet=Image.new('RGB',(1080,960))
    for i,t in enumerate(times):
        tile=movie.frame(t).resize((270,480));ImageDraw.Draw(tile).text((8,8),f'{t:.2f}s',fill='white')
        sheet.paste(tile,((i%4)*270,(i//4)*480))
    sheet.save(out/'source-poses.jpg')
    errors=[]
    for t in np.linspace(0,5,241):
        tr,*_=movie.pose(float(t))
        for side in ('R','L'):
            for parent,child in [('thigh','shin'),('shin','shoe')]:
                endpoint=tr[parent+'_'+side]@np.array([*v3.SPECS[child+'_'+side][4],1])
                errors.append(float(np.linalg.norm(endpoint[:2]-tr[child+'_'+side][:2,2])))
    report={'max_projected_leg_joint_error':max(errors),'duration':5,'scale':'constant',
            'owner_motion_review':'required','limitations':'Frontal depth-flex approximation; no 3D turn or full flight claim'}
    (out/'contact-check.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

if __name__=='__main__':preview()
