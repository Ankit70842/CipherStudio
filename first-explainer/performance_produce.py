"""Bounded detached production of the acting excerpt only; no model work."""
from pathlib import Path
import os,sys,json,time,subprocess,traceback
import numpy as np
from PIL import Image
import produce as p
from phone_performance import PerformanceMovie,timing,KEYS

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work/phone-performance-v1';OUT=ROOT.parent/'outputs/phone-performance-v1';REVIEW=ROOT/'review/phone-performance'
for folder in (WORK,OUT,REVIEW):folder.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=PerformanceMovie;p.VIDEO_NAME='cipher-phone-performance-v1.mp4'
os.environ.update(PYTHONDONTWRITEBYTECODE='1',CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),
 CIPHER_BLEND_NAME='cipher-phone-performance-v1.blend',CIPHER_STORY_FILE=str(ROOT/'phone-performance-keys.json'),
 CIPHER_VISUAL_SOURCE=str(ROOT/'phone_performance.py'))

def work():
    p.status('rendering_performance_excerpt')
    plan=timing();movie=PerformanceMovie(plan)
    p.save(WORK/'timing.json',plan);p.save(WORK/'captions.json',{'cues':[]})
    p.wav_write(OUT/'mix.wav',np.zeros((8*24000,2),np.float32),24000)
    movie.phone_art.save(WORK/'phone-prop.png')
    props=[{'frame':i+1,'world':movie.prop(i/24).tolist(),'held':i/24>=KEYS['grasp_time']} for i in range(192)]
    p.save(WORK/'prop-motion.json',props);p.save(OUT/'performance-keys.json',KEYS)
    count=p.render(plan,{'cues':[]})
    p.status('building_editable_performance')
    p.run([p.BLENDER,'-b','--python-exit-code','1',ROOT.parent/'approved-v3/assets/cipher-rig.blend',
       '--python',ROOT/'build_edit.py','--python',ROOT/'add_performance_phone.py'],'blender-edit.log',120)
    if not (OUT/'cipher-phone-performance-v1.blend').exists():raise RuntimeError('Editable performance project missing')
    frames=[]
    for i,t in enumerate([.1,1.4,1.8,2.5,3.5,4.5,6,7.8]):
        dest=REVIEW/f'decoded-performance-{i}.png'
        p.run([p.FFMPEG,'-y','-v','error','-ss',t,'-i',OUT/p.VIDEO_NAME,'-frames:v','1',dest],'review.log',10)
        frames.append(dest)
    sheet=Image.new('RGB',(1440,1280),'#08101b')
    for i,dest in enumerate(frames):sheet.paste(Image.open(dest).resize((360,640)),((i%4)*360,(i//4)*640))
    sheet.save(REVIEW/'decoded-performance-review.jpg',quality=94)
    p.run([p.FFMPEG,'-y','-v','error','-i',OUT/p.VIDEO_NAME,'-vf','fps=10,scale=270:480','-loop','0',REVIEW/'decoded-performance.gif'],'review-gif.log',45)
    p.save(OUT/'technical-validation.json',{'duration':8,'frames':count,'metadata':json.loads((WORK/'encoded-metadata.json').read_text()),
       'full_decode':'passed','foot_and_grip_numeric_checks':'192 sampled poses passed before render',
       'phone_attachment':'Continuous hand-relative transform after 1.8 seconds',
       'artwork':'Accepted v3 character parts unchanged; existing relaxed hand used',
       'purpose':'Silent acting excerpt; no captions, diagram or narration to explain the action',
       'actual_render_motion_review':'pending','creative_approval':False,'spend_inr':0,'publishing':False})
    p.status('rendered_awaiting_agent_review',duration=8,frames=count,editable_project=str(OUT/'cipher-phone-performance-v1.blend'))
    p.notify('Eight-second phone pickup/listen/reaction preview rendered. Editable rig and carried prop saved. Actual motion review pending; see outputs/phone-performance-v1.')

def supervise():
    lock=WORK/'worker.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        p.status('starting');p.run([p.PYTHON,'-u',ROOT/'performance_produce.py','--work'],'worker.log',300)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Performance excerpt stopped: '+str(exc)[:150]+'. Existing full videos and frames retained.')
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if (WORK/'worker.lock').exists():raise RuntimeError('Performance worker exists; refusing duplicate launch')
        log=(WORK/'supervisor.log').open('ab')
        child=subprocess.Popen([str(p.PYTHON),'-u',str(ROOT/'performance_produce.py'),'--supervise'],cwd=ROOT,env=os.environ.copy(),
           stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
           creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        p.save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':child.pid,'status':str(WORK/'status.json'),'output':str(OUT)}))
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
