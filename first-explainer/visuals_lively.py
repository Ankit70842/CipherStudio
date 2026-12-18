"""Topic-driven acting on the unchanged accepted v3 cutout and measured pivots."""
from visuals import *

def device(d,x,y,t,scale=1):
    phone(d,x,y,t,scale)
    cy=y+73*scale
    ellipse(d,(x-20*scale,cy-20*scale,x+20*scale,cy+20*scale),fill=CYAN)
    d.polygon([(round(a*S),round(b*S)) for a,b in [(x-5*scale,cy-9*scale),(x+10*scale,cy),(x-5*scale,cy+9*scale)]],fill='#102336')

class LivelyMovie(Movie):
    def slider_y(self,u,length):
        drag_time=min(max(0,u-.65),max(0,length-1.8))
        return 510+30*math.sin(drag_time*1.5)

    def action(self,t):
        i,s,u=self.shot(t);length=s['end']-s['start']
        if i==0:
            return v3.pulse(u,0,.42,.72,1.18),(395,556.65),'point'
        if i==2:
            return v3.pulse(u,.05,.65,max(.9,length-1.05),max(1,length-.3)),(398,408),'relaxed'
        if i==3:
            return v3.pulse(u,.02,.55,.9,1.45),(365,401.8),'point'
        if i==5:
            return v3.pulse(u,.05,.65,max(1,length-1.15),max(1.1,length-.4)),(435,self.slider_y(u,length)),'point'
        return 0,None,'relaxed'

    def pose(self,t):
        i,s,u=self.shot(t);length=s['end']-s['start'];q=max(0,min(1,u/length))
        x,y,z=[(120,650,1.30),(160,626,1.02),(270,808,2.0),(175,641,1.08),(160,653,.95),(167,754,1.45)][i]
        reach,target,kind=self.action(t)
        recoil=v3.pulse(u,.78,1.10,1.8,2.35) if i==0 else 0
        listen=v3.pulse(u,.1,.6,max(.8,length-.7),length) if i==1 else 0
        puzzled=v3.pulse(u,.15,.7,max(.8,length-.7),length) if i==4 else 0
        rot={'torso':.7*math.sin(t*2.1)+9*recoil-3*listen+2*puzzled,
             'head':-12*recoil+7*listen-8*puzzled+(4*reach if i==2 else 0),
             'upper_R':-5-5*listen,'forearm_R':5+8*listen,
             'upper_L':5,'forearm_L':-5,'hand_R':4.1,'hand_L':-3.8}
        transforms={'root':v3.mat(x,y)@np.diag([z,z,1])}

        def resolve():
            for name in v3.SPECS:
                parent,_,_,_,xy=v3.SPECS[name]
                dx,dy=xy
                if name=='torso':dy+=.6*math.sin(t*2.1)
                transforms[name]=transforms[parent]@v3.mat(dx,dy,rot.get(name,0))
        resolve()
        if reach and target:
            # Two-link IK uses the exact corrected shoulder/elbow/wrist offsets.
            # End effector is the source pointing fingertip or relaxed-hand center.
            shoulder=transforms['torso']@v3.mat(*v3.SPECS['upper_L'][4])
            local=np.linalg.inv(shoulder)@np.array([*target,1])
            a=np.array(v3.SPECS['forearm_L'][4],float)
            if kind=='point':
                tip=np.array([50-55*.10,15-31*.51,1])
                tip=(v3.mat(deg=90)@tip)[:2]
            else:
                tip=np.array([14-28*.555,18-37*.10])
            b=np.array(v3.SPECS['hand_L'][4],float)+(v3.mat(deg=-3.8)[:2,:2]@tip)
            la,lb=np.linalg.norm(a),np.linalg.norm(b)
            distance=np.linalg.norm(local[:2])
            cosine=np.clip((distance**2-la**2-lb**2)/(2*la*lb),-1,1)
            elbow=-math.acos(cosine)
            upper=math.atan2(local[1],local[0])-math.atan2(lb*math.sin(elbow),la+lb*math.cos(elbow))-math.atan2(a[1],a[0])
            fore=elbow-math.atan2(b[1],b[0])+math.atan2(a[1],a[0])
            rot['upper_L']=5+(math.degrees(upper)-5)*reach
            rot['forearm_L']=-5+(math.degrees(fore)+5)*reach
            resolve()
        gaze=(4*reach if i in (0,3,5) else 4*listen if i==1 else -3*puzzled)
        transforms['eyes']=transforms['head']@v3.mat(2+gaze,-63)
        blink=1-.95*v3.pulse(t%3.7,3.1,3.17,3.23,3.32)
        expression='surprised' if recoil>.25 or (i==4 and u>.5 and u<1.7) else 'happy' if i==5 and u>length-1.5 else 'neutral'
        pointing=float(kind=='point' and reach>.12)
        return transforms,blink,expression,pointing,i

    def graphics(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im);i,s,u=self.shot(t);reach,target,kind=self.action(t)
        text(d,(32,38),'CURIOSITY RENDERED',9,MUTED,True)
        text(d,(508,38),'CIPHER',9,CYAN,True,'ra')
        if i==0:
            text(d,(32,119),'WHO IS THAT?',38,WHITE,True)
            text(d,(34,173),'You press play. Your brain objects.',14,MUTED)
            # Visible support makes the device a prop he can approach and touch.
            rect(d,(312,615,478,626),'#213d53',5)
            device(d,395,480,t if u>.43 else 0,1.05)
            if .43<u<.82:
                r=20+(u-.43)*70;ellipse(d,(395-r,556.65-r,395+r,556.65+r),outline=CYAN,width=2)
            if .95<u<1.8:text(d,(239,374),'?!',35,AMBER,True)
        elif i==1:
            text(d,(32,112),'YOU HEAR TWO ROUTES',26,WHITE,True)
            text(d,(32,153),'First: through the air',21,CYAN,True)
            wave(d,315,439,160,t,CYAN,19)
            path(d,[(200,502),(244,486),(273,454),(209,430)],t,CYAN)
            text(d,(330,585),'AIR CONDUCTION',13,CYAN,True)
        elif i==2:
            text(d,(32,112),'AND THROUGH',24,WHITE,True)
            text(d,(32,150),'YOUR OWN SKULL',31,AMBER,True)
            # His hand goes to his ear while the symbolic vibrations appear.
            for j in range(3):
                r=17+((u*24+j*17)%53)
                d.arc(tuple(round(v*S) for v in (398-r,408-r,398+r,408+r)),225,320,fill=AMBER,width=2)
            path(d,[(94,600),(84,510),(117,424)],t,AMBER)
            text(d,(270,714),'BONE CONDUCTION',17,AMBER,True,'mm')
            text(d,(270,748),'Vibrations reach the inner ears',13,MUTED,False,'mm')
        elif i==3:
            text(d,(32,112),'NOW RECORD IT.',31,WHITE,True)
            text(d,(32,157),'The mic gets the airborne part.',19,CYAN)
            rect(d,(280,624,450,635),'#213d53',5)
            device(d,365,490,t,1.05)
            if u>.55:path(d,[(242,446),(282,427),(319,407),(356,393)],t,CYAN)
            if .50<u<.85:ellipse(d,(349,386,381,418),outline=AMBER,width=2)
        elif i==4:
            text(d,(32,112),'PLAY IT BACK.',31,WHITE,True)
            text(d,(32,157),'Something is missing.',21,MUTED)
            wave(d,282,365,210,t,CYAN,19);text(d,(282,319),'AIR',14,CYAN,True)
            fade=1-smooth((u-.4)/.8)
            color=tuple(round(a*fade+b*(1-fade)) for a,b in zip((255,189,107),(30,41,54)))
            wave(d,282,506,210,t,color,18*fade+1)
            text(d,(282,458),'INTERNAL VIBRATIONS',11,AMBER,True)
            if u>1.2:
                line(d,[(312,493),(336,518)],AMBER,2);line(d,[(336,493),(312,518)],AMBER,2)
        else:
            text(d,(270,131),'SAME YOU.',39,WHITE,True,'mm')
            text(d,(270,180),'DIFFERENT MIX.',35,CYAN,True,'mm')
            wave(d,72,281,396,t,CYAN,12)
            for x,color,y in [(435,CYAN,self.slider_y(u,s['end']-s['start'])),(477,AMBER,572)]:
                line(d,[(x,455),(x,630)],'#2a4459',3)
                rect(d,(x-10,y-8,x+10,y+8),color,4)
            text(d,(432,672),'YOUR MIX',11,MUTED,True)
        return im

