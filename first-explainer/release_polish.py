"""One restrained acting/edit polish, reusing narration, rig and current timings."""
from pathlib import Path
import os,sys,json,subprocess,shutil,math
import numpy as np
from PIL import Image,ImageEnhance,ImageFilter
import produce as p
from studio_scene import StudioMovie
from visuals_integrated import curve
from visuals import v3,S

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work/release-v9';OUT=ROOT.parent/'outputs/voice-note-release-v9';REVIEW=ROOT/'review/release-v9'
for d in (WORK,OUT,REVIEW):d.mkdir(parents=True,exist_ok=True)
PLAN=json.loads((ROOT/'work/studio-v5/timing.json').read_text())

class PolishMovie(StudioMovie):
    def __init__(self,plan):
        super().__init__(plan)
        self.room=ImageEnhance.Contrast(self.room).enhance(.83)
        self.room=ImageEnhance.Brightness(self.room).enhance(.85).filter(ImageFilter.GaussianBlur(.55))

    def performance_clock(self,t):
        i,s,u=self.shot(t)
        if i==0:return curve(t,[(0,0),(1.8,1.8),(3.3,3.3),(s['end'],3.9)])
        if i==1:return curve(u,[(0,3.9),(s['end']-s['start'],6)])
        if i==2:return 6
        if i==3:return 6
        # Screen inspection -> attentive listening -> recoil -> understanding.
        return curve(u,[(0,6),(.7,3.3),(1.35,3.9),(1.95,4.45),(2.6,4.9),(3.7,6),(4.6,7.1)])

    def pose(self,t):
        tr,blink,expression,pointing,i=super().pose(t)
        _,shot,u=self.shot(t)
        # Keep the eye artwork within the head. Direction derives from the prop,
        # rather than translating the whole eye pair far toward the cheek.
        camera=self.camera(t)
        phone=camera@self.performance.prop(self.performance_clock(t))
        local=np.linalg.inv(tr['head'])@np.array([*phone[:2,2],1])
        if t<.12:gx=0;gy=0
        else:
            lead=v3.ease((t-.12)/.22)
            gx=float(np.clip(local[0]*.065,-5,6))*lead
            gy=float(np.clip((local[1]+63)*.045,-2,3))*lead
        if i==2:gx=2;gy=1
        if i==4 and u>4.3:
            settle=1-v3.ease((u-4.3)/.7);gx*=settle;gy*=settle
        tr['eyes']=tr['head']@v3.mat(2+gx,-63+gy)@np.diag([.94 if abs(gx)>3 else 1,1,1])
        if i==0:expression='neutral'
        if i==4:expression='surprised' if 1.65<u<2.65 else 'happy' if u>4.3 else 'neutral'
        return tr,blink,expression,pointing,i

