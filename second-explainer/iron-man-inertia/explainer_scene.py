"""One Iron Man explainer, extending the owner-approved movement sample."""
from stickman_sample_v3 import Sample
from flight_scene import ROOT,PROJECT,v3,np,Image,ImageDraw,W,H,FPS,S,blit,rect,line,ellipse,font
from body_mechanics_v2 import channel
import json,math

BEATS=[
 ('hook',"Iron Man's suit survives the crash. But how does Tony?"),
 ('rigid',"Imagine running into a wall while wearing a metal box. The box might stay perfect, but you still slam into the inside."),
 ('answer',"So stronger armor is only part of the answer. Tony also needs a gentler stop."),
 ('mat',"Think about landing on a thick crash mat. It squashes as you land, giving your body more room to slow down."),
 ('liner',"His suit could use cushioning that compresses, while supports hold his body securely and spread the impact."),
 ('brake',"Even better, his thrusters could slow him down before he hits anything, like braking before a collision."),
 ('limit',"Together, those could help him survive. But there's a limit: a thin suit has very little room to cushion a huge crash."),
 ('end',"For the biggest movie impacts, Tony still needs some fictional technology.")]
assert ' '.join(t for _,t in BEATS)==json.loads((ROOT/'story.json').read_text())['narration']

def phased(f,points):return channel(f,points)

