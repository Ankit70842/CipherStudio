"""Editable code-native room illustration and a deliberate planted-foot step."""
import copy
from visuals_integrated import IntegratedMovie
from phone_performance import PerformanceMovie,KEYS,timing as performance_timing
from visuals import *

class SteppingPerformance(PerformanceMovie):
    def __init__(self,plan):
        keys=copy.deepcopy(KEYS)
        for i,k in enumerate(keys['keys'][:5]):
            k['root']=[[165,630.8],[165,631],[186,634],[207,634],[225,631]][i]
        super().__init__(plan,keys)

    def step(self,t,side):
        start,end=(.25,1.1) if side=='L' else (1.1,1.8)
        return v3.ease((t-start)/(end-start))

    def foot_targets(self,t):
        result={}
        for side in ('L','R'):
            p=self.step(t,side);base=198 if side=='L' else 132
            result[side]=[base+50*p,851.1-12*math.sin(math.pi*p)]
        return result

    def foot_roll(self,t,side):return 7*math.sin(math.pi*self.step(t,side))

def room():
    # Deliberate warm/cool lighting, perspective and a small number of story props.
    yy,xx=np.mgrid[0:H,0:W];wall=np.zeros((H,W,4),np.uint8)
    cool=np.exp(-(((xx-W*.30)/(W*.8))**2+((yy-H*.3)/(H*.9))**2))
    warm=np.exp(-(((xx-W*.88)/(W*.5))**2+((yy-H*.58)/(H*.5))**2))
    for c,(base,a,b) in enumerate([(22,12,24),(35,18,14),(47,22,3)]):wall[:,:,c]=base+cool*a+warm*b
    wall[:,:,3]=255;im=Image.fromarray(wall);d=ImageDraw.Draw(im)
    def poly(points,fill):d.polygon([(round(x*S),round(y*S)) for x,y in points],fill=fill)
    # Window: outside silhouettes, mullions and a curtain add depth without labels.
    rect(d,(35,126,287,397),'#0a1c2d',7,'#536b79',3)
    rect(d,(45,136,277,387),'#193b55',3)
    for i,(x,h) in enumerate([(49,63),(73,90),(105,58),(135,112),(171,79),(208,101),(243,65)]):
        rect(d,(x,387-h,x+26,387),'#102b40',1)
        for row in range(3):
            for col in range(2):rect(d,(x+5+col*10,391-h+row*17,x+8+col*10,396-h+row*17),'#a4b5ad' if (i+row+col)%3==0 else '#315570',1)
    ellipse(d,(223,153,244,174),fill='#c9dfdf')
    line(d,[(161,135),(161,388)],'#6a7b82',4);line(d,[(44,268),(278,268)],'#6a7b82',3)
    rect(d,(27,390,296,407),'#53616a',3)
    poly([(285,115),(311,115),(307,420),(282,409)],'#344957')
    for x in [286,293,301]:line(d,[(x,120),(x-3,407)],'#4a6069',1)
    # Acoustic treatment, book shelf and a wall print belong to a recording room.
    rect(d,(346,137,503,349),'#192b38',5,'#40505a',2)
    for y in range(150,340,13):line(d,[(355,y),(494,y)],'#2b3e48',3)
    rect(d,(341,369,513,379),'#826c52',2)
    colors=['#516d75','#b68b60','#496171','#887a6d','#627d76']
    for j,x in enumerate(range(354,439,17)):
        rect(d,(x,320-j%2*11,x+12,369),colors[j%5],1)
        line(d,[(x+3,338),(x+9,338)],'#d5c3a4',1)
    rect(d,(452,321,494,361),'#263d4d',5,'#62757e',1)
    ellipse(d,(464,330,483,349),outline='#9cb0b3',width=2)
    # Floor uses a vanishing line and a rug to anchor weight and the table.
    poly([(0,679),(540,679),(540,960),(0,960)],'#263b47')
    for x in range(-540,1100,110):line(d,[(270+(x-270)*.25,679),(x,960)],'#344955',1)
    for y in [721,781,862,955]:line(d,[(0,y),(540,y)],'#344955',1)
    poly([(75,812),(437,812),(495,935),(35,935)],'#192d39')
    poly([(84,822),(430,822),(477,923),(52,923)],'#304953')
    # A fixed desk and lamp at the same physical height as the pickup prop.
    rect(d,(303,594,503,610),'#947451',4,'#baa180',1)
    rect(d,(315,611,329,888),'#172c39',2);rect(d,(479,611,493,888),'#172c39',2)
    rect(d,(414,627,482,729),'#29404e',3)
    line(d,[(421,677),(474,677)],'#425663',1);rect(d,(442,650,455,653),'#a2a6a0',1)
    rect(d,(380,581,424,591),'#a5a393',2);line(d,[(385,584),(418,584)],'#586e71',1)
    # Lamp is a practical light source, not an effect on the character.
    ellipse(d,(439,578,484,589),fill='#334852');line(d,[(460,578),(451,510),(471,475)],'#75908f',4)
    poly([(446,476),(487,476),(478,496),(454,496)],'#d5bc91')
    line(d,[(456,495),(477,495)],'#ffe2a4',3)
    # One small plant breaks the desk silhouette.
    rect(d,(424,561,445,588),'#735c4c',3)
    for x,y in [(418,540),(444,536),(432,525)]:
        line(d,[(434,566),(x,y)],'#4f796a',2);ellipse(d,(x-6,y-9,x+6,y+8),fill='#597e6a')
    return im

