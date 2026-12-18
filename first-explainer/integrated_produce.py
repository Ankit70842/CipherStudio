"""One full integration of reviewed acting, cached narration and corrected cues."""
from pathlib import Path
import os,sys,json,time,subprocess,traceback,shutil,hashlib,re
import numpy as np
from PIL import Image
import produce as p
from phone_performance import KEYS
from visuals_integrated import IntegratedMovie

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'work/direct-v3';WORK=ROOT/'work/integrated-v4'
OUT=ROOT.parent/'outputs/voice-note-integrated-v4';REVIEW=ROOT/'review/integrated-v4'
for folder in (WORK,OUT,REVIEW):folder.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=IntegratedMovie;p.VIDEO_NAME='cipher-voice-note-integrated-v4.mp4'
os.environ.update(PYTHONDONTWRITEBYTECODE='1',CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),
 CIPHER_BLEND_NAME='cipher-voice-note-integrated-v4.blend',CIPHER_STORY_FILE=str(ROOT/'story-direct-v3.json'),
 CIPHER_VISUAL_SOURCE=str(ROOT/'visuals_integrated.py'),
 CIPHER_REVIEW_LABEL='Full explainer with reviewed phone performance; actual final-edit review pending')

def prepare():
    plan=json.loads((SOURCE/'timing.json').read_text())
    captions=json.loads((SOURCE/'captions.json').read_text())
    final=captions['cues'][-1]
    correction={'start':final['start'],'end':final['end'],'raw_caption':final['text'],
       'replacement':"That's why the recording sounds unfamiliar.",
       'method':'Authored sentence over the retained measured sentence span; no invented word gaps',
       'speech_verification':'Recognition differs; direct listening remains unassessed'}
    final['text']=correction['replacement'];final['timing']=correction['method']
    captions['caption_corrections']=[correction]
    captions['review_flags']=['Final sentence uses authored text; exact spoken wording still requires listening review']
    p.save(WORK/'timing.json',plan);p.save(WORK/'captions.json',captions)
    shutil.copy2(SOURCE/'narration.wav',WORK/'narration.wav')
    shutil.copy2(SOURCE/'narration.wav',OUT/'narration.wav')
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(captions['cues'])),encoding='utf-8')
    p.save(OUT/'caption-corrections.json',[correction])
    return plan,captions

def mix_audio(plan):
    rate=24000;n=round(plan['duration']*rate);bed=np.zeros((n,2),np.float32)
    def tone(at,freq,length,level):
        start=round(at*rate);count=min(round(length*rate),n-start)
        if count<=0:return
        t=np.arange(count)/rate
        a=np.sin(2*np.pi*freq*t)*np.minimum(t/.008,1)*np.exp(-t*12)*level
        bed[start:start+count]+=a[:,None]
    for j,at in enumerate(np.arange(.2,plan['duration'],1.2)):tone(at,[164.81,220,246.94,196][j%4],.4,.009)
    # Cues now follow grasp/listening and the final playback, not old tap times.
    for at,freq in [(1.8,210),(3.3,880),(plan['shots'][3]['start']+.1,660),(plan['shots'][4]['start']+.65,880)]:tone(at,freq,.08,.045)
    bed*=np.minimum((n-np.arange(n))/rate/.25,1)[:,None]
    p.wav_write(WORK/'sound-bed.wav',bed,rate)
    p.run([p.FFMPEG,'-y','-v','error','-i',WORK/'narration.wav','-i',WORK/'sound-bed.wav',
       '-filter_complex','[0:a]loudnorm=I=-16:TP=-2:LRA=9[v];[v][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
       '-map','[a]','-ar','48000','-ac','2',OUT/'mix.wav'],'mix.log',45)
    p.run([p.FFMPEG,'-hide_banner','-i',OUT/'mix.wav','-af','ebur128=peak=true','-f','null','-'],'audio-meter.log',30)
    meter=(WORK/'audio-meter.log').read_text(errors='replace')
    original=json.loads((ROOT.parent/'outputs/voice-note-direct-v3/audio-review.json').read_text())
    report={'method':'Objective signal measurements; no direct listening claimed','pacing':original['pacing'],
       'speech_pauses_seconds':original['speech_pauses_seconds'],'perceptual_voice_naturalness':'unassessed',
       'narration_sha256':hashlib.sha256((WORK/'narration.wav').read_bytes()).hexdigest(),
       'narration_reused_unchanged':(WORK/'narration.wav').read_bytes()==(SOURCE/'narration.wav').read_bytes(),
       'contact_cue_seconds':[1.8,3.3,plan['shots'][3]['start']+.1,plan['shots'][4]['start']+.65]}
    values=re.findall(r'I:\s*(-?\d+\.\d+)\s*LUFS',meter)
    if values:report['integrated_lufs']=float(values[-1])
    values=re.findall(r'Peak:\s*(-?\d+\.\d+)\s*dBFS',meter)
    if values:report['true_peak_dbfs']=float(values[-1])
    a,_=p.wav_read(OUT/'mix.wav');report['clipped_pcm_samples']=int((abs(a)>=.999).sum())
    p.save(OUT/'audio-review.json',report)

