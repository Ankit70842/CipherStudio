"""Landscape Moon-football opening using the accepted football rig.

Original code-native scenery; hypothetical life support, real gravity model.
"""
from pathlib import Path
import sys,json,math,importlib.util
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent
spec=importlib.util.spec_from_file_location('accepted_football_scene',PROJECT/'second-explainer/ronaldo-knuckleball/scene.py')
football=importlib.util.module_from_spec(spec);spec.loader.exec_module(football)
np,Image,ImageDraw,v3=football.np,football.Image,football.ImageDraw,football.v3
from PIL import ImageFont
FPS=24;WIDTH=1280;HEIGHT=720
BEATS=[(b['id'],b['text']) for b in json.loads((ROOT/'story.json').read_text())['beats']]

def font(n):return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',n)
def projectile(t,vx=16.,vy=12.,g=1.62):
    t=max(0,min(float(t),2*vy/g));return vx*t,vy*t-.5*g*t*t
def draw_ball(im,x,y,r=25,angle=0):
    d=ImageDraw.Draw(im);d.ellipse((x-r,y-r,x+r,y+r),fill='#f1ede0',outline='#152231',width=2)
    points=[(x+math.cos(angle+i*math.tau/5)*r*.42,y+math.sin(angle+i*math.tau/5)*r*.42) for i in range(5)]
    d.polygon(points,fill='#263949')
    for i in range(3):
        a=angle+i*math.tau/3;d.line([(x+math.cos(a)*r*.45,y+math.sin(a)*r*.45),(x+math.cos(a)*r*.94,y+math.sin(a)*r*.94)],fill='#263949',width=2)


