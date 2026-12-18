"""Direct five-beat cut, using the accepted artwork and existing IK renderer."""
from visuals_lively import *

class DirectMovie(LivelyMovie):
    def action(self,t):
        i,s,u=self.shot(t)
        if i==2:return 0,None,'relaxed'
        if i==4:return v3.pulse(u,0,.4,.65,1.15),(365,542.05),'point'
        return super().action(t)

    def pose(self,t):
        tr,blink,expression,pointing,i=super().pose(t)
        _,s,u=self.shot(t);length=s['end']-s['start']
        if i==2:
            # The problematic head-scratch/return is removed. Leave room for the
            # attached mechanism overlay and retain the approved joint offsets.
            camera=v3.mat(0,75)@np.diag([.85,.85,1])
            tr={name:camera@a for name,a in tr.items()}
        attention=v3.pulse(u,0,.12,max(.2,length-.55),max(.3,length-.2))
        gaze=11*attention if i in (0,3,4) else 8*attention
        tr['eyes']=tr['head']@v3.mat(2+gaze,-63)@np.diag([.82 if gaze>6 else 1,1,1])
        if i==4 and u>1.3:expression='happy'
        return tr,blink,expression,pointing,i

    def graphics(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im);i,s,u=self.shot(t)
        text(d,(32,38),'CURIOSITY RENDERED',9,MUTED,True)
        if i==0:
            text(d,(32,111),'WHY YOUR VOICE',30,WHITE,True)
            text(d,(32,151),'SOUNDS DIFFERENT',30,CYAN,True)
            rect(d,(312,615,478,626),'#213d53',5);device(d,395,480,t if u>.43 else 0,1.05)
            if .43<u<.8:
                r=20+(u-.43)*65;ellipse(d,(395-r,556.65-r,395+r,556.65+r),outline=CYAN,width=2)
            if .95<u<1.65:text(d,(238,366),'?!',31,AMBER,True)
            if u>2.2:
                text(d,(332,252),'AIR + BONE',15,AMBER,True)
        elif i==1:
            text(d,(32,112),'01 / THROUGH AIR',29,CYAN,True)
            wave(d,315,438,160,t,CYAN,16)
            path(d,[(200,502),(250,491),(276,453),(208,432)],t,CYAN)
        elif i==2:
            text(d,(32,112),'02 / THROUGH BONE',27,AMBER,True)
            text(d,(32,156),'Vibrations reach the inner ears',17,MUTED)
            text(d,(350,594),'SYMBOLIC PATH',10,MUTED,True)
        elif i==3:
            text(d,(32,112),'WHAT THE MIC GETS',29,CYAN,True)
            rect(d,(280,624,450,635),'#213d53',5);device(d,365,490,t,1.05)
            if u>.55:path(d,[(242,446),(282,427),(319,407),(356,393)],t,CYAN)
            text(d,(340,675),'AIR',16,CYAN,True)
            if .50<u<.85:ellipse(d,(349,386,381,418),outline=AMBER,width=2)
        else:
            text(d,(32,112),'LIVE: AIR + BONE',26,AMBER,True)
            text(d,(32,155),'PLAYBACK: AIR',28,CYAN,True)
            rect(d,(300,590,430,601),'#213d53',5);device(d,365,480,t,.85)
            if u>.44:path(d,[(308,477),(260,477),(220,462),(193,457)],t,CYAN)
            if .4<u<.8:
                r=17+(u-.4)*65;ellipse(d,(365-r,542.05-r,365+r,542.05+r),outline=CYAN,width=2)
            text(d,(280,687),'Internal contribution absent',14,AMBER,True)
        return im

    def character(self,t):
        im=super().character(t);i,s,u=self.shot(t)
        if i==2:
            tr,*_=self.pose(t)
            head=tr['head'];neck=(head@np.array([0,0,1]))[:2]
            ear=(head@np.array([62,-63,1]))[:2]
            # Overlay is explanatory graphics on the unchanged face/body, not
            # a new facial feature or claimed anatomical cross-section.
            points=[tuple(neck),(neck[0]+35,neck[1]-28),(ear[0]-20,ear[1]+25),tuple(ear)]
            d=ImageDraw.Draw(im);path(d,points,t,AMBER)
            for j in range(2):
                r=9+(u*17+j*12)%29
                d.arc(tuple(round(a*S) for a in (ear[0]-r,ear[1]-r,ear[0]+r,ear[1]+r)),225,315,fill=AMBER,width=2)
        return im

def check_and_preview(timing,out):
    movie=DirectMovie(timing);out.mkdir(parents=True,exist_ok=True)
    contact=Image.new('RGB',(1080,1280),'#07101c')
    worst=0
    for i,shot in enumerate(timing['shots']):
        t=shot['start']+[.55,.8,.9,.65,.5][i]
        im=movie.frame(t);im.save(out/f'design-{i}.png')
        contact.paste(im.resize((360,640)),((i%3)*360,(i//3)*640))
        for t in np.linspace(shot['start'],shot['end']-.001,24):
            tr,_,_,pointing,_=movie.pose(float(t))
            for name in ['upper_L','forearm_L','hand_L']:
                art=movie.art[name];ax,ay=v3.SPECS[name][3]
                a=tr[name]@v3.mat(-ax*art.width,-ay*art.height)
                x=a@np.array([[0,art.width,art.width,0],[0,0,art.height,art.height],[1,1,1,1]])
                worst=max(worst,float(x[0].max()))
                if i==2:assert x[0].min()>=4 and x[0].max()<=536,'Bone-scene arm leaves frame'
    contact.save(out/'design-review.jpg',quality=94)
    print('PASS: 120 sampled poses; formerly clipped bone-scene arm stays inside frame. Maximum arm x:',round(worst,1))

if __name__=='__main__':
    story=json.loads((ROOT/'story-direct-v3.json').read_text());shots=[];cursor=.1
    for s in story['shots']:
        duration=max(2.5,len(s['text'].split())/3.0)
        shots.append(dict(s,start=cursor,speech_end=cursor+duration,end=cursor+duration+s['pause']));cursor=shots[-1]['end']
    check_and_preview({'duration':cursor,'shots':shots},ROOT/'review/direct-v3')
