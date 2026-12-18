"""Action-specific pose study: anticipate, launch, stabilize, absorb, recover.

Uses the approved Cipher artwork with a reversible curved torso deformation.
The same deformation transports neck/shoulder anchors, keeping them attached.
No redesign, new downloads, narration generation or publishing.
"""
from body_mechanics_v2 import BodyMovie,channel,stretch_link
from flight_scene import ROOT,v3,np,Image,ImageDraw,W,H,FPS,S,blit,rect,line,ellipse
import json,subprocess,math
import imageio_ffmpeg

OUT=ROOT/'outputs/cipher-stickman-reference-sample-v3.mp4'
REVIEW=ROOT/'review/stickman-v3'
DURATION=5

class Sample(BodyMovie):
    def params(self,t):
        shift=channel(t,[(0,0),(.70,-5),(.98,0),(1.7,22),(2.40,35),(2.91,35),(5,35)])
        bend=channel(t,[(0,0),(.32,3),(.74,21),(1.12,-10),(1.90,19),(2.48,12),(2.91,3),(3.21,23),(3.75,-5),(4.5,0),(5,0)])
        compression=channel(t,[(0,1),(.74,.89),(1.15,1.02),(2.2,.97),(2.91,1),(3.22,.86),(3.80,1.01),(4.5,1),(5,1)])
        return shift,bend,compression

    def pose(self,t):
        tr,blink,expression,*_=super().pose(t)
        shift,bend,compression=self.params(t)
        # Transport the whole body together, then solve each support contact.
        for matrix in tr.values():matrix[0,2]+=shift
        x,y=tr['root'][:2,2]
        tr['torso']=v3.mat(x,y-3)@np.diag([1,compression,1])
        def offset(name):
            px,py=v3.SPECS[name][4]
            return px+bend*(-py/127)**2,py
        head=channel(t,[(0,0),(.28,-6),(.80,-3),(1.35,5),(2.1,2),(2.64,7),(3.30,-7),(3.98,3),(4.5,0),(5,0)])
        right=channel(t,[(0,10),(.75,39),(1.2,22),(1.9,34),(2.5,48),(3.24,52),(3.92,20),(4.5,10),(5,10)])
        left=channel(t,[(0,-10),(.73,-28),(1.16,-15),(1.83,-62),(2.38,-48),(2.91,-28),(3.30,-52),(4,-17),(4.5,-10),(5,-10)])
        er=channel(t,[(0,-8),(.80,-49),(1.3,-17),(2.05,-35),(2.7,-38),(3.35,-48),(4.5,-8),(5,-8)])
        el=channel(t,[(0,8),(.80,25),(1.35,12),(2.03,-24),(2.5,-12),(3.30,36),(4.5,8),(5,8)])
        for name,angle in [('head',head),('upper_R',right),('upper_L',left)]:
            tr[name]=tr['torso']@v3.mat(*offset(name),angle)
        for side,angle in [('R',er),('L',el)]:
            tr['forearm_'+side]=tr['upper_'+side]@v3.mat(*v3.SPECS['forearm_'+side][4],angle)
            tr['hand_'+side]=tr['forearm_'+side]@v3.mat(*v3.SPECS['hand_'+side][4],-angle*.18)
        for side,sign in [('R',-1),('L',1)]:
            hip=tr['root']@np.array([sign*26,25,1])
            ankle=tr['shoe_'+side][:2,2].copy()
            if t<=.98:ankle[0]=265+sign*26
            elif t>=2.91:ankle[0]=300+sign*26
            if side=='L':
                # Asymmetric airborne fold, released ahead of foot contact.
                lift=channel(t,[(0,0),(.98,0),(1.65,45),(2.18,35),(2.65,12),(2.91,8),(3.06,0),(5,0)])
                ankle[1]-=lift
            spread=channel(t,[(0,2),(.72,14),(.98,2),(1.75,25 if side=='L' else 7),(2.7,6),(3.21,16),(4.5,2),(5,2)])
            knee=hip[:2]+(ankle-hip[:2])*.535+np.array([sign*spread,0])
            tr['thigh_'+side]=stretch_link(hip[:2],v3.SPECS['shin_'+side][4],knee)
            tr['shin_'+side]=stretch_link(knee,v3.SPECS['shoe_'+side][4],ankle)
            tr['shoe_'+side][:2,2]=ankle
        look=channel(t,[(0,0),(.35,2),(1.6,5),(2.6,4),(3.3,2),(4.5,0),(5,0)])
        tr['eyes']=tr['head']@v3.mat(look,-63)
        # Keep the fully extended palm and exhaust inside the vertical frame.
        for matrix in tr.values():matrix[0,2]-=25
        return tr,blink,expression,0,0

    def graphics(self,t):
        im=self.sky.copy();d=ImageDraw.Draw(im)
        for x,y,w in [(0,690,70),(75,725,65),(410,700,58),(478,657,62)]:
            rect(d,(x,y,x+w,860),'#334d5c',2)
            for at in (y+20,y+52):line(d,[(x+12,at),(x+w-12,at)],'#496571',2)
        rect(d,(0,860,540,960),'#263c49');line(d,[(0,860),(540,860)],'#79919a',3)
        ellipse(d,(155,849,360,873),fill='#142c38',outline='#4e8e9b',width=2)
        x=240+self.params(t)[0];y=self.signals(t)[1]
        width=45+40*max(0,min(1,(y-425)/245))
        ellipse(d,(x-width,856,x+width,867),fill='#17333f')
        return im

    def curved_torso(self,t):
        src=self.art['torso'];bend=self.params(t)[1]
        width,height=src.size;pad=40;anchor_y=height*.94
        mesh=[]
        for a in range(0,height,8):
            b=min(height,a+8)
            da=bend*((anchor_y-a)/127)**2;db=bend*((anchor_y-b)/127)**2
            mesh.append(((0,a,width+pad*2,b),(-pad-da,a,-pad-db,b,width+pad-db,b,width+pad-da,a)))
        return src.transform((width+pad*2,height),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)

    def character(self,t):
        tr,blink,expression,*_=self.pose(t);im=Image.new('RGBA',(W,H))
        power=self.signals(t)[-1] if .98<t<2.91 else 0
        for side in ('R','L'):
            boot=tr['shoe_'+side];self.jet(im,(boot@np.array([0,35,1]))[:2],[0,1],power,t)
        brake=channel(t,[(0,0),(1.62,0),(1.95,.8),(2.23,.6),(2.55,0),(5,0)])
        palm=tr['hand_L']@np.array([0,17,1])
        self.jet(im,palm[:2],[1,0],brake,t)
        order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
               'upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','head','eyes']
        for name in order:
            if name=='eyes':art=self.art['eyes_'+expression];anchor=(.5,.5);matrix=tr[name]@np.diag([1,blink,1])
            elif name=='torso':art=self.curved_torso(t);anchor=(.5,.94);matrix=tr[name]
            else:art=self.art[name];anchor=v3.SPECS[name][3];matrix=tr[name]
            blit(im,art,matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        return im

def preview():
    REVIEW.mkdir(parents=True,exist_ok=True);m=Sample()
    sheet=Image.new('RGB',(1080,960));skeleton=Image.new('RGB',(1080,960),'#142637')
    for i,t in enumerate([0,.74,1.15,1.90,2.50,2.91,3.22,4.65]):
        tile=m.frame(t).resize((270,480));ImageDraw.Draw(tile).text((8,8),f'{t:.2f}s',fill='white')
        xy=((i%4)*270,(i//4)*480);sheet.paste(tile,xy)
        tr,*_=m.pose(t);d=ImageDraw.Draw(skeleton)
        def p(name):return tuple(tr[name][:2,2]*.5+np.array(xy))
        for chain in [('root','torso','head'),('root','thigh_R','shin_R','shoe_R'),('root','thigh_L','shin_L','shoe_L'),('head','upper_R','forearm_R','hand_R'),('head','upper_L','forearm_L','hand_L')]:
            d.line([p(n) for n in chain],fill='#35e4ef',width=3)
        for n in tr:
            if n=='eyes':continue
            x,y=p(n);d.ellipse((x-3,y-3,x+3,y+3),fill='white')
    sheet.save(REVIEW/'source-poses.jpg');skeleton.save(REVIEW/'skeleton-blocking.jpg')
    print('Eight poses and skeleton blocking prepared; sample not yet rendered.')

def render():
    OUT.parent.mkdir(exist_ok=True);REVIEW.mkdir(parents=True,exist_ok=True)
    if OUT.exists():raise RuntimeError('Existing sample retained; refusing overwrite')
    m=Sample();temp=OUT.with_name(OUT.stem+'.part.mp4');total=DURATION*FPS
    command=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24',
             '-s','540x960','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-preset','fast',
             '-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
    with (REVIEW/'encode.log').open('wb') as log:
        proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            for i in range(total):proc.stdin.write(m.frame(i/FPS).resize((540,960)).tobytes())
            proc.stdin.close()
            if proc.wait(timeout=20):raise RuntimeError('Sample encoder failed')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-xerror','-i',str(temp),'-progress',str(REVIEW/'decode.txt'),'-f','null','-'],check=True,capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    counts=[int(s.split('=')[1]) for s in (REVIEW/'decode.txt').read_text().splitlines() if s.startswith('frame=')]
    if not counts or counts[-1]!=total:raise RuntimeError('Sample decode incomplete')
    temp.replace(OUT)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','error','-i',str(OUT),'-vf','fps=2,scale=216:384,tile=5x2','-frames:v','1',str(REVIEW/'actual-encoded.jpg')],check=True,capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    (REVIEW/'validation.json').write_text(json.dumps(dict(frames=total,fps=FPS,duration=DURATION,decode='passed',audio='silent',owner_motion_review='required',published=False),indent=2))
    print(str(OUT))

if __name__=='__main__':
    import sys
    render() if '--render' in sys.argv else preview()
