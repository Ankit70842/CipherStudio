"""Original pool explainer, accepted Cipher parts and v3 torso deformation.

Frontal 2.5D depth flexion. No isolated movement-preview dependency.
"""
from pathlib import Path
import sys, math, json
ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent.parent
sys.path.insert(0, str(PROJECT/'second-explainer/iron-man-inertia'))
from stickman_sample_v3 import Sample
from body_mechanics_v2 import channel, stretch_link
from flight_scene import v3, np, Image, ImageDraw, W, H, FPS, S, blit, rect, line, ellipse, font
from visuals import Movie

BEATS = [(b['id'], b['text']) for b in json.loads((ROOT/'story.json').read_text())['beats']]


class PoolActor(Sample):
    def __init__(self):
        Movie.__init__(self, {'duration':1, 'shots':[{'id':'pool','start':0,'end':1}]})
        self.mode = 'pool'
        self.progress = 0
        self.cycle = 0
        self.stride = 30
        self.effort = 1
        for name, art in list(self.art.items()):
            if name == 'head' or name.startswith(('eyes', 'hand')):
                continue
            a = np.array(art)
            shade = .52 + .48*a[:,:,:3].max(axis=2)/255
            color = (28,99,123) if name in ('torso','upper_R','upper_L') else (25,41,58)
            for c, value in enumerate(color):
                a[:,:,c] = shade*value
            self.art[name] = Image.fromarray(a)

    def params(self, t):
        return 0, 9*self.effort + 3*math.sin(self.cycle*math.tau), 1

    def pose(self, t):
        phase = self.cycle
        bend = self.params(t)[1]
        x = 200 + self.progress
        y = 625 + 3*math.cos(phase*math.tau*2)
        tr = {'root':v3.mat(x,y), 'torso':v3.mat(x,y-3)}
        for name in ('pelvis','head','upper_R','upper_L'):
            parent,_,_,_,(px,py) = v3.SPECS[name]
            if parent == 'torso':
                px += bend*(-py/127)**2
            tr[name] = tr[parent]@v3.mat(px,py,-4 if name=='head' else 0)
        for side, sign, shift in (('R',-1,0),('L',1,.5)):
            u = (phase+shift)%1
            hip = np.array([x+sign*26,y+25])
            # Stance lasts half a cycle: planted world X cancels root travel.
            if u < .5:
                dx = self.stride*(.25-u)
                lift = 0
            else:
                f = (u-.5)*2
                dx = self.stride*(-2*f**3+3*f**2-.5*f-.25)
                lift = 22*math.sin(math.pi*f)**2
            ankle = np.array([x+sign*26+dx,826-lift])
            knee = hip+(ankle-hip)*.535+np.array([sign*2,0])
            tr['thigh_'+side] = stretch_link(hip,v3.SPECS['shin_'+side][4],knee)
            tr['shin_'+side] = stretch_link(knee,v3.SPECS['shoe_'+side][4],ankle)
            tr['shoe_'+side] = v3.mat(*ankle)
            shoulder = tr['upper_'+side][:2,2]
            swing = math.sin((phase+shift)*math.tau)
            wrist = shoulder+np.array([sign*(18+4*self.effort)+swing*12,104+19*swing])
            elbow = shoulder+(wrist-shoulder)*.52+np.array([sign*3,0])
            tr['upper_'+side] = stretch_link(shoulder,v3.SPECS['forearm_'+side][4],elbow)
            tr['forearm_'+side] = stretch_link(elbow,v3.SPECS['hand_'+side][4],wrist)
            tr['hand_'+side] = v3.mat(*wrist,sign*6)
        tr['eyes'] = tr['head']@v3.mat(4,-63)
        return tr, 1-.92*v3.pulse(t,.72,.75,.78,.81), 'neutral', 0, 0

    def draw(self, im, t, dx, dy=254.84, scale=.66):
        tr,blink,expression,*_ = self.pose(t)
        g = v3.mat(dx,dy)@np.diag([scale,scale,1])
        order = ['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
                 'upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']
        for name in order:
            if name == 'eyes':
                art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            elif name == 'torso':
                art=self.curved_torso(t);anchor=(.5,.94);matrix=tr[name]
            else:
                art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            blit(im,art,g@matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return {name:g@matrix for name,matrix in tr.items()}


class PoolMovie:
    def __init__(self, plan):
        self.plan=plan
        self.actor=PoolActor()
        self.deck=self.background(False)
        self.pool=self.background(True)

    def background(self, water):
        im=Image.new('RGBA',(W,H),'#173b4c');d=ImageDraw.Draw(im)
        rect(d,(0,0,540,355),'#294e5d')
        for x in (35,170,305,440):
            rect(d,(x,115,x+90,310),'#476f7b',4)
            rect(d,(x+5,120,x+85,305),'#6b939d',2)
            line(d,[(x+45,120),(x+45,305)],'#365e6a',3)
        rect(d,(0,355,540,580),'#294855')
        line(d,[(0,355),(540,355)],'#73939a',3)
        for y in range(390,581,46):
            line(d,[(0,y),(540,y)],'#365965',1)
        for x in range(0,541,54):
            line(d,[(x,355),(x,580)],'#365965',1)
        rect(d,(0,580,540,823),'#37606b' if water else '#4e6569')
        for x in range(-100,700,65):
            line(d,[(x,580),(x-45,823)],'#507d86' if water else '#627b7c',1)
        for y in (620,674,735,805):
            line(d,[(0,y),(540,y)],'#507d86' if water else '#627b7c',1)
        line(d,[(24,808),(510,808)],'#90aeb0',3)
        rect(d,(0,823,540,960),'#102a36')
        # A visible far edge establishes the character's small progress.
        line(d,[(482,580),(482,815)],'#9fb9b5',7)
        line(d,[(496,580),(496,815)],'#244956',3)
        return im

    def water(self, im, t, x):
        overlay=Image.new('RGBA',im.size)
        d=ImageDraw.Draw(overlay)
        rect(d,(0,604,540,819),(34,159,181,70))
        line(d,[(i,604+2*math.sin(i*.045+t*2)) for i in range(541)],'#91d6d9',2)
        for yy,ww in ((614,30),(660,19)):
            ellipse(d,(x-ww,yy-3,x+ww,yy+3),outline='#74b4be',width=1)
        im.alpha_composite(overlay)

    def caption(self, im, t, cues):
        cue=next((c for c in cues if c['start']<=t<c['end']),None)
        if not cue:return
        d=ImageDraw.Draw(im);rows=[];current=''
        for word in cue['text'].split():
            candidate=(current+' '+word).strip()
            if d.textlength(candidate,font=font(24,True))>454*S and current:
                rows.append(current);current=word
            else:current=candidate
        if current:rows.append(current)
        if len(rows)>2:raise ValueError('Caption exceeds two readable lines')
        rect(d,(22,842,518,930),'#0b202c',12)
        for j,row in enumerate(rows):
            d.text((W/2,(869+j*30)*S),row,font=font(24,True),fill='#f0f5e9',anchor='mm')

    def hand(self, im, q):
        # One attached arm/hand, identical geometry for slow then quick sweep.
        d=ImageDraw.Draw(im)
        rect(d,(38,300,502,740),'#225869',18)
        for y in (365,425,485,545,605,665):
            line(d,[(48,y),(492,y)],'#377283',1)
        slow_end,quick_start,quick_end=self.hand_cue_times
        elapsed=q*self.hand_duration
        if elapsed<=slow_end:
            u=min(1,elapsed/max(.1,slow_end));force=19
        elif elapsed<quick_start:
            reset=(elapsed-slow_end)/max(.1,quick_start-slow_end)
            u=1-v3.ease(reset);force=0
        else:
            u=min(1,(elapsed-quick_start)/max(.1,quick_end-quick_start));force=48
        x=135+250*(.5-.5*math.cos(math.pi*u))
        # Palm is the unchanged accepted hand art, enlarged for readability.
        art=self.actor.art['hand_L'];anchor=v3.SPECS['hand_L'][3]
        wrist=np.array([x,481.])
        line(d,[(x-94,610),(x-47,540),(x,481)],'#193e53',28)
        line(d,[(x-94,610),(x-47,540),(x,481)],'#286d86',20)
        blit(im,art,v3.mat(*wrist,-90)@np.diag([1.9,1.9,1])@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        if force and .06<u<.96:
            line(d,[(x+76,455),(x+76-force,455)],'#edc58b',4)
            line(d,[(x+84-force,447),(x+76-force,455),(x+84-force,463)],'#edc58b',3)
        for j in range(3):
            line(d,[(x+42+j*13,420+j*22),(x+51+j*13,437+j*22)],'#80c6cc',2)

    def frame(self,t,cues=()):
        shot=next((s for s in self.plan['shots'] if t<s['end']),self.plan['shots'][-1])
        name=shot['id'];elapsed=t-shot['start'];duration=shot['end']-shot['start']
        q=float(np.clip(elapsed/duration,0,1));water=name!='land'
        im=(self.pool if water else self.deck).copy();motion={}
        if name=='hand':
            slow=next((c for c in cues if 'sweep slowly' in c['text']),None)
            quick=next((c for c in cues if c['text']=='then quickly.'),None)
            self.hand_duration=duration
            self.hand_cue_times=((slow['end']-shot['start']) if slow else .30*duration,(quick['start']-shot['start']) if quick else .4*duration,(quick['end']-shot['start']) if quick else .5*duration)
            self.hand(im,q)
        else:
            speed=1.1 if name=='land' else .72
            self.actor.cycle=elapsed*speed
            # Actor root travel is exactly stride per cycle during contacts.
            self.actor.stride=31 if name=='land' else 7
            self.actor.progress=self.actor.cycle*self.actor.stride
            self.actor.effort=1.25 if name in ('effort','drag','finish') else .8
            dx=34 if name=='land' else 102
            center=dx+.66*(200+self.actor.progress)
            ellipse(ImageDraw.Draw(im),(center-38,794,center+38,809),fill='#284853')
            motion=self.actor.draw(im,q,dx)
            if water:self.water(im,t,center)
        self.caption(im,t,cues)
        return im.convert('RGB'),motion


if __name__=='__main__':
    review=ROOT/'review/v1';review.mkdir(parents=True,exist_ok=True)
    plan={'duration':30,'shots':[{'id':name,'start':i*5,'end':(i+1)*5} for i,(name,_) in enumerate(BEATS)]}
    movie=PoolMovie(plan);samples=[]
    for i,shot in enumerate(plan['shots']):
        for q in (.12,.48,.78):
            im,_=movie.frame(shot['start']+q*5,[{'start':0,'end':40,'text':'Your legs shove water aside.'}])
            samples.append(im.resize((270,480)))
    sheet=Image.new('RGB',(270*6,480*3))
    for i,im in enumerate(samples):sheet.paste(im,((i//3)*270,(i%3)*480))
    sheet.save(review/'source-layouts.jpg')
