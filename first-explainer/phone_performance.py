"""Eight-second acting excerpt; unchanged v3 parts, planted feet, carried prop.

This extends the existing affine cutout renderer and rig, not its artwork.
"""
from visuals import *

KEYS=json.loads((ROOT/'phone-performance-keys.json').read_text())

def interpolate(t,plan=KEYS):
    keys=plan['keys'];a=keys[0];b=keys[-1]
    for left,right in zip(keys,keys[1:]):
        if left['t']<=t<=right['t']:a,b=left,right;break
    if t>=keys[-1]['t']:return keys[-1].copy()
    f=v3.ease((t-a['t'])/(b['t']-a['t']))
    result={'phase':a['phase']}
    for name in a:
        if name in ('t','phase'):continue
        result[name]=(np.array(a[name])*(1-f)+np.array(b[name])*f).tolist() if isinstance(a[name],list) else a[name]*(1-f)+b[name]*f
    return result

def two_link(a,b,target,bend=-1):
    a=np.array(a,float);b=np.array(b,float);target=np.array(target,float)
    la,lb=np.linalg.norm(a),np.linalg.norm(b);distance=np.linalg.norm(target)
    if not abs(la-lb)-.001<=distance<=la+lb+.001:
        raise ValueError(f'Unreachable authored contact: {distance:.2f}, allowed {abs(la-lb):.2f}..{la+lb:.2f}')
    elbow=bend*math.acos(np.clip((distance**2-la**2-lb**2)/(2*la*lb),-1,1))
    first=math.atan2(target[1],target[0])-math.atan2(lb*math.sin(elbow),la+lb*math.cos(elbow))-math.atan2(a[1],a[0])
    second=elbow-math.atan2(b[1],b[0])+math.atan2(a[1],a[0])
    return math.degrees(first),math.degrees(second)

def blit(im,art,stage):
    a=np.diag([S,S,1])@stage
    corners=a@np.array([[0,art.width,art.width,0],[0,0,art.height,art.height],[1,1,1,1]])
    x0=max(0,math.floor(corners[0].min())-2);y0=max(0,math.floor(corners[1].min())-2)
    x1=min(W,math.ceil(corners[0].max())+2);y1=min(H,math.ceil(corners[1].max())+2)
    if x1<=x0 or y1<=y0:return
    inv=np.linalg.inv(v3.mat(-x0,-y0)@a)
    piece=art.transform((x1-x0,y1-y0),Image.Transform.AFFINE,tuple(inv[:2,:].flat),Image.Resampling.BICUBIC)
    im.alpha_composite(piece,(x0,y0))

