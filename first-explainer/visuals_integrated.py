"""Integrate the reviewed pickup performance into the existing concise edit."""
from phone_performance import PerformanceMovie,KEYS,two_link,blit,timing as performance_timing
from visuals import *

def curve(t,points):
    if t<=points[0][0]:return points[0][1]
    for a,b in zip(points,points[1:]):
        if a[0]<=t<=b[0]:return a[1]+(b[1]-a[1])*v3.ease((t-a[0])/(b[0]-a[0]))
    return points[-1][1]

class IntegratedMovie(Movie):
    def __init__(self,timing):
        super().__init__(timing);self.performance=PerformanceMovie(performance_timing())
        self.phone_art=self.performance.phone_art

    def performance_clock(self,t):
        i,s,u=self.shot(t)
        if i<2:return min(t,8)
        if i==2:return 8
        if i==3:return curve(u,[(0,8),(s['end']-s['start'],6)])
        return curve(u,[(0,6),(.65,3.3),(1.2,3.9),(1.8,4.45),(2.5,4.9),(3.6,6),(4.4,7.1)])

    def camera(self,t):
        i,_,_=self.shot(t)
        if i==2:return v3.mat(270,430)@np.diag([1.35,1.35,1])@v3.mat(-215,-430)
        if i==3:return v3.mat(270,480)@np.diag([1.12,1.12,1])@v3.mat(-270,-480)
        return np.eye(3)

    def pose(self,t):
        clock=self.performance_clock(t);tr,blink,expression,_,_=self.performance.pose(clock)
        i,s,u=self.shot(t)
        if i==2:
            weight=v3.pulse(u,0,.45,max(.5,s['end']-s['start']-.65),max(.6,s['end']-s['start']-.12))
            shoulder=tr['torso']@v3.mat(*v3.SPECS['upper_R'][4])
            rest=tr['hand_R'][:2,2]
            collar=(tr['head']@np.array([-9,34,1]))[:2]
            target=rest*(1-weight)+collar*weight
            local=np.linalg.inv(shoulder)@np.array([*target,1])
            first,second=two_link(v3.SPECS['forearm_R'][4],v3.SPECS['hand_R'][4],local[:2])
            tr['upper_R']=shoulder@v3.mat(deg=first)
            tr['forearm_R']=tr['upper_R']@v3.mat(*v3.SPECS['forearm_R'][4],second)
            parent_angle=math.degrees(math.atan2(tr['forearm_R'][1,0],tr['forearm_R'][0,0]))
            tr['hand_R']=tr['forearm_R']@v3.mat(*v3.SPECS['hand_R'][4],180*weight-parent_angle)
            tr['eyes']=tr['head']@v3.mat(8,-63)
            expression='neutral'
        if i in (1,3):expression='neutral'
        camera=self.camera(t)
        return {n:camera@a for n,a in tr.items()},blink,expression,0,i

    def prop(self,t):
        return self.camera(t)@self.performance.prop(self.performance_clock(t))

    def phone(self,im,t):
        blit(im,self.phone_art,self.prop(t)@np.diag([1/3,1/3,1])@v3.mat(-51,-102))

    def graphics(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im);i,s,u=self.shot(t)
        camera=self.camera(t)
        def project(x,y):return tuple((camera@np.array([x,y,1]))[:2])
        # The same table remains in the scene; cuts change the camera, not props.
        a=project(305,594);b=project(416,604)
        rect(d,(*a,*b),'#284457',3)
        for x in (321,402):line(d,[project(x,604),project(x,885)],'#1b3247',5)
        line(d,[project(38,887),project(502,887)],'#233b50',1)
        text(d,(32,38),'CURIOSITY RENDERED',9,MUTED,True)
        titles=[('WHY YOUR VOICE','SOUNDS DIFFERENT'),('ONE ROUTE: AIR',''),
                ('THE OTHER: BONE','Vibrations reach the inner ears'),('WHAT THE MIC GETS','AIR'),
                ('LIVE: AIR + BONE','PLAYBACK: AIR')]
        a,b=titles[i]
        text(d,(32,112),a,27,AMBER if i==2 else WHITE,True)
        if b:text(d,(32,154),b,17 if i==2 else 26,CYAN if i!=2 else MUTED,i!=2)
        if t<KEYS['grasp_time']:self.phone(im,t)
        return im

    def character(self,t):
        i,s,u=self.shot(t)
        # Reuse completed excerpt frames during its identical opening poses.
        cached=ROOT/'work/phone-performance-v1/character'/f'{round(t*24):05d}.png'
        if i==0 and abs(t*24-round(t*24))<1e-6 and cached.exists():return Image.open(cached).convert('RGBA')
        im=super().character(t)
        if i==2:
            # A crossing arm needs foreground depth; the neutral v3 draw order
            # otherwise hides its forearm and hand behind the shirt.
            tr,*_=self.pose(t)
            for name in ('forearm_R','hand_R'):
                art=self.art[name];ax,ay=v3.SPECS[name][3]
                blit(im,art,tr[name]@v3.mat(-ax*art.width,-ay*art.height))
        if t>=KEYS['grasp_time']:
            self.phone(im,t)
            tr,*_=self.pose(t);art=self.art['hand_L'];ax,ay=v3.SPECS['hand_L'][3]
            blit(im,art,tr['hand_L']@v3.mat(-ax*art.width,-ay*art.height))
        tr,*_=self.pose(t);head=tr['head']
        neck=(head@np.array([0,0,1]))[:2];ear=(head@np.array([62,-63,1]))[:2]
        phone=self.prop(t)[:2,2];d=ImageDraw.Draw(im)
        if i==1:
            path(d,[tuple(neck),(ear[0]+50,neck[1]-18),(ear[0]+50,ear[1]),tuple(ear)],t,CYAN)
        if i==2:
            contact=tr['hand_R'][:2,2]
            path(d,[tuple(contact),tuple(neck),(ear[0]-20,ear[1]+27),tuple(ear)],t,AMBER)
            for j in range(2):
                r=8+(u*17+j*12)%24
                d.arc(tuple(round(a*S) for a in (ear[0]-r,ear[1]-r,ear[0]+r,ear[1]+r)),225,315,fill=AMBER,width=2)
        if i==3:
            path(d,[tuple(neck),(phone[0]-35,neck[1]+20),(phone[0],phone[1]-30)],t,CYAN)
            text(d,(phone[0]+24,phone[1]-45),'REC',10,AMBER,True)
        if i==4 and u>.5:
            path(d,[tuple(phone),(phone[0]-35,phone[1]-12),tuple(ear)],t,CYAN)
            if u<1.15:
                fade=1-v3.ease((u-.5)/.65)
                color=tuple(round(a*fade+b*(1-fade)) for a,b in zip((255,189,107),(15,28,44)))
                path(d,[tuple(neck),tuple(ear)],t,color)
        return im