def preview():
    timing=json.loads((ROOT/'work/timing.json').read_text())
    movie=LivelyMovie(timing);folder=ROOT/'review/lively-v2';folder.mkdir(exist_ok=True)
    contact=Image.new('RGB',(1080,1280))
    for i,s in enumerate(timing['shots']):
        u=[.55,1.1,1.05,.65,1.2,1.3][i];t=s['start']+u
        im=movie.frame(t)
        im.save(folder/f'acting-{i}.png');contact.paste(im.resize((360,640)),((i%3)*360,(i//3)*640))
    contact.save(folder/'acting-review.jpg',quality=95)
    # Verify exact fingertip/hand contact at peak reach, without moving anchors.
    for i,u in [(0,.55),(2,1.05),(3,.65),(5,1.3)]:
        t=timing['shots'][i]['start']+u
        tr,blink,eye,point,shot=movie.pose(t);reach,target,kind=movie.action(t)
        if kind=='point':p=tr['hand_L']@v3.mat(deg=90)@np.array([44.5,-.81,1])
        else:p=tr['hand_L']@np.array([14-28*.555,18-37*.10,1])
        error=np.linalg.norm(p[:2]-np.array(target))
        assert error<1, (i,error)
    print('PASS: four intentional contacts land within one stage pixel; v3 offsets unchanged.')

if __name__=='__main__':preview()
