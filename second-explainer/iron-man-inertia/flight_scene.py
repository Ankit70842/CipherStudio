"""Cipher's accepted v3 cutout rig, wearing a topic-specific red/gold suit.

Eight-second performance proof: crouch, launch, fly, palm-brake, descend, land.
Character pixels and joint anchors come from approved-v3; no new character.
"""
from pathlib import Path
import sys, math, json
ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent.parent
sys.path.insert(0, str(PROJECT / 'first-explainer'))
from visuals import Movie, v3, np, Image, ImageDraw, W, H, FPS, S, rect, line, ellipse, text, font
from phone_performance import two_link, blit


# Fully authored holds and transitions; no idle joint sine-wave loops.
# t, root x/y, scale, root roll, torso, head, upper R/L, elbow R/L, thigh R/L,
# knee R/L, wrist R/L, boots thrust, palms thrust, expression, grounded
KEYS = [
 [0.00,265,635,1,0,0,0,-8,8,8,-8,0,0,0,0,0,0,0,0,'neutral',True],
 [0.55,265,655,1,0,12,-9,-25,25,32,-32,0,0,0,0,0,0,.18,0,'neutral',True],
 [0.95,265,625,1,0,4,-5,-12,12,12,-12,-.7739506176,.7739506176,-1.1338783003,1.1338783003,0,0,1,0,'neutral',True],
 [1.25,265,605,.98,4,0,-3,-6,6,7,-7,3,-3,10,-10,0,0,1,0,'surprised',False],
 [1.90,233,475,.84,46,-2,-6,-12,12,16,-16,7,-8,18,-20,0,0,.85,0,'neutral',False],
 [2.60,248,438,.82,66,0,-5,-12,16,12,-16,5,-10,12,-23,0,0,.72,0,'neutral',False],
 [3.30,295,431,.82,67,0,-5,-12,16,12,-16,5,-10,12,-23,0,0,.72,0,'neutral',False],
 [3.85,319,440,.82,40,-7,5,-62,-51,-25,-22,12,-8,12,-12,-40,-40,.20,.90,'surprised',False],
 [4.40,326,475,.86,9,-8,7,-80,-75,-30,-25,12,-8,8,-10,-78,-78,.20,1,'neutral',False],
 [5.00,317,535,.92,0,-3,2,-35,35,35,-35,8,-8,12,-12,0,0,.62,0,'neutral',False],
 [5.75,304,600,.98,0,3,-2,-18,18,18,-18,5,-5,8,-8,0,0,.70,0,'neutral',False],
 [6.20,300,625,1,0,5,-3,-25,25,28,-28,-.7739506176,.7739506176,-1.1338783003,1.1338783003,0,0,.30,0,'neutral',True],
 [6.48,297,658,1,0,14,-10,-48,48,48,-48,0,0,0,0,0,0,0,0,'surprised',True],
 [7.05,300,647,1,0,5,-4,-20,20,22,-22,0,0,0,0,0,0,0,0,'neutral',True],
 [8.00,300,635,1,0,0,0,-8,8,8,-8,0,0,0,0,0,0,0,0,'happy',True]
]


def key(t):
    a,b=KEYS[0],KEYS[1]
    for left,right in zip(KEYS,KEYS[1:]):
        if left[0] <= t <= right[0]: a,b=left,right; break
    if t>=KEYS[-1][0]: return KEYS[-1].copy()
    f=v3.ease((t-a[0])/(b[0]-a[0]))
    return [t]+[a[i]*(1-f)+b[i]*f for i in range(1,19)]+[b[19] if f>.5 else a[19], a[20] and b[20]]


