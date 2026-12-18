"""Extend the accepted v3 cutout renderer; no asset preparation or redesign."""
from pathlib import Path
import importlib.util
import math
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
spec = importlib.util.spec_from_file_location('cipher_v3', PROJECT/'approved-v3/motion_test.py')
v3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v3)
W,H,FPS = 720,1280,24
S = W/540
CYAN='#35e4ef'; AMBER='#ffbd6b'; WHITE='#eff7ff'; MUTED='#88a8c3'

def font(n,bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib.ttf' if bold else 'segoeui.ttf'),round(n*S))

def text(d,xy,value,n=18,fill=WHITE,bold=False,anchor=None):
    d.text(tuple(round(a*S) for a in xy),value,font=font(n,bold),fill=fill,anchor=anchor)

def line(d,pts,fill,width=2):
    d.line([(round(x*S),round(y*S)) for x,y in pts],fill=fill,width=max(1,round(width*S)),joint='curve')

def ellipse(d,box,fill=None,outline=None,width=1):
    d.ellipse(tuple(round(a*S) for a in box),fill=fill,outline=outline,width=round(width*S))

def rect(d,box,fill,r=0,outline=None,width=1):
    d.rounded_rectangle(tuple(round(a*S) for a in box),round(r*S),fill=fill,outline=outline,width=round(width*S))

def smooth(x):return v3.ease(x)

def wave(d,x,y,w,t,color=CYAN,amp=18,alpha=1):
    pts=[]
    for j in range(round(w)+1):
        env=max(0,math.sin(math.pi*j/w))**.6
        a=(math.sin(j*.13-t*6)+.28*math.sin(j*.29+t*3))*amp*env
        pts.append((x+j,y+a))
    line(d,pts,color,2.2)

def phone(d,x,y,t,scale=1):
    def b(a,b,c,e):return (x+a*scale,y+b*scale,x+c*scale,y+e*scale)
    rect(d,b(-66,-126,66,126),'#08101f',20*scale,'#4c7394',2)
    rect(d,b(-57,-116,57,116),'#102c46',14*scale)
    rect(d,b(-16,-108,16,-103),'#587b94',3*scale)
    ellipse(d,b(-5,-89,5,-79),fill='#ff8386')
    text(d,(x,y-58*scale),'VOICE NOTE',10*scale,MUTED,True,'mm')
    wave(d,x-46*scale,y-4*scale,92*scale,t,CYAN,14*scale)
    ellipse(d,b(-20,53,20,93),fill=CYAN)
    line(d,[(x-4*scale,y+64*scale),(x+9*scale,y+73*scale),(x-4*scale,y+82*scale)],'#102336',3*scale)

def path(d,points,t,color):
    line(d,points,'#234056' if color==CYAN else '#584532',2)
    # Multiple moving particles make the direction visible during held poses.
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:])];total=sum(lengths)
    for j in range(4):
        dist=((t*.5+j/4)%1)*total
        for a,b,length in zip(points,points[1:],lengths):
            if dist<=length:
                f=dist/length;x=a[0]+(b[0]-a[0])*f;y=a[1]+(b[1]-a[1])*f
                ellipse(d,(x-4,y-4,x+4,y+4),fill=color);break
            dist-=length

