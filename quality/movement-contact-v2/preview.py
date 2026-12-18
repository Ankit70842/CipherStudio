"""Isolated authorized contact/weight study; no production or upload imports.

Reuse accepted artwork, current v3 torso warp, Hermite curves and two-link IK.
Baseline is a new application of current mechanics, not historical footage.
"""
from pathlib import Path
import sys, os, json, math, time, hashlib, subprocess, traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'second-explainer/iron-man-inertia'))
from stickman_sample_v3 import Sample
from body_mechanics_v2 import channel, stretch_link
from flight_scene import v3, np, Image, ImageDraw
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
OUT = ROOT / 'outputs/quality-movement-contact-v2'
WORK = OUT / 'work'
FPS, DURATION, W, H = 24, 9, 540, 960
FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
PYTHON = ROOT.parent / 'clipflow/.venv/Scripts/python.exe'


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    tmp.replace(path)


def status(state, **kw):
    save(WORK/'status.json', dict(state=state, pid=os.getpid(), at=time.time(), **kw))


def blit(im, art, matrix):
    corners = matrix @ np.array([[0,art.width,art.width,0],[0,0,art.height,art.height],[1,1,1,1]])
    x0=max(0,math.floor(corners[0].min())-2); y0=max(0,math.floor(corners[1].min())-2)
    x1=min(W,math.ceil(corners[0].max())+2); y1=min(H,math.ceil(corners[1].max())+2)
    if x1<=x0 or y1<=y0: return
    inv=np.linalg.inv(v3.mat(-x0,-y0)@matrix)
    piece=art.transform((x1-x0,y1-y0),Image.Transform.AFFINE,tuple(inv[:2,:].flat),Image.Resampling.BICUBIC)
    im.alpha_composite(piece,(x0,y0))


