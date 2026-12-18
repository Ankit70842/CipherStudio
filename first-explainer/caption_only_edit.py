"""Remove redundant upper labels; preserve reviewed performance and audio."""
from pathlib import Path
import os,sys,subprocess,shutil,json
from PIL import Image
import produce as p
from release_polish import PolishMovie,PLAN
from visuals import W,H,S
from phone_performance import blit,KEYS

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work/caption-only-v10';OUT=ROOT.parent/'outputs/voice-note-caption-only-v10';REVIEW=ROOT/'review/caption-only-v10'
SOURCE=ROOT/'work/release-v9'
for d in (WORK,OUT,REVIEW):d.mkdir(parents=True,exist_ok=True)

class CaptionOnlyMovie(PolishMovie):
    def graphics(self,t):
        im=Image.new('RGBA',(W,H),'#172b3a')
        import numpy as np
        blit(im,self.room,self.camera(t)@np.diag([1/S,1/S,1]))
        if t<KEYS['grasp_time']:self.phone(im,t)
        return im

    def character(self,t):
        # Only the background layer changes; reuse completed character pixels.
        return Image.open(SOURCE/'character'/f'{round(t*24):05d}.png').convert('RGBA')

def configure():
    p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=CaptionOnlyMovie;p.VIDEO_NAME='cipher-voice-note-caption-only-v10.mp4'
    os.environ.update(CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),CIPHER_BLEND_NAME='cipher-voice-note-caption-only-v10.blend',CIPHER_STORY_FILE=str(ROOT/'story-studio-v5.json'),CIPHER_VISUAL_SOURCE=str(Path(__file__)),CIPHER_REVIEW_LABEL='Top panels removed; bottom narration captions retained. Owner listening approval pending.')

def work():
    configure();p.status('removing_top_labels')
    for name in ('timing.json','captions.json','phone-prop.png','prop-motion.json','foreground-depths.json'):
        shutil.copy2(SOURCE/name,WORK/name)
    previous=ROOT.parent/'outputs/voice-note-release-v9'
    for name in ('mix.wav','narration.wav','action-effects.wav'):shutil.copy2(previous/name,OUT/name)
    caps=json.loads((WORK/'captions.json').read_text())
    p.render(PLAN,caps)
    p.run([p.BLENDER,'-b','--python-exit-code',1,ROOT.parent/'approved-v3/assets/cipher-rig.blend','--python',ROOT/'build_edit.py','--python',ROOT/'add_performance_phone.py'],'blender.log',180)
    p.review_artifacts(PLAN)
    p.save(OUT/'validation.json',{'full_decode':'passed by shared renderer','top_text_panels':'Removed from all graphics frames','bottom_captions':'Preserved with existing timings','character_frames':'Reused verbatim from release-v9','audio':'Reused unchanged from release-v9','actual_encoded_visual_review':'pending','creative_approval':False,'published':False})
    p.status('rendered_awaiting_actual_edit_review',frames=454,duration=PLAN['duration'])
    p.notify('Top labels removed. Caption-only v10 rendered; bottom captions and existing performance/audio retained. Review pending in outputs/voice-note-caption-only-v10.')

def supervise():
    configure()
    try:p.run([p.PYTHON,'-u',Path(__file__),'--work'],'worker.log',900)
    except Exception as exc:p.status('failed',error=str(exc));p.notify('Caption-only edit stopped; logs retained in work/caption-only-v10.')

if __name__=='__main__':
    if '--preview' in sys.argv:
        movie=CaptionOnlyMovie(PLAN);im=movie.graphics(8.3);im.alpha_composite(movie.character(8.3))
        movie.caption(im,{'text':'Vibrations also travel through your skull.'}).save(REVIEW/'layout-preview.png')
        print('Layout preview saved.')
    elif '--work' in sys.argv:work()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:
        if (WORK/'launch.json').exists():raise RuntimeError('Existing revision retained; no duplicate job')
        with (WORK/'supervisor.log').open('ab') as log:
            child=subprocess.Popen([p.PYTHON,'-u',Path(__file__),'--supervise'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=p.FLAGS|0x8|0x200)
        p.save(WORK/'launch.json',{'pid':child.pid,'state':'launched_not_completed'})
        print('Caption-only edit launched:',child.pid)
