"""Acting revision: retain the finished cut, reuse speech, render independently."""
from pathlib import Path
import os,json,sys,subprocess,math,time,traceback
import numpy as np
import produce as p
from visuals_lively import LivelyMovie

ROOT=Path(__file__).resolve().parent
ORIGINAL=ROOT/'work'
OLD_OUT=ROOT.parent/'outputs/voice-note-v1'
WORK=ROOT/'work/lively-v2'
OUT=ROOT.parent/'outputs/voice-note-lively-v2'
REVIEW=ROOT/'review/lively-v2'
for folder in (WORK,OUT,REVIEW,WORK/'audio'):folder.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=LivelyMovie
p.VIDEO_NAME='cipher-voice-note-lively-v2.mp4'
os.environ.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
 CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),CIPHER_BLEND_NAME='cipher-voice-note-lively-v2.blend')

def prepare_audio():
    if (WORK/'timing.json').exists():
        return json.loads((WORK/'timing.json').read_text()),json.loads((WORK/'captions.json').read_text())
    source=json.loads((ORIGINAL/'timing.json').read_text())
    captions=json.loads((OLD_OUT/'caption-review-r1/captions.json').read_text())
    cursor=.15;shots=[];cues=[];chunks=[];pauses=[.9,.4,.6,.7,.6,1.0]
    for i,s in enumerate(source['shots']):
        dest=WORK/'audio'/f'beat-{i:02d}.wav'
        if not dest.exists():
            p.run([p.FFMPEG,'-y','-v','error','-i',ORIGINAL/'audio'/f'aligned-beat-{i:02d}.wav',
                    '-af','atempo=0.94',dest],'speech-pacing.log',30)
        a,rate=p.wav_read(dest)
        if not chunks:chunks.append(np.zeros(round(cursor*rate),np.float32))
        speech=len(a)/rate;scale=speech/(s['speech_end']-s['start'])
        shot=dict(s,start=cursor,speech_end=cursor+speech,end=cursor+speech+pauses[i],pause=pauses[i])
        for cue in captions['cues']:
            if s['start']-.001<=cue['start']<s['end']:
                start=cursor+(cue['start']-s['start'])*scale
                end=min(shot['end'],cursor+(cue['end']-s['start'])*scale)
                cues.append(dict(cue,start=start,end=end,timing='Source ASR timestamps mapped to cached speech at 0.94x'))
        chunks.extend([a,np.zeros(round(pauses[i]*rate),np.float32)]);shots.append(shot);cursor=shot['end']
    duration=math.ceil(cursor*p.FPS)/p.FPS
    assert 20<=duration<=40
    audio=np.concatenate(chunks);audio=np.pad(audio,(0,max(0,round(duration*rate)-len(audio))))
    p.wav_write(WORK/'narration.wav',audio,rate)
    timing={'duration':duration,'shots':shots,'rate':rate,'tempo':.94,
        'voice':source['voice'],'revision':'Topic-related prop interaction with reaction holds; speech reused'}
    captions=dict(captions,cues=cues,method='Cached recognized word timing, linearly mapped per slowed speech beat')
    p.save(WORK/'timing.json',timing);p.save(WORK/'captions.json',captions)
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    return timing,captions

def work():
    p.status('preparing_acting_revision')
    timing,captions=prepare_audio()
    p.score(timing)
    # Tactile cues follow actual contact, rather than generic transition chimes.
    rate=24000;fx=np.zeros((round(timing['duration']*rate),2),np.float32)
    for at,freq in [(.47,1100),(timing['shots'][3]['start']+.56,760),(timing['shots'][5]['start']+.7,530)]:
        x=np.arange(round(.10*rate))/rate
        click=np.sin(2*np.pi*freq*x)*np.exp(-x*65)*.08
        first=round(at*rate);fx[first:first+len(click)]+=click[:,None]
    p.wav_write(WORK/'contact-sounds.wav',fx,rate)
    p.run([p.FFMPEG,'-y','-v','error','-i',OUT/'mix.wav','-i',WORK/'contact-sounds.wav',
       '-filter_complex','[0:a][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
       '-map','[a]','-ar','48000',OUT/'mix-contact.wav'],'contact-mix.log',30)
    (OUT/'mix-contact.wav').replace(OUT/'mix.wav')
    count=p.render(timing,captions)
    p.status('building_editable_project')
    p.run([p.BLENDER,'-b','--python-exit-code','1',ROOT.parent/'approved-v3/assets/cipher-rig.blend',
            '--python',ROOT/'build_edit.py'],'blender-edit.log',180)
    if not (OUT/'cipher-voice-note-lively-v2.blend').exists():raise RuntimeError('Editable project export missing')
    p.status('decoding_review_material');p.review_artifacts(timing)
    p.save(OUT/'technical-validation.json',{'duration':timing['duration'],'frames':count,'decoded_without_errors':True,
      'encoded_metadata':json.loads((WORK/'encoded-metadata.json').read_text()),'accepted_v3_artwork':'unchanged',
      'corrected_v3_joint_offsets':'unchanged','new_acting':['tap play','recoil','touch side of head','tap record','adjust fader'],
      'narration':'Existing cached speech at 0.94x; no model rerun','actual_render_visual_review':'pending',
      'listening_review':'pending','creative_approval':False,'public_posting':False,'spend_inr':0})
    story=json.loads((ROOT/'story.json').read_text())
    p.save(OUT/'editorial-sources.json',{'sources':story['sources'],'notes':story['editorial_notes'],'rights':story['rights']})
    p.status('rendered_awaiting_agent_review',duration=timing['duration'],frames=count,
       editable_project=str(OUT/'cipher-voice-note-lively-v2.blend'))
    p.notify('Livelier explainer rendered: play/record interaction, head-touch and mixer action. Actual edit review remains pending. See outputs/voice-note-lively-v2.')

def supervise():
    lock=WORK/'worker.lock'
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        p.status('starting')
        p.run([p.PYTHON,'-u',ROOT/'lively_produce.py','--work'],'worker.log',600)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Livelier edit stopped: '+str(exc)[:160]+'. Earlier rendered cut and completed checkpoints are retained.')
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if (WORK/'worker.lock').exists():raise RuntimeError('Existing lively-v2 worker; refusing duplicate launch')
        log=(WORK/'supervisor.log').open('ab')
        child=subprocess.Popen([str(p.PYTHON),'-u',str(ROOT/'lively_produce.py'),'--supervise'],
          cwd=ROOT,env=os.environ.copy(),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
          creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        p.save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':child.pid,'status':str(WORK/'status.json'),'output':str(OUT)}))
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