class Movie:
    def __init__(self,timing):
        self.timing=timing;self.shots=timing['shots'];self.duration=timing['duration']
        self.art=v3.Scene().art
        yy,xx=np.mgrid[0:H,0:W];v=np.clip(1-np.hypot((xx-W*.55)/(W*.9),(yy-H*.45)/H),0,1)
        arr=np.zeros((H,W,4),np.uint8)
        for k,(base,gain) in enumerate([(5,7),(13,17),(27,26)]):arr[:,:,k]=base+v*gain
        arr[:,:,3]=255;self.base=Image.fromarray(arr)

    def shot(self,t):
        for i,s in enumerate(self.shots):
            if t<s['end']:return i,s,max(0,t-s['start'])
        return len(self.shots)-1,self.shots[-1],self.shots[-1]['end']-self.shots[-1]['start']

    def pose(self,t):
        i,shot,u=self.shot(t);length=shot['end']-shot['start'];q=max(0,min(1,u/length))
        # Camera compositions are authored per beat. All v3 joint offsets stay unchanged.
        positions=[(155,702,1.45),(145,626,1.02),(270,808,2.0),(142,641,1.08),(142,653,.95),(247,754,1.45)]
        x,y,z=positions[i]
        z*=1+.025*smooth(q)
        pointing=(v3.pulse(u,.25,.9,max(1,length-1),max(1.1,length-.3)) if i in (1,3,4) else 0)
        recoil=v3.pulse(u,.1,.5,1.2,1.7) if i==0 else 0
        rot={'torso':-1.1*math.sin(t*2.1)-2*pointing+5*recoil,
             'head':3*pointing+1.5*math.sin(t*1.4+.6)-7*recoil,
             'upper_R':-5+math.sin(t*2.1+.8),'forearm_R':5-math.sin(t*2.1),
             'upper_L':5-80*pointing+math.sin(t*2.1),'forearm_L':-5-17*pointing,
             'hand_R':4.1,'hand_L':-3.8}
        tr={'root':v3.mat(x,y)@np.diag([z,z,1])}
        # Root and legs are fixed within each composition. Breathing lives in torso.
        for name in v3.SPECS:
            parent,_,_,_,xy=v3.SPECS[name]
            dx,dy=xy
            if name=='torso':dy+=.7*math.sin(t*2.1)
            tr[name]=tr[parent]@v3.mat(dx,dy,rot.get(name,0))
        tr['eyes']=tr['head']@v3.mat(2+3*pointing,-63)
        blink=1-.95*v3.pulse(t%3.7,3.1,3.17,3.23,3.32)
        expression='surprised' if (i==0 and .3<u<1.4) or (i==4 and u<.9) else 'happy' if i==5 and u>.7 else 'neutral'
        return tr,blink,expression,float(pointing>.18),i

    def character(self,t):
        tr,blink,expression,pointing,i=self.pose(t)
        layer=Image.new('RGBA',(W,H))
        for name in [n for a in v3.ORDER for n in ([a,'hand_point'] if a=='hand_L' else [a])]:
            if name=='hand_L' and pointing:continue
            if name=='hand_point' and not pointing:continue
            if name=='eyes':
                art=self.art['eyes_'+expression];anchor=(.5,.5);a=tr['eyes']@np.diag([1,blink,1])
            elif name=='hand_point':
                art=self.art[name];anchor=v3.POINT_HAND['anchor'];a=tr['hand_L']@v3.mat(deg=v3.POINT_HAND['rotation'])
            else:
                art=self.art[name];anchor=v3.SPECS[name][3];a=tr[name]
            a=np.diag([S,S,1])@a@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height)
            corners=a@np.array([[0,art.width,art.width,0],[0,0,art.height,art.height],[1,1,1,1]])
            x0=max(0,math.floor(corners[0].min())-2);y0=max(0,math.floor(corners[1].min())-2)
            x1=min(W,math.ceil(corners[0].max())+2);y1=min(H,math.ceil(corners[1].max())+2)
            if x1<=x0 or y1<=y0:continue
            inv=np.linalg.inv(v3.mat(-x0,-y0)@a)
            piece=art.transform((x1-x0,y1-y0),Image.Transform.AFFINE,tuple(inv[:2,:].flat),Image.Resampling.BICUBIC)
            layer.alpha_composite(piece,(x0,y0))
        return layer

    def graphics(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im);i,shot,u=self.shot(t)
        # Restrained moving environmental marks, no title cards or progress labels.
        for j in range(8):
            x=(50+j*79+t*3)%570-15;y=280+(j*113)%540
            line(d,[(x,y),(x+14,y)],'#163049',1)
        text(d,(32,38),'CURIOSITY RENDERED',9,MUTED,True)
        text(d,(508,38),'CIPHER',9,CYAN,True,'ra')
        if i==0:
            text(d,(32,119),'WHO IS THAT?',38,WHITE,True)
            text(d,(34,173),'Your voice note has an explanation.',14,MUTED)
            phone(d,387,457+4*math.sin(u*2),t,1.27)
            if .35<u<1.4:text(d,(245,368),'?!',35,AMBER,True)
        elif i==1:
            text(d,(32,112),'ONE ROUTE:',18,MUTED,True)
            text(d,(32,142),'THROUGH THE AIR',31,CYAN,True)
            wave(d,315,439,160,t,CYAN,19)
            path(d,[(185,510),(244,496),(273,454),(193,430)],t,CYAN)
            for j in range(3):
                r=12+((u*25+j*18)%60)
                d.arc(tuple(round(v*S) for v in (334-r,434-r,334+r,434+r)),145,215,fill=CYAN,width=2)
            text(d,(330,585),'LIVE VOICE',16,CYAN,True)
        elif i==2:
            text(d,(32,112),'PLUS A ROUTE',22,WHITE,True)
            text(d,(32,147),'INSIDE YOUR HEAD',31,AMBER,True)
            # These graphic paths remain outside the face silhouette; never add facial features.
            path(d,[(430,650),(463,562),(457,449),(423,402)],t,AMBER)
            path(d,[(109,650),(76,562),(82,449),(116,402)],t+.3,AMBER)
            text(d,(270,713),'BONE CONDUCTION',17,AMBER,True,'mm')
            text(d,(270,748),'Vibrations reach the inner ears',13,MUTED,False,'mm')
        elif i==3:
            text(d,(32,112),'THE MIC GETS',22,WHITE,True)
            text(d,(32,147),'THE AIRBORNE PART',30,CYAN,True)
            phone(d,394,443,t,1.05)
            path(d,[(215,439),(257,439),(294,439),(330,439)],t,CYAN)
            text(d,(346,630),'RECORDED',14,CYAN,True)
        elif i==4:
            text(d,(32,112),'PLAYBACK:',21,MUTED,True)
            text(d,(32,147),'ONE PATH MISSING',31,WHITE,True)
            wave(d,282,365,210,t,CYAN,19)
            text(d,(282,319),'AIR',14,CYAN,True)
            fade=1-smooth((u-.5)/1.2)
            color=tuple(round(a*fade+b*(1-fade)) for a,b in zip((255,189,107),(30,41,54)))
            wave(d,282,506,210,t,color,18*fade+1)
            text(d,(282,458),'INTERNAL VIBRATIONS',11,AMBER,True)
            if u>1.1:line(d,[(295,494),(478,518)],AMBER,2)
        else:
            text(d,(270,131),'SAME YOU.',39,WHITE,True,'mm')
            text(d,(270,180),'DIFFERENT MIX.',35,CYAN,True,'mm')
            wave(d,72,281,396,t,CYAN,12)
            # Amber and cyan faders are a metaphor, not measured audio signals.
            for x,color,phase in [(435,CYAN,0),(477,AMBER,.8)]:
                line(d,[(x,455),(x,630)],'#2a4459',3)
                y=545+40*math.sin(u*1.3+phase)
                rect(d,(x-10,y-8,x+10,y+8),color,4)
            text(d,(432,672),'YOUR MIX',11,MUTED,True)
        return im

    def caption(self,im,cue):
        if not cue:return im
        d=ImageDraw.Draw(im);words=cue['text'].split();lines=[];current=''
        for w in words:
            test=(current+' '+w).strip()
            if d.textlength(test,font=font(24,True))>450*S and current:
                lines.append(current);current=w
            else:current=test
        if current:lines.append(current)
        lines=lines[:2];y=826
        rect(d,(25,y-17,515,y+len(lines)*34+13),'#070e1c',15)
        for j,value in enumerate(lines):text(d,(270,y+j*34),value,24,WHITE,True,'mt')
        return im

    def frame(self,t,cues=()):
        im=self.graphics(t);im.alpha_composite(self.character(t))
        cue=next((c for c in cues if c['start']<=t<c['end']),None)
        return self.caption(im,cue).convert('RGB')

def preview():
    story=json.loads((ROOT/'story.json').read_text());cursor=.15;shots=[]
    for s in story['shots']:
        length=max(3.4,len(s['text'].split())/2.7)+s['pause']
        shots.append(dict(s,start=cursor,end=cursor+length,speech_end=cursor+length-s['pause']));cursor+=length
    movie=Movie({'shots':shots,'duration':cursor})
    out=ROOT/'review';out.mkdir(exist_ok=True)
    contact=Image.new('RGB',(1080,1280))
    for i,s in enumerate(shots):
        t=s['start']+min(1.7,(s['end']-s['start'])/2)
        im=movie.frame(t,[{'start':s['start'],'end':s['end'],'text':s['text'].split('.')[0]+'.'}])
        im.save(out/f'layout-{i+1}.png')
        contact.paste(im.resize((360,640)),((i%3)*360,(i//3)*640))
    contact.save(out/'layout-review.jpg',quality=95)
    print('Prepared six layout previews; not final rendered-edit review.')

if __name__=='__main__':preview()