class PerformanceMovie(Movie):
    def __init__(self,timing,keys=None):
        super().__init__(timing)
        self.keys=keys or KEYS
        # The phone is a simple code-native prop, not replacement character art.
        self.phone_art=Image.new('RGBA',(102,204));d=ImageDraw.Draw(self.phone_art)
        d.rounded_rectangle((0,0,101,203),14,fill='#071321',outline='#8bb4cb',width=3)
        d.rounded_rectangle((7,8,94,196),9,fill='#123248')
        d.rounded_rectangle((34,14,68,19),2,fill='#8bb4cb')
        points=[(x,91+12*math.sin(x*.20)*math.sin(math.pi*(x-15)/72)) for x in range(15,88)]
        d.line(points,fill=CYAN,width=3)
        d.ellipse((35,133,67,165),fill=CYAN)
        d.polygon([(47,140),(59,149),(47,158)],fill='#123248')

    def foot_targets(self,t):
        return self.keys['foot_anchors']

    def foot_roll(self,t,side):return 0

    def pose(self,t):
        k=interpolate(t,self.keys);z=self.keys['character_scale']
        tr={'root':v3.mat(*k['root'])@np.diag([z,z,1])}
        rotations={'torso':k['torso'],'pelvis':-k['torso']*.2,'head':k['head'],
                   'upper_R':k['free_upper'],'forearm_R':k['free_forearm'],'hand_R':4.1,
                   'upper_L':5,'forearm_L':-5,'hand_L':0}
        def resolve():
            for name,spec in v3.SPECS.items():
                tr[name]=tr[spec[0]]@v3.mat(*spec[4],rotations.get(name,0))
        resolve()
        # Preserve source segment offsets while solving planted ankle locations.
        for side,bend in [('R',-1),('L',1)]:
            hip=tr['root']@v3.mat(*v3.SPECS['thigh_'+side][4])
            target=np.linalg.inv(hip)@np.array([*self.foot_targets(t)[side],1])
            first,second=two_link(v3.SPECS['shin_'+side][4],v3.SPECS['shoe_'+side][4],target[:2],bend)
            rotations['thigh_'+side]=first;rotations['shin_'+side]=second
            rotations['shoe_'+side]=-first-second+self.foot_roll(t,side)
        resolve()
        shoulder=tr['torso']@v3.mat(*v3.SPECS['upper_L'][4])
        rest=(tr['hand_L']@np.array([0,0,1]))[:2]
        hand_angle=math.radians(k['wrist_turn'])
        rot2=np.array([[math.cos(hand_angle),-math.sin(hand_angle)],[math.sin(hand_angle),math.cos(hand_angle)]])
        if t<self.keys['grasp_time']:
            end=np.array(self.keys['phone_rest'])-z*np.array([19,-16])
            target=rest*(1-k['reach'])+end*k['reach']
        else:
            target=np.array(k['phone'])-z*(rot2@np.array(self.keys['phone_local_to_hand'][:2]))
        local=np.linalg.inv(shoulder)@np.array([*target,1])
        first,second=two_link(v3.SPECS['forearm_L'][4],v3.SPECS['hand_L'][4],local[:2])
        rotations['upper_L']=first;rotations['forearm_L']=second
        rotations['hand_L']=k['wrist_turn']-k['torso']-first-second
        resolve()
        tr['eyes']=tr['head']@v3.mat(2+k['gaze'],-63)@np.diag([.83 if k['gaze']>6 else 1,1,1])
        blink=1-.95*v3.pulse(t,.20,.26,.31,.39)
        blink*=1-.95*v3.pulse(t,6.25,6.31,6.37,6.45)
        expression='surprised' if 4.15<t<4.95 else 'happy' if t>6.65 else 'neutral'
        return tr,blink,expression,0,0

    def prop(self,t):
        if t<self.keys['grasp_time']:
            return v3.mat(*self.keys['phone_rest'])@np.diag([self.keys['character_scale'],self.keys['character_scale'],1])
        tr,*_=self.pose(t)
        return tr['hand_L']@v3.mat(*self.keys['phone_local_to_hand'])

    def phone(self,im,t):
        blit(im,self.phone_art,self.prop(t)@np.diag([1/3,1/3,1])@v3.mat(-51,-102))

    def graphics(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im)
        # No captions, diagrams, phase labels or decorative effects in this test.
        line(d,[(38,887),(502,887)],'#233b50',1)
        ellipse(d,(156,871,288,892),fill='#07101c')
        rect(d,(305,594,416,604),'#284457',3)
        line(d,[(321,604),(321,885)],'#1b3247',5)
        line(d,[(402,604),(402,885)],'#1b3247',5)
        if t<KEYS['grasp_time']:self.phone(im,t)
        return im

    def character(self,t):
        im=super().character(t)
        if t>=KEYS['grasp_time']:
            self.phone(im,t)
            # Existing relaxed hand occludes the near corner of the phone.
            # No new or repainted grip artwork is fabricated.
            tr,*_=self.pose(t);art=self.art['hand_L'];anchor=v3.SPECS['hand_L'][3]
            blit(im,art,tr['hand_L']@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return im

def timing():
    return {'duration':8,'shots':[{'id':'pickup-listen-react','start':0,'end':8,'speech_end':8,
                                'text':'Silent performance excerpt; no dialogue or captions.'}]}

def preview():
    movie=PerformanceMovie(timing());out=ROOT/'review/phone-performance';out.mkdir(parents=True,exist_ok=True)
    times=[.1,1.4,1.8,2.5,3.5,4.5,6,7.8]
    sheet=Image.new('RGB',(1440,1280),'#08101b')
    for i,t in enumerate(times):
        im=movie.frame(t);im.save(out/f'pose-{i}.png');tile=im.resize((360,640))
        ImageDraw.Draw(tile).text((10,10),f'{t:.1f}s',font=font(11,True),fill='white')
        sheet.paste(tile,((i%4)*360,(i//4)*640))
    sheet.save(out/'key-pose-review.jpg',quality=94)
    max_foot=max_grip=0
    for t in np.linspace(0,7.999,192):
        tr,*_=movie.pose(float(t))
        for side in ['L','R']:
            error=np.linalg.norm(tr['shoe_'+side][:2,2]-np.array(KEYS['foot_anchors'][side]))
            max_foot=max(max_foot,float(error))
        if t>=KEYS['grasp_time']:
            relative=np.linalg.inv(tr['hand_L'])@movie.prop(float(t))
            max_grip=max(max_grip,float(np.max(abs(relative-v3.mat(*KEYS['phone_local_to_hand'])))))
    assert max_foot<.001 and max_grip<.001
    # Phone position and orientation are continuous across attachment.
    before=movie.prop(KEYS['grasp_time']-1e-5);after=movie.prop(KEYS['grasp_time'])
    assert np.max(abs(before-after))<.01
    print(json.dumps({'frames_checked':192,'foot_drift_pixels':max_foot,'prop_local_drift':max_grip,'attachment_continuous':True}))

if __name__=='__main__':preview()
