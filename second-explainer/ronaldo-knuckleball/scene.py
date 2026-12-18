"""Original football staging using accepted Cipher parts and v3 torso mechanics."""
from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent
sys.path.insert(0,str(PROJECT/'second-explainer/iron-man-inertia'))
from stickman_sample_v3 import Sample
from body_mechanics_v2 import channel,stretch_link
from flight_scene import v3,np,Image,ImageDraw,W,H,FPS,S,blit,rect,line,ellipse,font
from visuals import Movie

BEATS=[
 ('kick',"Why does Ronaldo's knuckleball suddenly swerve? The trick is how little it spins."),
 ('compare','A spinning football can follow a smooth curve. But a knuckleball behaves differently.'),
 ('wake','Behind the ball, the air forms a swirling wake. With very little spin, that wake can shift, changing the sideways push on the ball.'),
 ('wobble','So the shot can wobble instead of following one smooth bend.'),
 ('keeper',"The goalkeeper starts moving one way... then the ball changes course. That's what makes a well-hit knuckleball so difficult to read.")]

def ball(im,x,y,r=16,spin=0):
    d=ImageDraw.Draw(im);ellipse(d,(x-r,y-r,x+r,y+r),fill='#eff1df',outline='#17303a',width=1.5)
    pts=[(x+math.cos(spin+i*math.tau/5)*r*.43,y+math.sin(spin+i*math.tau/5)*r*.43) for i in range(5)]
    d.polygon([(round(a*S),round(b*S)) for a,b in pts],fill='#263b42')
    for i in range(3):
        a=spin+i*math.tau/3
        line(d,[(x+math.cos(a)*r*.45,y+math.sin(a)*r*.45),(x+math.cos(a)*r*.9,y+math.sin(a)*r*.9)],'#52616a',1.5)