def preview():
    plan=json.loads((ROOT/'work/direct-v3/timing.json').read_text());movie=IntegratedMovie(plan)
    folder=ROOT/'review/integrated-v4';folder.mkdir(parents=True,exist_ok=True)
    moments=[1.8,3.5,4.5,6.2,9.8,12.8,16.5,18.7]
    sheet=Image.new('RGB',(1440,1280),'#07101b')
    for i,t in enumerate(moments):
        im=movie.frame(t);im.save(folder/f'design-{i}.png');sheet.paste(im.resize((360,640)),((i%4)*360,(i//4)*640))
    sheet.save(folder/'integration-review.jpg',quality=94)
    max_grip=0
    for t in np.arange(round(plan['duration']*24))/24:
        tr,*_=movie.pose(float(t))
        if t>=KEYS['grasp_time']:
            relative=np.linalg.inv(tr['hand_L'])@movie.prop(float(t))
            max_grip=max(max_grip,float(np.max(abs(relative-v3.mat(*KEYS['phone_local_to_hand'])))))
        # No inherited arm offset changes while performing the new chest contact.
        for name in ('upper_L','forearm_L','hand_L','upper_R','forearm_R','hand_R'):
            parent=v3.SPECS[name][0]
            local=np.linalg.inv(tr[parent])@tr[name]
            assert np.linalg.norm(local[:2,2]-np.array(v3.SPECS[name][4]))<1e-6
    assert max_grip<1e-6
    print(json.dumps({'frames_checked':473,'maximum_prop_slip':max_grip,'corrected_arm_offsets':'preserved'}))

if __name__=='__main__':preview()