class Explainer:
    def __init__(self,plan):
        self.plan=plan;self.actor=Sample();self.art=self.actor.art

    def context(self,t):
        shot=next((s for s in self.plan['shots'] if t<s['end']),self.plan['shots'][-1])
        u=t-shot['start'];f=max(0,min(1,u/max(.01,shot['end']-shot['start'])))
        return shot['id'],u,f,shot

    def stage(self,floor=790):
        im=self.actor.sky.copy();d=ImageDraw.Draw(im)
        for x,y,w in [(0,640,68),(78,690,65),(410,650,58),(478,607,62)]:
            rect(d,(x,y,x+w,floor),'#334d5c',2)
            for at in (y+20,y+52):line(d,[(x+12,at),(x+w-12,at)],'#496571',2)
        rect(d,(0,floor,540,960),'#263c49');line(d,[(0,floor),(540,floor)],'#79919a',3)
        return im

    def draw_actor(self,tau,z=1,dx=0,dy=0,palm=False,boots=False,upper_only=False):
        tr,blink,expression,*_=self.actor.pose(tau);g=v3.mat(dx,dy)@np.diag([z,z,1])
        im=Image.new('RGBA',(W,H))
        if boots:
            for side in ('R','L'):
                boot=g@tr['shoe_'+side]
                self.actor.jet(im,(boot@np.array([0,35,1]))[:2],[0,1],.75,tau)
        if palm:
            hand=g@tr['hand_L'];self.actor.jet(im,(hand@np.array([0,17,1]))[:2],[1,0],.85,tau)
        order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
               'upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']
        for name in order:
            if upper_only and name.startswith(('thigh','shin','shoe')):continue
            if name=='eyes':art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            elif name=='torso':art=self.actor.curved_torso(tau);anchor=(.5,.94);matrix=tr[name]
            else:art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            blit(im,art,g@matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return im,{n:g@m for n,m in tr.items()}

    def liner(self,im,f,thin=False,combine=False):
        d=ImageDraw.Draw(im)
        # A close cutaway of one suit section, with an intact rigid outer wall.
        outer=(140,280,400,735)
        rect(d,outer,'#662a35',30,'#d8ad68',5)
        rect(d,(158,298,382,717),'#152b3a',20)
        travel=phased(f,[(0,0),(.16,0),(.62,1),(.87,1),(1,.90)])
        gap=12 if thin else 49
        body_x=(280 if thin else 240)+travel*(gap-4)
        # Liner's inner edge moves; outer edge stays tied to the shell.
        inner_right=body_x+73
        rect(d,(inner_right,324,378,690),'#35a4ba',8)
        for y in range(340,680,39):line(d,[(inner_right+4,y),(375,y)],'#88d5d7',2)
        rect(d,(body_x-62,326,body_x+71,688),'#17202f',23,'#6c8391',2)
        if combine:
            # Supports attach on both sides and stay snug on the inner mass.
            for y in (397,577):
                rect(d,(160,y,380,y+16),'#c4ab7a',5)
                rect(d,(body_x-35,y-3,body_x+44,y+19),'#ded0aa',4)
        if thin:
            line(d,[(382,309),(382,707)],'#efb27d',3)
            # Show the finite available gap reaching its stop, no injury claim.
            for y in (360,620):line(d,[(inner_right+2,y),(376,y)],'#e0b56d',3)

    def render_layers(self,t):
        name,u,f,shot=self.context(t);im=self.stage();actor_layer=Image.new('RGBA',(W,H));motion={}
        d=ImageDraw.Draw(im)
        if name in ('hook','brake'):
            # Owner-approved airborne silhouette; forward travel decelerates
            # while palm exhaust points against the travel direction.
            tau=phased(f,[(0,1.48),(.48,1.98),(.78,2.43),(1,2.78)])
            x=phased(f,[(0,-65),(.30,-12),(.65,9),(1,13)])
            dy=92 if name=='hook' else 104
            actor_layer,motion=self.draw_actor(tau,.84,x,dy,palm=f>.15 and f<.80,boots=True)
            ellipse(d,(150,783,355,797),fill='#17333f')
            if name=='brake':
                # Obstacle stays visibly beyond the stopped figure.
                rect(d,(448,362,485,790),'#475c66',5,'#a4b5bc',2)
        elif name=='rigid':
            # Cropped torso close-up avoids pretending a frontal cutout is a
            # running side view. A shell and its occupant share one approach.
            approach=phased(f,[(0,0),(.44,1),(.50,1),(1,1)])
            cx=170+approach*160
            lag=phased(f,[(0,0),(.44,0),(.54,9),(.67,6),(.80,7),(1,7)])
            rect(d,(421,257,472,790),'#536875',3,'#adbcc4',2)
            rect(d,(cx-90,267,cx+90,665),'#632c37',18,'#d5b37a',4)
            rect(d,(cx-77,282,cx+77,651),'#152b3a',12)
            tau=phased(f,[(0,.34),(.44,.65),(.56,.80),(.78,.48),(1,.42)])
            root=self.actor.pose(tau)[0]['root'][:2,2]
            actor_layer,motion=self.draw_actor(tau,.82,cx+lag-root[0]*.82,0,upper_only=True)
            # Keep the occupant inside the cutaway boundary, never through it.
            mask=Image.new('L',(W,H));md=ImageDraw.Draw(mask)
            md.rounded_rectangle(tuple(round(a*S) for a in (cx-75,284,cx+75,649)),radius=12,fill=255)
            actor_layer.putalpha(Image.fromarray(np.minimum(np.array(actor_layer.getchannel('A')),np.array(mask))))
            # Supports engage at the stop, demonstrating transferred motion.
            if f>.44:
                line(ImageDraw.Draw(actor_layer),[(cx-73,506),(cx+73,506)],'#d0c09a',7)
        elif name in ('answer','liner','limit'):
            self.liner(im,f,thin=name=='limit',combine=name=='liner')
        elif name=='mat':
            # First a physical landing, then a closer view of mat compression.
            if f<.68:
                tau=phased(f,[(0,2.22),(.31,2.91),(.43,3.23),(.68,3.90),(1,4.4)])
                compression=phased(f,[(0,0),(.31,0),(.43,30),(.58,15),(.68,8),(1,0)])
                top=715+compression
                rect(d,(135,top,397,790),'#277d8e',17,'#77c7d2',3)
                for y in (top+17,top+32):line(d,[(154,y),(378,y)],'#4198a7',2)
                actor_layer,motion=self.draw_actor(tau,.80,20,top-.8*860,boots=f<.28)
            else:
                k=phased(f,[(.68,0),(.82,1),(1,.85)])
                rect(d,(115,510+70*k,425,760),'#287f8e',18,'#79ced5',3)
                for j in range(4):line(d,[(133,540+70*k+j*(170-70*k)/4),(407,540+70*k+j*(170-70*k)/4)],'#65adba',3)
                rect(d,(150,440+70*k,391,515+70*k),'#77333f',13,'#e3c180',3)
        elif name=='end':
            tau=phased(f,[(0,3.30),(.6,4.20),(1,4.65)])
            actor_layer,motion=self.draw_actor(tau,.92,23,790-.92*860)
        im.alpha_composite(actor_layer)
        return im,motion

    def caption(self,im,cue):
        if not cue:return im
        d=ImageDraw.Draw(im);words=cue['text'].split();lines=[];current=''
        for word in words:
            trial=(current+' '+word).strip()
            if d.textbbox((0,0),trial,font=font(23,True))[2]<=470*S:current=trial
            else:lines.append(current);current=word
        if current:lines.append(current)
        if len(lines)>2:raise ValueError('Caption exceeds two readable lines')
        top=856
        rect(d,(24,top-12,516,top+len(lines)*33+10),'#0b1522',11)
        for j,value in enumerate(lines):
            d.text((270*S,(top+j*33)*S),value,font=font(23,True),fill='#f0f7ff',anchor='mt')
        return im

    def frame(self,t,cues=()):
        im,motion=self.render_layers(t)
        cue=next((c for c in cues if c['start']<=t<c['end']),None)
        return self.caption(im,cue).convert('RGB'),motion

def preview():
    out=ROOT/'review/full-v1';out.mkdir(parents=True,exist_ok=True)
    shots=[dict(id=name,text=text,start=i*6,end=(i+1)*6) for i,(name,text) in enumerate(BEATS)]
    m=Explainer(dict(duration=48,shots=shots));sheet=Image.new('RGB',(1080,1920))
    for i,shot in enumerate(shots):
        f=.43 if shot['id']=='mat' else .55;t=shot['start']+6*f
        cue=dict(start=shot['start'],end=shot['end'],text=' '.join(shot['text'].split()[:7]))
        im,_=m.frame(t,[cue]);tile=im.resize((270,480));ImageDraw.Draw(tile).text((8,8),shot['id'],fill='white')
        sheet.paste(tile,((i%4)*270,(i//4)*480))
    # Two rows used; no empty rows in the actual delivered contact sheet.
    sheet.crop((0,0,1080,960)).save(out/'source-layout.jpg')
    print('Eight scene layouts prepared; full video not rendered.')

if __name__=='__main__':preview()