class FootballActor(Sample):
    def __init__(self,goalkeeper=False):
        Movie.__init__(self,{'duration':1,'shots':[{'id':'kick','start':0,'end':1}]})
        self.mode='keeper' if goalkeeper else 'kick'
        for name,art in list(self.art.items()):
            if name=='head' or name.startswith(('eyes','hand')):continue
            arr=np.array(art);shade=.55+.45*arr[:,:,:3].max(axis=2)/255
            color=(166,33,49) if name in ('torso','upper_R','upper_L') or name.startswith('shin') else (28,83,62) if name=='pelvis' or name.startswith('thigh') else (28,36,48)
            if goalkeeper and name in ('torso','upper_R','upper_L'):color=(49,135,149)
            for c,value in enumerate(color):arr[:,:,c]=(shade*value).astype('uint8')
            img=Image.fromarray(arr)
            if name.startswith('thigh'):
                a=np.array(img);cut=round(img.height*.55)
                for c,value in enumerate((25,33,45)):a[cut:,:,c]=value
                img=Image.fromarray(a)
            if name=='torso':
                d=ImageDraw.Draw(img)
                if not goalkeeper:d.text((img.width*.5,img.height*.48),'7',font=v3.font(31,True),fill='#f5eddd',anchor='mm')
                d.line([(img.width*.17,img.height*.17),(img.width*.83,img.height*.17)],fill='#237253',width=6)
                img.putalpha(art.getchannel('A'))
            self.art[name]=img

    def params(self,q):
        if self.mode=='kick':
            return 0,channel(q,[(0,0),(.18,-4),(.32,11),(.49,17),(.76,3),(1,0)]),1
        return 0,channel(q,[(0,0),(.40,8),(.64,-9),(.82,-4),(1,0)]),1

    def pose(self,q):
        kick=self.mode=='kick';bend=self.params(q)[1]
        if kick:
            dx=channel(q,[(0,0),(.16,-4),(.32,25),(.50,34),(.76,15),(1,12)])
            dy=channel(q,[(0,0),(.18,5),(.32,25),(.50,12),(.76,2),(1,0)])
            head=channel(q,[(0,-5),(.20,-8),(.37,1),(.62,6),(1,2)])
            foot=np.array([channel(q,[(0,226),(.18,208),(.32,330),(.47,348),(.72,250),(1,238)]),channel(q,[(0,826),(.18,800),(.32,826),(.47,762),(.72,805),(1,826)])])
        else:
            dx=channel(q,[(0,0),(.35,22),(.48,25),(.68,-28),(.83,-24),(1,-18)])
            dy=channel(q,[(0,6),(.35,13),(.68,16),(.83,5),(1,2)])
            head=channel(q,[(0,5),(.35,8),(.58,-7),(1,-1)])
        x,y=200+dx,625+dy;tr={'root':v3.mat(x,y),'torso':v3.mat(x,y-3)}
        for name in ('pelvis','head','upper_R','upper_L'):
            parent,_,_,_,(px,py)=v3.SPECS[name]
            if parent=='torso':px+=bend*(-py/127)**2
            angle=head if name=='head' else 0
            if name.startswith('upper'):
                sign=-1 if name.endswith('R') else 1
                angle=-sign*(10+channel(q,[(0,0),(.22,12),(.46,24),(.75,10),(1,0)])) if kick else -sign*(30+channel(q,[(0,0),(.35,12),(.68,45),(1,15)]))
            tr[name]=tr[parent]@v3.mat(px,py,angle)
        for side,sign in (('R',-1),('L',1)):
            elbow=sign*(16 if kick else 28)
            tr['forearm_'+side]=tr['upper_'+side]@v3.mat(*v3.SPECS['forearm_'+side][4],elbow)
            tr['hand_'+side]=tr['forearm_'+side]@v3.mat(*v3.SPECS['hand_'+side][4],-elbow*.2)
            hip=np.array([x+sign*26,y+25])
            ankle=foot if kick and side=='L' else np.array([174 if side=='R' else 226,826.])
            if kick and side=='R':ankle=ankle+np.array([channel(q,[(0,0),(.75,0),(1,12)]),0])
            if not kick:ankle=ankle+np.array([channel(q,[(0,0),(.42,-8),(.64,4),(1,12)]),0])
            # Accepted depth-flex projection avoids the rejected sideways knee splay.
            knee=hip+(ankle-hip)*.535+np.array([sign*2,0])
            tr['thigh_'+side]=stretch_link(hip,v3.SPECS['shin_'+side][4],knee)
            tr['shin_'+side]=stretch_link(knee,v3.SPECS['shoe_'+side][4],ankle)
            toe=channel(q,[(0,0),(.20,-8),(.32,0),(.47,-15),(.72,0),(1,0)]) if kick and side=='L' else 0
            tr['shoe_'+side]=v3.mat(*ankle,toe)
        tr['eyes']=tr['head']@v3.mat(3 if q>.32 else -1,-63)
        blink=1-.94*v3.pulse(q,.73,.75,.77,.79)
        return tr,blink,'neutral',0,0

    def draw(self,im,q,scale=.78,dx=-10,dy=119.2):
        tr,blink,expression,*_=self.pose(q);g=v3.mat(dx,dy)@np.diag([scale,scale,1])
        for name in ['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']:
            if name=='eyes':art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            elif name=='torso':art=self.curved_torso(q);anchor=(.5,.94);matrix=tr[name]
            else:art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            if self.mode=='keeper' and name.startswith('hand'):
                arr=np.array(art);arr[:,:,:3]=(219,226,216);art=Image.fromarray(arr)
            blit(im,art,g@matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return {name:g@matrix for name,matrix in tr.items()}


class FootballMovie:
    def __init__(self,plan):
        self.plan=plan;self.actor=FootballActor();self.goalkeeper=FootballActor(goalkeeper=True)
        self.stadium=self.make_stage()
    def shot(self,t):return next((s for s in self.plan['shots'] if t<s['end']),self.plan['shots'][-1])
    def make_stage(self):
        im=Image.new('RGBA',(W,H),'#163348');d=ImageDraw.Draw(im)
        # Original static crowd silhouettes, seats and lights: cached once to
        # add a stadium setting without extra per-frame crowd animation.
        rect(d,(0,225,540,383),'#253e4b')
        for row,y in enumerate((250,282,314,346)):
            rect(d,(0,y+12,540,y+24),'#304c57')
            for j,x in enumerate(range(-8+row%2*13,550,27)):
                color=('#3b535c','#45575d','#3c5960','#3f5550')[(j+row)%4]
                ellipse(d,(x-4,y-10,x+4,y-2),fill='#53636a')
                rect(d,(x-6,y-1,x+6,y+12),color,3)
        rect(d,(0,370,540,392),'#344e59');line(d,[(0,371),(540,371)],'#66818b',2)
        for x in (34,506):
            line(d,[(x,173),(x,366)],'#4d6876',3)
            rect(d,(x-19,155,x+19,175),'#547582',3)
            for xx in (x-12,x,x+12):ellipse(d,(xx-3,160,xx+3,167),fill='#a4b9ae')
        rect(d,(0,390,540,810),'#245f50');rect(d,(0,810,540,960),'#102e32')
        for y in range(420,790,80):rect(d,(0,y,540,y+38),'#265f50')
        line(d,[(18,790),(105,407),(510,407)],'#5d8977',1)
        line(d,[(0,790),(540,790)],'#88aa90',2)
        for x in range(290,526,22):line(d,[(x,495),(x,615)],'#406c68',1)
        for y in range(495,616,20):line(d,[(290,y),(525,y)],'#406c68',1)
        line(d,[(290,615),(290,495),(525,495),(525,615)],'#cbd7c7',4)
        return im
    def stage(self):return self.stadium.copy()
    def frame(self,t,cues=()):
        shot=self.shot(t);name=shot['id'];q=float(np.clip((t-shot['start'])/(shot['end']-shot['start']),0,1))
        im=self.stage();d=ImageDraw.Draw(im);motion={}
        if name=='kick':
            # Owner explicitly requested a second goalkeeper, reusing the rig in
            # a distinct teal kit/gloves. Depth scale places feet on goal line.
            keeper_phase=channel(q,[(0,0),(.50,0),(.70,.35),(.84,.68),(1,.85)])
            self.goalkeeper.draw(im,keeper_phase,scale=.215,dx=364.5,dy=430.1)
            self.actor.mode='kick';motion=self.actor.draw(im,q)
            if q<=.32:bx,by=278.6,777.52
            else:
                u=np.clip((q-.32)/.58,0,1);bx=278.6+198*u;by=777.52-176*u-14*math.sin(math.pi*u)+channel(u,[(0,0),(.3,-4),(.55,4),(.78,-3),(1,0)])
            ball(im,bx,by,12.48,q*.6)
        elif name=='compare':
            rect(d,(28,235,512,740),'#1a3e47',16)
            for row in (0,1):
                points=[]
                for u in np.linspace(0,q,60):
                    offset=38*u*u if row==0 else channel(float(u),[(0,0),(.30,0),(.50,-13),(.72,12),(1,3)])
                    points.append((78+380*u,370+row*200+offset))
                if len(points)>1:line(d,points,'#8aac9d',2)
                x,y=points[-1];ball(im,x,y,23,q*(14 if row==0 else .6))
        elif name=='wake':
            rect(d,(35,225,505,750),'#1a3e47',16)
            wobble=channel(q,[(0,0),(.32,-14),(.57,14),(.80,-9),(1,3)])
            ball(im,346,465+wobble,65,q*.4)
            # Sparse trailing wake strokes communicate shifting flow, not music/noise.
            for j in range(3):
                yy=430+j*35+wobble
                points=[(78+k*4,yy+math.sin(k*.14-q*4+j)*12*(1-k/60)) for k in range(60)]
                line(d,points,'#649b9d',2)
            direction=-1 if .25<q<.57 else 1
            if .18<q<.88:
                line(d,[(346,465+wobble),(346,465+wobble+direction*95)],'#e8bf76',3)
                tip=465+wobble+direction*95
                line(d,[(337,tip-direction*12),(346,tip),(355,tip-direction*12)],'#e8bf76',3)
        elif name=='wobble':
            offset=channel(q,[(0,0),(.24,-18),(.48,16),(.73,-13),(1,2)])
            pts=[]
            for u in np.linspace(0,q,70):pts.append((65+400*u,495+channel(float(u),[(0,0),(.24,-18),(.48,16),(.73,-13),(1,2)])))
            line(d,pts,'#7fa797',2);ball(im,65+400*q,495+offset,34,q*.5)
        else:
            motion=self.goalkeeper.draw(im,q,scale=.9,dx=66,dy=16)
            # Close replay of the same teal goalkeeper from the opening shot.
            u=np.clip((q-.10)/.75,0,1)
            # Foreground replay: retain a readable 60–84px ball diameter and
            # keep its entire path clear of the keeper's body and captions.
            bx=405+channel(float(u),[(0,0),(.44,39),(.67,-18),(1,-8)])
            by=440+260*u;ball(im,bx,by,30+12*u,u*.6)
        cue=next((c for c in cues if c['start']<=t<c['end']),None)
        if cue:
            rows=[];current=''
            for word in cue['text'].split():
                candidate=(current+' '+word).strip()
                if d.textlength(candidate,font=font(24,True))>460*S and current:rows.append(current);current=word
                else:current=candidate
            if current:rows.append(current)
            if len(rows)>2:raise ValueError('Caption exceeds two readable lines')
            rect(d,(22,848,518,941),'#0b202c',12)
            for j,row in enumerate(rows):d.text((W/2,(875+j*31)*S),row,font=font(24,True),fill='#f0f5e9',anchor='mm')
        return im.convert('RGB'),motion