class StudioMovie(IntegratedMovie):
    def __init__(self,plan):
        super().__init__(plan);self.performance=SteppingPerformance(performance_timing())
        self.phone_art=self.performance.phone_art;self.room=room()

    def camera(self,t):
        i,s,u=self.shot(t)
        if i==0:
            # Show the step first; cut in when the hand reaches the phone.
            scale=1 if t<1.8 else 1.32
            return v3.mat(270,480)@np.diag([scale,scale,1])@v3.mat(-270,-480)
        if i==1:return v3.mat(270,470)@np.diag([1.2,1.2,1])@v3.mat(-250,-470)
        if i==2:return v3.mat(270,440)@np.diag([1.65,1.65,1])@v3.mat(-235,-455)
        if i==3:return v3.mat(270,470)@np.diag([1.5,1.5,1])@v3.mat(-290,-500)
        return v3.mat(270,480)@np.diag([1.25,1.25,1])@v3.mat(-260,-480)

    def character(self,t):
        # The v4 opening cache is deliberately bypassed: this revision steps.
        i,s,u=self.shot(t)
        if i!=0:return super().character(t)
        im=Movie.character(self,t)
        if t>=KEYS['grasp_time']:
            self.phone(im,t);tr,*_=self.pose(t);art=self.art['hand_L'];ax,ay=v3.SPECS['hand_L'][3]
            from phone_performance import blit
            blit(im,art,tr['hand_L']@v3.mat(-ax*art.width,-ay*art.height))
        return im

    def graphics(self,t):
        im=Image.new('RGBA',(W,H),'#172b3a')
        camera=self.camera(t)
        # Apply the same camera to the room, character, table and carried prop.
        from phone_performance import blit
        blit(im,self.room,camera@np.diag([1/S,1/S,1]))
        d=ImageDraw.Draw(im);i,s,u=self.shot(t)
        rect(d,(20,25,520,118),'#122635',12)
        titles=[('WHY YOUR VOICE','SOUNDS DIFFERENT'),('AIR TO YOUR EARS',''),
                ('VIBRATIONS THROUGH BONE',''),('WHAT THE PHONE RECORDS','AIR'),
                ('LIVE: AIR + BONE','PLAYBACK: AIR')]
        a,b=titles[i];text(d,(34,40),a,22,AMBER if i==2 else WHITE,True)
        if b:text(d,(34,76),b,21,CYAN,True)
        if t<KEYS['grasp_time']:self.phone(im,t)
        return im

def preview():
    plan=json.loads((ROOT/'work/direct-v3/timing.json').read_text());movie=StudioMovie(plan)
    folder=ROOT/'review/studio-v5';folder.mkdir(parents=True,exist_ok=True)
    moments=[.15,.8,1.5,3.5,4.5,6.2,9.8,12.8,16.5]
    sheet=Image.new('RGB',(1080,1920),'#07101b')
    for i,t in enumerate(moments):
        im=movie.frame(t);im.save(folder/f'design-{i}.png');sheet.paste(im.resize((360,640)),((i%3)*360,(i//3)*640))
    sheet.save(folder/'studio-layout-review.jpg',quality=94)
    for t in np.arange(473)/24:movie.pose(float(t))
    print('PASS: step, reach and camera poses are solvable across the retained 473-frame trial timeline.')

if __name__=='__main__':preview()