class MoonMovie:
    def __init__(self,plan):
        self.plan=plan;self.player=football.FootballActor();self.keeper=football.FootballActor(goalkeeper=True)
        self.backdrop=self.make_backdrop()
    def make_backdrop(self):
        im=Image.new('RGBA',(WIDTH,HEIGHT),'#071323');d=ImageDraw.Draw(im);rng=np.random.default_rng(2811)
        for x,y in zip(rng.integers(18,1260,65),rng.integers(15,295,65)):
            d.ellipse((int(x),int(y),int(x)+1,int(y)+1),fill='#587184')
        d.ellipse((999,45,1125,171),fill='#387d96',outline='#a8d3d8',width=2)
        d.polygon([(1013,80),(1040,62),(1060,84),(1047,113),(1027,102)],fill='#719677')
        d.polygon([(1072,105),(1108,91),(1117,119),(1086,145)],fill='#719677')
        d.polygon([(0,330),(95,273),(196,308),(310,255),(437,328),(588,280),(745,324),(936,271),(1080,320),(1280,278),(1280,720),(0,720)],fill='#465967')
        d.rectangle((0,370,1280,720),fill='#65747c')
        d.polygon([(0,449),(1280,398),(1280,720),(0,720)],fill='#718087')
        for x,y,w in ((80,435,75),(440,470,90),(815,410,65),(1130,470,92),(680,603,118),(118,641,86)):
            d.ellipse((x,y,x+w,y+w*.24),fill='#576a74',outline='#87949a',width=2)
        d.line([(15,579),(1265,579)],fill='#c0c8c2',width=2)
        d.line([(45,579),(170,390),(1170,390)],fill='#a8b5b5',width=2)
        # Broad goal and a small unmoving beacon; no flags waving in a vacuum.
        for x in range(950,1201,25):d.line([(x,368),(x,579)],fill='#81969a')
        for y in range(369,580,25):d.line([(950,y),(1200,y)],fill='#81969a')
        d.line([(950,579),(950,368),(1200,368),(1200,579)],fill='#e5e6dc',width=5)
        d.rectangle((71,367,77,423),fill='#a8b7bd');d.ellipse((65,356,83,374),fill='#d9a567')
        return im
    def draw_actor(self,im,actor,q,x=143.,factor=.55,top=0.,jump=0.):
        layer=Image.new('RGBA',(football.W,football.H));actor.mode='keeper' if actor is self.keeper else 'kick'
        transforms=actor.draw(layer,float(np.clip(q,0,1)))
        resized=layer.resize((round(football.W*factor),round(football.H*factor)),Image.Resampling.LANCZOS)
        im.alpha_composite(resized,(round(x),round(top-jump)))
        # Clearly fictional transparent life-support bubble; head pixels unchanged.
        hp=transforms['head']@np.array([0,-75,1]);cx=x+hp[0]*football.S*factor;cy=top-jump+hp[1]*football.S*factor
        radius=58*factor/.55;d=ImageDraw.Draw(im)
        d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline='#8bbbc5',width=2)
        d.arc((cx-radius+7,cy-radius+7,cx+radius-7,cy+radius-7),210,252,fill='#d4e3df',width=3)
        return transforms
    def comparison(self,im,t,focused=False):
        d=ImageDraw.Draw(im)
        for left,g,label in ((40,9.81,'EARTH'),(660,1.62,'MOON')):
            d.rounded_rectangle((left,190,left+580,590),18,fill='#13283b',outline='#3c5c6b',width=2)
            d.text((left+25,211),label,font=font(22),fill='#a6c7d2')
            baseline=548;origin=left+55
            flight=min(t,24/g);points=[]
            for at in np.linspace(0,flight,60):
                xx,yy=projectile(at,vx=8,vy=12,g=g);points.append((origin+xx*10,baseline-yy*10))
            if len(points)>1:d.line(points,fill='#79a7ba',width=3)
            xx,yy=projectile(t,vx=8,vy=12,g=g);draw_ball(im,origin+xx*10,baseline-yy*10,24,t*.4)
            d.line([(left+22,575),(left+558,575)],fill='#7c909c',width=2)
    def frame(self,t,cues=()):
        shot=next((s for s in self.plan['shots'] if t<s['end']),self.plan['shots'][-1]);length=shot['end']-shot['start'];u=t-shot['start'];q=float(np.clip(u/length,0,1));name=shot['id'];im=self.backdrop.copy();d=ImageDraw.Draw(im);motion={}
        if name=='kick':
            motion=self.draw_actor(im,self.player,q)
            self.draw_actor(im,self.keeper,min(.3,q*.35),x=982,factor=.36,top=200)
            flight=max(0,u-length*.32);px,py=projectile(flight)
            draw_ball(im,347+px*4,570-py*4,24,flight*.4)
        elif name=='setup':
            motion=self.draw_actor(im,self.player,.88,x=325,factor=.58,top=-32)
            self.draw_actor(im,self.keeper,.05,x=776,factor=.5,top=53)
            # Durable vacuum-ball cutaway: large ball inside a simple original case.
            d.rounded_rectangle((91,330,286,546),18,fill='#253b4c',outline='#80a9b6',width=3)
            draw_ball(im,188,433,61,q*.3)
        elif name in ('gravity','compare'):
            simtime=q*3.1 if name=='gravity' else q*3.1
            self.comparison(im,simtime)
        elif name=='return':
            motion=self.draw_actor(im,self.player,.86,x=70)
            # A wide arc with a visible landing is a physically computed demonstration.
            flight=q*24/1.62;px,py=projectile(flight)
            points=[]
            for at in np.linspace(0,flight,80):
                ax,ay=projectile(at);points.append((205+ax*4,558-ay*4))
            if len(points)>1:d.line(points,fill='#a0b6b7',width=3)
            draw_ball(im,205+px*4,558-py*4,27,flight*.3)
        else:
            # Same jump impulse: one coherent body trajectory, preparatory bend,
            # delayed arm spread and controlled return rather than independent bobbing.
            flight=max(0,u-.45);flight=min(flight,6/1.62);height=max(0,3*flight-.81*flight*flight)*35
            poseq=football.channel(q,[(0,.05),(.16,.35),(.40,.62),(.77,.70),(1,.92)])
            motion=self.draw_actor(im,self.keeper,poseq,x=495,factor=.62,top=-75,jump=height)
            draw_ball(im,913,234+18*q,32,q*.4)
            d.ellipse((615,575,748,586),fill='#445964')
        cue=next((c for c in cues if c['start']<=t<c['end']),None)
        if cue:
            lines=[];current=''
            for word in cue['text'].split():
                test=(current+' '+word).strip()
                if d.textlength(test,font=font(33))>1120 and current:lines.append(current);current=word
                else:current=test
            if current:lines.append(current)
            if len(lines)>2:raise ValueError('More than two caption lines')
            d.rounded_rectangle((33,631,1247,709),14,fill='#081525')
            start=654 if len(lines)==2 else 671
            for j,value in enumerate(lines):d.text((640,start+j*34),value,font=font(33),fill='#f2f2e5',anchor='mm')
        return im.convert('RGB'),motion

FootballMovie=MoonMovie