class ContactStudy(Sample):
    def __init__(self, candidate):
        self.art=v3.Scene().art
        self.candidate=candidate
        self.duration=DURATION
        self.table_y=700
        self.grasp=1.65
        self.release=6.3
        self.base=Image.new('RGBA',(W,H),'#172b3a')
        d=ImageDraw.Draw(self.base)
        d.rectangle((24,280,516,858),fill='#1d3544')
        d.line((0,860,540,860),fill='#506a76',width=2)
        d.rectangle((0,862,540,960),fill='#102431')
        d.ellipse((158,850,330,873),fill='#0b1c26')

    def params(self,t):
        gain=1 if self.candidate else .55
        bend=channel(t,[(0,0),(.55,0),(1.1,3),(1.65,7),(2.15,12),(2.45,13),
                        (3.45,5),(4.4,5),(5.8,9),(6.3,5),(7.2,-2),(8,0),(9,0)])*gain
        return 0,bend,1

    def prop(self,t):
        # One deterministic trajectory; support owns it before grasp/after release.
        lift=channel(t,[(0,0),(2.05,0),(2.4,4),(2.65,4),(3.45,63),(4.4,63),
                        (5.2,30),(5.8,0),(9,0)])
        x=channel(t,[(0,268),(2.65,268),(3.45,264),(4.4,264),(5.8,268),(9,268)])
        return np.array([x,665-lift])

    def pose(self,t):
        improve=self.candidate
        # Both versions retain planted IK, connected torso and intentional gaze.
        x=channel(t,[(0,235),(.8,235),(1.65,247),(2.45,253),(3.45,248),
                     (4.4,248),(5.8,248),(6.3,245),(7.5,235),(9,235)])
        ys=[(0,625),(.8,625),(1.65,643),(2.45,651 if improve else 645),
            (3.45,631),(4.4,631),(5.8,643),(6.3,638),(7.5,625),(9,625)]
        y=channel(t,ys); bend=self.params(t)[1]
        tr={'root':v3.mat(x,y),'torso':v3.mat(x,y-3)}
        for name in ('pelvis','head'):
            parent,_,_,_,(px,py)=v3.SPECS[name]
            if parent=='torso': px+=bend*(-py/127)**2
            angle=channel(t,[(0,0),(.45,-4 if improve else -2),(1.4,-4),(2.45,-6),
                             (3.5,2),(4.4,-3),(5.7,-5),(6.5,-2),(7.5,3),(8.3,0),(9,0)]) if name=='head' else 0
            tr[name]=tr[parent]@v3.mat(px,py,angle)
        center=self.prop(t)
        for side,sign in [('R',-1),('L',1)]:
            px,py=v3.SPECS['upper_'+side][4]
            shoulder=tr['torso']@v3.mat(px+bend*(-py/127)**2,py)
            contact=center+np.array([sign*45,-12])
            # Closed-grasp artwork contact is 14px below the approved wrist.
            hand_angle=0
            offset=(v3.mat(deg=hand_angle)@np.array([0,14,1]))[:2]
            contact_wrist=contact-offset
            rest=np.array([179,634] if side=='R' else [330,625])
            if t<self.grasp:
                f=channel(t,[(0,0),(.85,0),(self.grasp,1)])
                wrist=rest*(1-f)+contact_wrist*f
            elif t<=self.release:
                wrist=contact_wrist
            else:
                f=channel(t,[(self.release,0),(7.35,1),(9,1)])
                wrist=contact_wrist*(1-f)+rest*f
            # v1 forced all flexion into the image plane, so elbows flared.
            # Project the bend in depth using the existing segment helper.
            # Contact locations stay exact; hands keep their full source size.
            shoulder_xy=shoulder[:2,2]
            elbow=shoulder_xy+(wrist-shoulder_xy)*.535+np.array([sign*6,0])
            tr['upper_'+side]=stretch_link(shoulder_xy,v3.SPECS['forearm_'+side][4],elbow)
            tr['forearm_'+side]=stretch_link(elbow,v3.SPECS['hand_'+side][4],wrist)
            tr['hand_'+side]=v3.mat(*wrist,hand_angle)
            hip=tr['root']@v3.mat(*v3.SPECS['thigh_'+side][4])
            foot=np.array([235+sign*36,825,1])
            knee=hip[:2,2]+(foot[:2]-hip[:2,2])*.535+np.array([sign*3,0])
            tr['thigh_'+side]=stretch_link(hip[:2,2],v3.SPECS['shin_'+side][4],knee)
            tr['shin_'+side]=stretch_link(knee,v3.SPECS['shoe_'+side][4],foot[:2])
            tr['shoe_'+side]=v3.mat(*foot[:2])
        gaze=channel(t,[(0,0),(.2,0),(.6,4 if improve else 2),(5.9,4),(6.4,2),(7.5,0),(9,0)])
        down=channel(t,[(0,0),(.6,3),(2.5,3),(3.8,1),(5.8,3),(7,0),(9,0)])
        tr['eyes']=tr['head']@v3.mat(gaze,-63+down)
        blink=1-.94*v3.pulse(t,7.05,7.14,7.2,7.29)
        return tr,blink,'happy' if t>=7.55 else 'neutral',0,0

    def frame(self,t):
        im=self.base.copy(); d=ImageDraw.Draw(im)
        # A low, open-sided workbench leaves both planted feet visible.
        d.rectangle((157,700,368,711),fill='#617783')
        d.rectangle((160,711,171,856),fill='#324d5c')
        d.rectangle((354,711,365,856),fill='#324d5c')
        tr,blink,expression,*_=self.pose(t)
        order=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','torso',
               'upper_R','upper_L','forearm_R','forearm_L','head','eyes']
        for name in order:
            if name=='eyes':art=self.art['eyes_'+expression]; anchor=(.5,.5); matrix=tr[name]@np.diag([1,blink,1])
            elif name=='torso':art=self.curved_torso(t); anchor=(.5,.94); matrix=tr[name]
            else:art=self.art[name]; anchor=v3.SPECS[name][3]; matrix=tr[name]
            blit(im,art,matrix@v3.mat(-anchor[0]*art.width,-anchor[1]*art.height))
        x,y=self.prop(t)
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((x-45,y-35,x+45,y+35),6,fill='#9b7958',outline='#d0af86',width=2)
        d.line((x-34,y-18,x+34,y-18),fill='#b3916c',width=2)
        d.rounded_rectangle((x-46,y-19,x-35,y+1),3,fill='#263b45')
        d.rounded_rectangle((x+35,y-19,x+46,y+1),3,fill='#263b45')
        # Hands over the prop rim make actual grasp readable, not hidden by it.
        for name in ('hand_R','hand_L'):
            art=self.art[name]; ax,ay=v3.SPECS[name][3]
            blit(im,art,tr[name]@v3.mat(-ax*art.width,-ay*art.height))
        # Tighten this full-body study without cropping hands, feet or the table.
        crop=im.crop((70,280,440,885)).resize((520,850),Image.Resampling.LANCZOS)
        framed=Image.new('RGB',(W,H),'#172b3a');framed.paste(crop,(10,55))
        return framed