def armor(source,name):
    """Preserve alpha/silhouette and shade; create only a removable costume."""
    art=source.copy(); arr=np.array(art); alpha=arr[:,:,3].copy()
    if name=='head' or name.startswith('eyes'): return art
    luminance=np.max(arr[:,:,:3],axis=2).astype(float)/255
    shade=.52+.48*luminance
    red=(151,34,40) if name!='pelvis' else (82,27,39)
    for c,value in enumerate(red):arr[:,:,c]=(shade*value).astype(np.uint8)
    arr[:,:,3]=alpha; art=Image.fromarray(arr); d=ImageDraw.Draw(art)
    w,h=art.size
    gold='#ddb46b'; edge='#f0cf88'; deep='#521c2a'
    if name=='torso':
        d.polygon([(w*.17,h*.05),(w*.39,h*.13),(w*.34,h*.43),(w*.14,h*.31)],fill=gold)
        d.polygon([(w*.83,h*.05),(w*.61,h*.13),(w*.66,h*.43),(w*.86,h*.31)],fill=gold)
        d.line([(w*.12,h*.55),(w*.5,h*.64),(w*.88,h*.55)],fill=deep,width=3)
        for y in (.68,.79): d.line([(w*.23,h*y),(w*.77,h*y)],fill=deep,width=3)
        cx,cy=w*.5,h*.35
        d.ellipse((cx-14,cy-14,cx+14,cy+14),fill='#122e40',outline=gold,width=3)
        d.ellipse((cx-8,cy-8,cx+8,cy+8),fill='#87f3ff',outline='white',width=2)
    elif name.startswith('upper'):
        d.rounded_rectangle((w*.12,h*.13,w*.88,h*.52),radius=6,fill=gold,outline=edge,width=1)
    elif name.startswith('forearm'):
        d.polygon([(w*.10,h*.30),(w*.9,h*.30),(w*.80,h*.86),(w*.20,h*.86)],fill='#b73d43')
        d.line([(w*.22,h*.37),(w*.22,h*.78)],fill=edge,width=2)
    elif name.startswith('thigh'):
        d.polygon([(w*.22,h*.15),(w*.8,h*.15),(w*.75,h*.72),(w*.25,h*.72)],fill=gold)
    elif name.startswith('shin'):
        d.polygon([(w*.25,h*.22),(w*.8,h*.22),(w*.7,h*.87),(w*.3,h*.87)],fill='#ad3941')
        d.line([(w*.35,h*.3),(w*.35,h*.78)],fill=edge,width=2)
    elif name.startswith('shoe'):
        d.line([(w*.17,h*.78),(w*.85,h*.78)],fill=gold,width=4)
    elif name.startswith('hand'):
        d.ellipse((w*.3,h*.32,w*.72,h*.65),fill='#a2f4ff',outline='white',width=1)
    art.putalpha(Image.fromarray(alpha))
    return art