def preview():
    movie=PolishMovie(PLAN)
    moments=[.3,1.65,2.6,4.4,8.2,11.5,14.8,15.6,18.3]
    sheet=Image.new('RGB',(1080,1920),'#08101c')
    for i,t in enumerate(moments):
        im=movie.frame(t);im.save(REVIEW/f'contact-{i}.png');sheet.paste(im.resize((360,640)),(i%3*360,i//3*640))
    sheet.save(REVIEW/'contact-preview.jpg',quality=92)
    slip=0
    for frame in range(454):
        t=frame/24;tr,*_=movie.pose(t)
        for name in ('upper_L','forearm_L','hand_L','upper_R','forearm_R','hand_R'):
            parent=v3.SPECS[name][0]
            local=np.linalg.inv(tr[parent])@tr[name]
            if np.linalg.norm(local[:2,2]-np.array(v3.SPECS[name][4]))>1e-5:raise ValueError('Joint offset changed')
        if t>=1.8:
            slip=max(slip,float(np.max(abs(np.linalg.inv(tr['hand_L'])@movie.prop(t)-v3.mat(*movie.performance.keys['phone_local_to_hand'])))))
    if slip>1e-5:raise ValueError('Prop slip')
    p.save(REVIEW/'pose-validation.json',{'frames':454,'maximum_prop_slip':slip,'joint_offsets':'preserved','real_time_playback':'Not claimed'})
    print('Contact previews saved; all 454 poses and grip offsets checked.')

def configure():
    p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=PolishMovie;p.VIDEO_NAME='cipher-voice-note-release-v9.mp4'
    os.environ.update(CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),CIPHER_BLEND_NAME='cipher-voice-note-release-v9.blend',CIPHER_STORY_FILE=str(ROOT/'story-studio-v5.json'),CIPHER_VISUAL_SOURCE=str(Path(__file__)),CIPHER_REVIEW_LABEL='Focused acting polish; narration and listening approval remain provisional')

def work():
    configure();p.status('polishing_acting_and_edit')
    caps=json.loads((ROOT/'work/studio-v5/captions.json').read_text())
    p.save(WORK/'timing.json',PLAN);p.save(WORK/'captions.json',caps)
    movie=PolishMovie(PLAN);movie.phone_art.save(WORK/'phone-prop.png')
    p.save(WORK/'prop-motion.json',[{'frame':i+1,'world':movie.prop(i/24).tolist()} for i in range(454)])
    p.save(WORK/'foreground-depths.json',[{'frame':i+1,'parts':{'forearm_R_art':-.02 if movie.shot(i/24)[0]==2 else 0,'hand_R_art':-.02 if movie.shot(i/24)[0]==2 else 0}} for i in range(454)])
    # Remove hiss and repeated tones. Retain only planted steps and pickup contact.
    source=ROOT.parent/'outputs/voice-note-audible-sound-v8'
    effects,rate=p.wav_read(source/'action-effects.wav');effects=effects.reshape(-1,2)
    mask=np.zeros(len(effects),np.float32)
    for start,end in [(1.09,1.24),(1.79,1.95)]:
        a=round(start*rate);b=round(end*rate);mask[a:b]=.75
    effects*=mask[:,None]
    p.wav_write(OUT/'action-effects.wav',effects,rate)
    shutil.copy2(source/'narration.wav',OUT/'narration.wav')
    p.run([p.FFMPEG,'-y','-v','error','-i',OUT/'narration.wav','-i',OUT/'action-effects.wav','-filter_complex','[0:a][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95:level=false[a]','-map','[a]',OUT/'mix.wav'],'mix.log',30)
    p.render(PLAN,caps)
    p.run([p.BLENDER,'-b','--python-exit-code',1,ROOT.parent/'approved-v3/assets/cipher-rig.blend','--python',ROOT/'build_edit.py','--python',ROOT/'add_performance_phone.py'],'blender.log',180)
    p.review_artifacts(PLAN)
    p.run([p.FFMPEG,'-hide_banner','-i',OUT/'mix.wav','-af','ebur128=peak=true','-f','null','-'],'audio-meter.log',30)
    p.save(OUT/'review-checklist.json',{'full_decode':'passed by shared renderer','actual_encoded_frame_review':'pending','changes':['Reaction reserved for playback','Phone-directed eye placement','Lower contrast scene detail','Removed synthetic noise bed and incidental swishes'],'known_limitations':['Narration still owner-rated robotic','No direct listening capability','Sparse procedural contact effects are not recorded Foley','No new screen-tap action or sound'],'publication':'Not published; owner review required','duration':PLAN['duration'],'creative_approval':False})
    shutil.copy2(ROOT/'work/studio-v5/captions.json',OUT/'caption-timing.json')
    p.status('rendered_awaiting_actual_edit_review',frames=454,duration=PLAN['duration'])
    p.notify('Focused acting polish rendered. Review frames and provisional voice-note-release-v9 ready; owner listening and actual-edit review pending.')

def supervise():
    configure()
    try:p.run([p.PYTHON,'-u',Path(__file__),'--work'],'worker.log',1200)
    except Exception as exc:p.status('failed',error=str(exc));p.notify('Acting polish stopped; completed stages and logs retained in work/release-v9.')

if __name__=='__main__':
    if '--preview' in sys.argv:preview()
    elif '--work' in sys.argv:work()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:
        if (WORK/'launch.json').exists():raise RuntimeError('Existing revision retained; no duplicate job')
        with (WORK/'supervisor.log').open('ab') as log:
            child=subprocess.Popen([p.PYTHON,'-u',Path(__file__),'--supervise'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=p.FLAGS|0x8|0x200)
        p.save(WORK/'launch.json',{'pid':child.pid,'state':'launched_not_completed'})
        print('Focused polish launched:',child.pid)