def source_checks():
    OUT.mkdir(parents=True,exist_ok=True); WORK.mkdir(exist_ok=True)
    worst_grip=worst_foot=worst_joint=worst_knee=worst_elbow=0
    for candidate in (True,):
        movie=ContactStudy(candidate)
        for i in range(DURATION*FPS):
            t=i/FPS
            try:tr,*_=movie.pose(t)
            except ValueError as exc:raise ValueError(f'Candidate={candidate}, t={t:.3f}: {exc}') from exc
            for side,sign in [('R',-1),('L',1)]:
                foot=tr['shoe_'+side][:2,2]
                worst_foot=max(worst_foot,float(np.linalg.norm(foot-[235+sign*36,825])))
                hip=(tr['root']@np.r_[v3.SPECS['thigh_'+side][4],1])[:2]
                knee=tr['shin_'+side][:2,2]
                a=foot-hip;b=knee-hip
                worst_knee=max(worst_knee,abs(float(a[0]*b[1]-a[1]*b[0]))/np.linalg.norm(a))
                shoulder=tr['upper_'+side][:2,2];elbow=tr['forearm_'+side][:2,2];wrist=tr['hand_'+side][:2,2]
                a=wrist-shoulder;b=elbow-shoulder
                worst_elbow=max(worst_elbow,abs(float(a[0]*b[1]-a[1]*b[0]))/np.linalg.norm(a))
                for parent,child in [('upper_'+side,'forearm_'+side),('forearm_'+side,'hand_'+side)]:
                    local=np.r_[v3.SPECS[child][4],1]
                    worst_joint=max(worst_joint,float(np.linalg.norm((tr[parent]@local)[:2]-tr[child][:2,2])))
                if movie.grasp<=t<=movie.release:
                    grip=(tr['hand_'+side]@np.array([0,14,1]))[:2]
                    target=movie.prop(t)+[sign*45,-12]
                    worst_grip=max(worst_grip,float(np.linalg.norm(grip-target)))
    report=dict(poses_checked=DURATION*FPS,max_grip_error_px=worst_grip,max_planted_ankle_error_px=worst_foot,
                max_joint_error_px=worst_joint,max_knee_deviation_from_hip_foot_line_px=worst_knee,
                max_elbow_deviation_from_shoulder_wrist_line_px=worst_elbow,
                scope='Continuity and projected lateral-flare limits, not creative acceptance.',audio='silent')
    save(OUT/'source-checks.json',report)
    if max(worst_grip,worst_foot,worst_joint)>.1: raise ValueError('Contact/IK target unreachable; inspect source-checks.json')
    if worst_knee>4 or worst_elbow>7:raise ValueError('Sideways flare exceeds preview limit')
    times=[.0,.6,1.65,2.45,3.45,5.8,6.5,8.2]
    for candidate in (True,):
        movie=ContactStudy(candidate); sheet=Image.new('RGB',(1080,960))
        for i,t in enumerate(times):
            tile=movie.frame(t).resize((270,480)); ImageDraw.Draw(tile).text((8,8),f'{t:.2f}s',fill='white',font=v3.font(16,True))
            sheet.paste(tile,((i%4)*270,(i//4)*480))
        sheet.save(OUT/('candidate-source.jpg' if candidate else 'baseline-source.jpg'))
    print(json.dumps(report))


def render():
    status('rendering_isolated_silent_comparison')
    source_checks()
    for candidate in (True,):
        name='candidate' if candidate else 'baseline'; final=OUT/(name+'.mp4')
        if final.exists(): raise RuntimeError('Existing preview preserved; no duplicate render')
        partial=OUT/(name+'.part.mp4'); movie=ContactStudy(candidate)
        command=[FFMPEG,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','24',
                 '-i','pipe:0','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(partial)]
        with (WORK/(name+'-encode.log')).open('wb') as log:
            proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=FLAGS)
            try:
                for i in range(DURATION*FPS):proc.stdin.write(movie.frame(i/FPS).tobytes())
                proc.stdin.close()
                if proc.wait(timeout=20):raise RuntimeError('Encoder failed')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        subprocess.run([FFMPEG,'-v','error','-xerror','-i',str(partial),'-progress',str(WORK/(name+'-decode.txt')),
                        '-f','null','-'],check=True,capture_output=True,timeout=20,creationflags=FLAGS)
        frames=[int(l.split('=')[1]) for l in (WORK/(name+'-decode.txt')).read_text().splitlines() if l.startswith('frame=')]
        if not frames or frames[-1]!=DURATION*FPS:raise ValueError('Incomplete decode')
        partial.replace(final)
        subprocess.run([FFMPEG,'-y','-v','error','-i',str(final),'-vf','fps=1,scale=180:320,tile=5x2','-frames:v','1',
                        str(OUT/(name+'-encoded.jpg'))],check=True,capture_output=True,timeout=20,creationflags=FLAGS)
    save(OUT/'review.json',dict(status='encoded_motion_review_pending',audio='silent_no_narration_or_sfx',
        baseline='Original v1 comparison retained unchanged; owner rejected sideways knee/elbow flare.',
        candidate='Same action/timing/art/prop path; depth-projected limb flexion and aligned hands replace lateral IK bend.',
        limitation='Frontal 2.5D foreshortening, not a 3D rig or physical mass simulation. Encoded motion still requires review.',
        approved=False,published=False,shared_pipeline_changed=False))
    status('rendered_awaiting_actual_motion_review',frames_per_variant=216,duration=DURATION,
           candidate=str(OUT/'candidate.mp4'))


def notify(message):
    save(WORK/'notification.json',dict(message=message,time=time.time()))
    subprocess.Popen(['powershell.exe','-NoProfile','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',
                      str(ROOT/'first-explainer/notify.ps1'),'-Message',message],creationflags=FLAGS,
                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def supervise():
    try:
        with (WORK/'worker.log').open('ab') as log:
            proc=subprocess.Popen([str(PYTHON),'-B','-u',str(Path(__file__)),'--render'],cwd=ROOT,
                 stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=FLAGS)
            try:code=proc.wait(timeout=240)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=15,creationflags=FLAGS)
                raise TimeoutError('Preview exceeded four-minute limit; logs retained')
            if code:raise RuntimeError('Preview worker failed; inspect worker.log')
        notify('Movement contact comparison rendered. Actual encoded motion review required; production unchanged.')
    except Exception as exc:
        status('failed',error=str(exc));(WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8')
        notify('Movement contact preview stopped; sources/logs retained. Production unchanged.')
    finally:(WORK/'active.lock').unlink(missing_ok=True)


def launch():
    WORK.mkdir(parents=True,exist_ok=True)
    if (WORK/'launch.json').exists():raise RuntimeError('Existing launch retained; no duplicate')
    fd=os.open(WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
    save(WORK/'source.json',dict(sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         approval='Owner requested correction after rejecting sideways knees/hands in v1; isolated nine-second revision only, no live integration/publication.'))
    status('launching_not_completed')
    with (WORK/'supervisor.log').open('ab') as log:
        proc=subprocess.Popen([str(PYTHON),'-B','-u',str(Path(__file__)),'--supervise'],cwd=ROOT,
             stdin=subprocess.DEVNULL,stdout=log,stderr=log,
             creationflags=FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
    if proc.poll() is not None:raise RuntimeError('Supervisor exited at launch')
    save(WORK/'launch.json',dict(pid=proc.pid,time=time.time(),state='launched_not_completed'))
    print(json.dumps(dict(launched=True,pid=proc.pid,status=str(WORK/'status.json'))))


if __name__=='__main__':
    if '--source' in sys.argv:source_checks()
    elif '--render' in sys.argv:render()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:launch()