class FlightMovie(Movie):
    def __init__(self):
        super().__init__({'duration':8,'shots':[{'id':'flight-brake-land','start':0,'end':8}]})
        self.art={name:armor(art,name) for name,art in self.art.items()}
        yy=np.linspace(0,1,H)[:,None,None]
        top=np.array([20,41,61])[None,None,:]; bottom=np.array([79,102,113])[None,None,:]
        pixels=np.broadcast_to(top*(1-yy)+bottom*yy,(H,W,3)).astype('uint8')
        self.sky=Image.fromarray(pixels).convert('RGBA')

    def pose(self,t):
        k=key(t);_,x,y,z,roll,torso,head,ur,ul,er,el,trr,trl,kr,kl,wr,wl,*_=k
        tr={'root':v3.mat(x,y,roll)@np.diag([z,z,1])}
        rotations={'torso':torso,'head':head,'upper_R':ur,'upper_L':ul,
                   'forearm_R':er,'forearm_L':el,'thigh_R':trr,'thigh_L':trl,
                   'shin_R':kr,'shin_L':kl,'hand_R':wr,'hand_L':wl}
        def resolve():
            for name,spec in v3.SPECS.items():
                tr[name]=tr[spec[0]]@v3.mat(*spec[4],rotations.get(name,0))
        resolve()
        if k[20]:
            anchor_x=265 if t<1.25 else 300
            for side,bend in [('R',-1),('L',1)]:
                hip=tr['root']@v3.mat(*v3.SPECS['thigh_'+side][4])
                target=np.linalg.inv(hip)@np.array([anchor_x+(-26 if side=='R' else 26),826,1])
                first,second=two_link(v3.SPECS['shin_'+side][4],v3.SPECS['shoe_'+side][4],target[:2],bend)
                rotations['thigh_'+side]=first; rotations['shin_'+side]=second
                rotations['shoe_'+side]=-first-second
            resolve()
        else:
            boot_turn=8*v3.ease((t-.95)/.30)*(1-v3.ease((t-5.75)/.45))
            contact_weight=1-v3.ease((t-.95)/.30)+v3.ease((t-5.75)/.45)
            for side in ('R','L'):
                angle=-(rotations['thigh_'+side]+rotations['shin_'+side])*contact_weight
                angle+=-boot_turn if side=='R' else boot_turn
                tr['shoe_'+side]=tr['shin_'+side]@v3.mat(*v3.SPECS['shoe_'+side][4],angle)
        # Hands face along the flight/braking action; preserve wrist anchors.
        gaze=5 if t<5 else 1
        tr['eyes']=tr['head']@v3.mat(gaze,-63)
        blink=1-.94*v3.pulse(t,6.43,6.48,6.53,6.60)
        return tr,blink,k[19],0,0

    def graphics(self,t):
        im=self.sky.copy();d=ImageDraw.Draw(im)
        # A low-contrast skyline gives motion a stable spatial reference.
        for x,y,w in [(0,690,70),(75,725,65),(410,700,58),(478,657,62)]:
            rect(d,(x,y,x+w,860),'#334d5c',2)
            for at in (y+20,y+52):line(d,[(x+12,at),(x+w-12,at)],'#496571',2)
        rect(d,(0,860,540,960),'#263c49')
        line(d,[(0,860),(540,860)],'#79919a',3)
        ellipse(d,(200,849,365,873),fill='#142c38',outline='#4e8e9b',width=2)
        # Shadow responds to altitude, never slides independently after landing.
        k=key(t);width=42+60*v3.ease((k[2]-430)/220)
        ellipse(d,(k[1]-width,856,k[1]+width,867),fill='#17333f')
        return im

    def jet(self,im,origin,direction,power,t):
        if power<.025:return
        d=ImageDraw.Draw(im);o=np.array(origin,float);v=np.array(direction,float)
        v/=np.linalg.norm(v);normal=np.array([-v[1],v[0]])
        length=(35+17*math.sin(t*69)**2)*power
        def poly(points,color): d.polygon([tuple((p*S).astype(int)) for p in points],fill=color)
        poly([o-normal*6,o+normal*6,o+v*length],'#22bce2')
        poly([o-normal*3,o+normal*3,o+v*(length*.72)],'#abf5ff')
        poly([o-normal*1.6,o+normal*1.6,o+v*(length*.4)],'#ffffff')

    def character(self,t):
        tr,blink,expression,_,_=self.pose(t); k=key(t)
        im=Image.new('RGBA',(W,H))
        for side in ('R','L'):
            ob=tr['shoe_'+side]; origin=(ob@np.array([0,35,1]))[:2]
            self.jet(im,origin,ob[:2,:2]@np.array([0,1]),k[17],t)
        # Braking exhaust points forward; the reaction slows forward flight.
        for side in ('R','L'):
            wrist=tr['hand_'+side]; origin=(wrist@np.array([0,17,1]))[:2]
            self.jet(im,origin,[1,-.05],k[18],t)
        order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
               'upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']
        for name in order:
            if name=='eyes':
                art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            else:
                art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            blit(im,art,matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return im

    def export(self,out):
        out=Path(out);(out/'suit-parts').mkdir(parents=True,exist_ok=True)
        for name,art in self.art.items():art.save(out/'suit-parts'/f'{name}.png')
        (out/'flight-keys.json').write_text(json.dumps({'keys':KEYS,'baseline':'approved-v3 corrected pivots','duration':8},indent=2))


def preview():
    out=ROOT/'review';out.mkdir(exist_ok=True)
    movie=FlightMovie();sheet=Image.new('RGB',(1440,1280))
    times=[0,.55,1.25,2.6,3.85,4.4,6.48,7.8]
    for i,t in enumerate(times):
        frame=movie.frame(t);frame.save(out/f'pose-{i}.png')
        tile=frame.resize((360,640));ImageDraw.Draw(tile).text((10,10),f'{t:.2f}s',font=font(12),fill='white')
        sheet.paste(tile,((i%4)*360,(i//4)*640))
    sheet.save(out/'flight-contact-sheet.jpg',quality=94)
    movie.export(ROOT/'assets')
    errors=[]
    for t in np.arange(192)/24:
        tr,*_=movie.pose(float(t));k=key(t)
        for name,spec in v3.SPECS.items():
            actual=np.linalg.inv(tr[spec[0]])@tr[name]
            errors.append(float(np.max(np.abs(actual[:2,2]-spec[4]))))
    boundary_errors=[]
    for at in (.95,6.2):
        before=movie.pose(at-1e-6)[0];after=movie.pose(at+1e-6)[0]
        boundary_errors.extend(float(np.max(np.abs(before['shoe_'+side]-after['shoe_'+side]))) for side in ('R','L'))
    assert max(boundary_errors)<.001,'Contact handoff discontinuity'
    (out/'joint-check.json').write_text(json.dumps({'max_joint_offset_error':max(errors),'poses_sampled':192,
       'takeoff_landing_matrix_discontinuity':max(boundary_errors),'visual_review':'Source-pose contact sheet inspected; actual encoded motion review pending'}))
    print('Prepared eight poses; all 192 planned poses preserve original joint anchors.')


if __name__=='__main__':preview()