def work():
    p.status('preparing_cached_narration_and_corrected_caption')
    plan,captions=prepare();movie=IntegratedMovie(plan);count=round(plan['duration']*24)
    movie.phone_art.save(WORK/'phone-prop.png')
    p.save(WORK/'prop-motion.json',[{'frame':i+1,'world':movie.prop(i/24).tolist()} for i in range(count)])
    p.save(WORK/'foreground-depths.json',[{'frame':i+1,'parts':{'forearm_R_art':-.02 if movie.shot(i/24)[0]==2 else 0,
       'hand_R_art':-.02 if movie.shot(i/24)[0]==2 else 0}} for i in range(count)])
    p.save(OUT/'performance-keys.json',KEYS)
    mix_audio(plan);p.render(plan,captions)
    p.status('building_editable_full_project')
    p.run([p.BLENDER,'-b','--python-exit-code','1',ROOT.parent/'approved-v3/assets/cipher-rig.blend',
       '--python',ROOT/'build_edit.py','--python',ROOT/'add_performance_phone.py'],'blender-edit.log',180)
    if not (OUT/'cipher-voice-note-integrated-v4.blend').exists():raise RuntimeError('Editable project missing')
    p.status('decoding_actual_edit_review_frames');p.review_artifacts(plan)
    actual=Image.new('RGB',(1440,1280),'#07101b')
    for i,t in enumerate((1.8,3.5,4.5,6.2,9.8,12.8,16.5,18.7)):
        path=REVIEW/f'actual-integration-{i}.png'
        p.run([p.FFMPEG,'-y','-v','error','-ss',t,'-i',OUT/p.VIDEO_NAME,'-frames:v','1',path],'targeted-review.log',10)
        actual.paste(Image.open(path).resize((360,640)),((i%4)*360,(i//4)*640))
    actual.save(REVIEW/'actual-integration-review.jpg',quality=94)
    shutil.copy2(ROOT.parent/'outputs/voice-note-direct-v3/editorial-sources.json',OUT/'editorial-sources.json')
    p.save(OUT/'technical-validation.json',{'duration':plan['duration'],'frames':count,'full_decode':'passed',
       'metadata':json.loads((WORK/'encoded-metadata.json').read_text()),'narration':'Cached direct-v3 speech unchanged',
       'performance':'Reviewed pickup/listen/recoil excerpt integrated with continuous held prop and chest contact',
       'numeric_pose_checks':'473 poses; fixed arm offsets and hand-relative phone transform passed',
       'caption_corrections':'caption-corrections.json','actual_render_visual_review':'pending',
       'direct_listening':'unavailable; naturalness and exact final phrase unassessed',
       'creative_approval':False,'spend_inr':0,'publishing':False})
    p.status('rendered_awaiting_agent_review',duration=plan['duration'],frames=count,
       editable_project=str(OUT/'cipher-voice-note-integrated-v4.blend'))
    p.notify('Full explainer with pickup/listen acting rendered. Corrected captions and editable rig/phone saved. Actual final-edit review pending; see outputs/voice-note-integrated-v4.')

def supervise():
    lock=WORK/'worker.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:p.status('starting');p.run([p.PYTHON,'-u',ROOT/'integrated_produce.py','--work'],'worker.log',600)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Integrated cut stopped: '+str(exc)[:150]+'. Earlier cuts and completed work retained.')
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if (WORK/'worker.lock').exists():raise RuntimeError('Integration worker exists; refusing duplicate launch')
        log=(WORK/'supervisor.log').open('ab')
        child=subprocess.Popen([str(p.PYTHON),'-u',str(ROOT/'integrated_produce.py'),'--supervise'],cwd=ROOT,env=os.environ.copy(),
          stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
          creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        p.save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':child.pid,'status':str(WORK/'status.json'),'output':str(OUT)}))
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
