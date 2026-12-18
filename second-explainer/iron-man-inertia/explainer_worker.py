"""Bounded hidden production of the approved Iron Man review candidate.

Offline narration, measured captions, shot checkpoints, separate sound stems,
editable source/motion and retained validation. No upload.
"""
from pathlib import Path
import os,sys,json,time,subprocess,hashlib,wave,re,difflib,math,traceback
import numpy as np
import imageio_ffmpeg
from PIL import Image,ImageDraw
from explainer_scene import ROOT,PROJECT,Explainer,BEATS,FPS

WORK=ROOT/'work/full-v1';OUT=ROOT/'outputs/full-v1';REVIEW=ROOT/'review/full-v1'
CLIP=PROJECT.parent/'clipflow';PY=CLIP/'.venv/Scripts/python.exe'
VOICEPY=CLIP/'.tools/chatterbox/Scripts/python.exe'
FFMPEG=imageio_ffmpeg.get_ffmpeg_exe();FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
VIDEO=OUT/'cipher-iron-man-review-v1.mp4'
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1')
for p in (WORK,OUT,REVIEW,WORK/'shots'):p.mkdir(parents=True,exist_ok=True)

def save(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,indent=2),encoding='utf-8');temp.replace(path)
def status(phase,**extra):
    save(WORK/'status.json',dict(phase=phase,pid=os.getpid(),updated_at=time.time(),video=str(VIDEO),published=False,creative_approval=False,**extra))
def run(cmd,log,timeout):
    with (WORK/log).open('ab') as f:
        proc=subprocess.Popen(list(map(str,cmd)),cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,creationflags=FLAGS)
        try:code=proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=12,creationflags=FLAGS)
            raise TimeoutError(f'{log}: time limit reached; checkpoints retained')
        if code:raise RuntimeError(f'{log}: stage failed; see retained log')
def notify(message):
    save(WORK/'notification.json',dict(message=message,time=time.time(),receipt='unverified'))
    subprocess.Popen(['powershell.exe','-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',
        str(PROJECT/'first-explainer/notify.ps1'),'-Message',message],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)
def readwav(path):
    with wave.open(str(path),'rb') as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768
        return a.reshape(-1,w.getnchannels()),w.getframerate()
def writewav(path,a,rate):
    if a.ndim==1:a=a[:,None]
    with wave.open(str(path),'wb') as w:
        w.setnchannels(a.shape[1]);w.setsampwidth(2);w.setframerate(rate);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())

def speech():
    if (WORK/'timing.json').exists():return json.loads((WORK/'timing.json').read_text()),json.loads((WORK/'captions.json').read_text())
    if not (OUT/'narration-source.wav').exists():
        status('generating_one_provisional_narration_take');run([VOICEPY,'-u',ROOT/'explainer_voice.py'],'voice.log',900)
    status('measuring_speech_and_caption_timing')
    run([FFMPEG,'-y','-v','error','-i',OUT/'narration-source.wav','-ar','16000','-ac','1',WORK/'recognition.wav'],'recognition-convert.log',25)
    from faster_whisper import WhisperModel
    model=WhisperModel(str(CLIP/'models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
    a,rate=readwav(WORK/'recognition.wav')
    segments,_=model.transcribe(a[:,0],language='en',word_timestamps=True,beam_size=3,vad_filter=False,condition_on_previous_text=False)
    words=[dict(text=w.word.strip(),start=w.start,end=w.end,probability=w.probability) for s in segments for w in (s.words or []) if w.end>w.start]
    expected=[w for _,text in BEATS for w in text.split()]
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    matcher=difflib.SequenceMatcher(None,list(map(norm,expected)),[norm(w['text']) for w in words],autojunk=False)
    if not words or matcher.ratio()<.65:raise ValueError('Speech/script coverage uncertain; take retained, no automatic voice retry')
    mapping={};corrections=[]
    for tag,a,b,c,d in matcher.get_opcodes():
        for j in range(a,b):mapping[j]=min(len(words)-1,c+int((j-a)*(d-c)/max(1,b-a))) if d>c else min(c,len(words)-1)
        if tag!='equal':corrections.append(dict(operation=tag,script=' '.join(expected[a:b]),recognition=' '.join(w['text'] for w in words[c:d])))
    source,sr=readwav(OUT/'narration-source.wav');duration=math.ceil(len(source)/sr*FPS)/FPS
    offsets=[];cursor=0
    for _,text in BEATS:offsets.append(cursor);cursor+=len(text.split())
    starts=[0]+[round(words[mapping[o]]['start']*FPS)/FPS for o in offsets[1:]]
    ends=starts[1:]+[duration]
    if any(b-a<.7 for a,b in zip(starts,ends)):raise ValueError('Ambiguous scene boundary; audio retained for review')
    shots=[];cues=[]
    for (name,text),start,end,offset in zip(BEATS,starts,ends,offsets):
        shots.append(dict(id=name,text=text,start=start,end=end))
        authored=text.split()
        for j in range(0,len(authored),6):
            k=min(len(authored)-1,j+5);begin=max(start,words[mapping[offset+j]]['start']);finish=min(end,words[mapping[offset+k]]['end'])
            if finish>begin:cues.append(dict(start=begin,end=finish,text=' '.join(authored[j:k+1]),method='Authored phrase over measured ASR word span'))
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    cues=[c for c in cues if c['end']>c['start']]
    plan=dict(duration=duration,shots=shots,words_per_minute=len(expected)/duration*60,time_stretch=False)
    caps=dict(cues=cues,recognition=words,similarity=matcher.ratio(),corrections=corrections,listening_review='Required; ASR does not prove naturalness or exact spoken content')
    save(WORK/'timing.json',plan);save(WORK/'captions.json',caps)
    save(OUT/'speech-timing-review.json',caps)
    def stamp(t):
        n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
    (OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    run([FFMPEG,'-y','-v','error','-i',OUT/'narration-source.wav','-t',shots[0]['end'],OUT/'opening-voice-preview.wav'],'opening-preview.log',20)
    return plan,caps

def sound(plan):
    if (OUT/'mix.wav').exists():return
    status('building_sparse_action_effects');rate=48000;stem=np.zeros((round(plan['duration']*rate),2),np.float32)
    rng=np.random.default_rng(2711);events=[]
    def cue(at,length,kind,level):
        start=round(at*rate);n=min(round(length*rate),len(stem)-start)
        if n<=0:return
        t=np.arange(n)/rate;noise=rng.normal(size=n)
        a=np.convolve(noise,np.ones(21 if kind=='jet' else 51)/(21 if kind=='jet' else 51),mode='same')
        envelope=np.sin(np.pi*np.arange(n)/max(1,n-1))**2 if kind=='jet' else np.minimum(t/.006,1)*np.exp(-t*23)
        a*=envelope;a*=level/max(.0001,float(abs(a).max()))
        stem[start:start+n]+=a[:,None]
        events.append(dict(time=at,duration=length,kind=kind,peak_before_mix=level,provenance='Original local filtered-noise texture; listening approval pending'))
    for s in plan['shots']:
        length=s['end']-s['start']
        if s['id'] in ('hook','brake'):cue(s['start']+length*.16,length*.62,'jet',.022)
        if s['id']=='rigid':cue(s['start']+length*.44,.16,'contact',.042)
        if s['id']=='mat':cue(s['start']+length*.31,.28,'soft_landing',.035)
    writewav(OUT/'action-effects.wav',stem,rate);writewav(OUT/'background-only.wav',stem,rate)
    save(OUT/'sound-cues.json',dict(events=events,music='none',ambient_loop='none',speech_priority=True))
    run([FFMPEG,'-y','-v','error','-i',OUT/'narration-source.wav','-af','loudnorm=I=-16:TP=-2:LRA=9','-ar',rate,'-ac','2',OUT/'narration.wav'],'narration-level.log',35)
    run([FFMPEG,'-y','-v','error','-i',OUT/'narration.wav','-i',OUT/'action-effects.wav','-filter_complex',
        '[0:a][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95:level=false[a]','-map','[a]','-ar',rate,OUT/'mix.wav'],'mix.log',35)
    a,_=readwav(OUT/'mix.wav');save(OUT/'audio-review.json',dict(peak_dbfs=20*math.log10(max(1e-10,float(abs(a).max()))),
        clipped_samples=int((abs(a)>=.999).sum()),naturalness='Provisional built-in voice. Prior owner criticism retained; no direct listening capability.',
        voice_cloning=False,time_stretch=False,effects='Sparse original synthesis; owner listening review needed'))

def render(plan,caps):
    status('rendering_full_explainer',duration=plan['duration']);m=Explainer(plan);paths=[]
    for i,s in enumerate(plan['shots']):
        path=WORK/'shots'/f'{i:02d}-{s["id"]}.mp4';paths.append(path)
        if path.exists():continue
        start=round(s['start']*FPS);end=round(s['end']*FPS);temp=path.with_suffix('.part.mp4');motion=[]
        cmd=[FFMPEG,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r',FPS,'-i','pipe:0',
             '-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',temp]
        with (WORK/f'shot-{i}.log').open('wb') as log:
            proc=subprocess.Popen(list(map(str,cmd)),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=FLAGS)
            try:
                for frame in range(start,end):
                    im,tr=m.frame(frame/FPS,caps['cues']);proc.stdin.write(im.resize((540,960)).tobytes())
                    motion.append(dict(frame=frame,world={n:a.tolist() for n,a in tr.items()}))
                proc.stdin.close()
                if proc.wait(timeout=30):raise RuntimeError('Shot encoding failed')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        temp.replace(path);save(WORK/'shots'/f'{i:02d}-motion.json',motion)
    listing=WORK/'concat.txt';listing.write_text('\n'.join("file '"+str(p).replace('\\','/')+"'" for p in paths))
    run([FFMPEG,'-y','-v','error','-f','concat','-safe','0','-i',listing,'-c','copy',OUT/'visuals-silent.mp4'],'concat.log',60)
    candidate=OUT/'cipher-iron-man-review-v1.part.mp4'
    run([FFMPEG,'-y','-v','error','-i',OUT/'visuals-silent.mp4','-i',OUT/'mix.wav','-map','0:v:0','-map','1:a:0',
        '-c:v','copy','-c:a','aac','-b:a','192k','-t',plan['duration'],'-movflags','+faststart',candidate],'mux.log',60)
    run([FFMPEG,'-v','error','-xerror','-i',candidate,'-progress',WORK/'decode.txt','-f','null','-'],'decode.log',80)
    counts=[int(s.split('=')[1]) for s in (WORK/'decode.txt').read_text().splitlines() if s.startswith('frame=')]
    if not counts or counts[-1]!=round(plan['duration']*FPS):raise ValueError('Incomplete final decode')
    candidate.replace(VIDEO)

def review(plan):
    status('preparing_actual_edit_review')
    sheet=Image.new('RGB',(1080,1920))
    for i,s in enumerate(plan['shots']):
        for j,f in enumerate((.22,.55)):
            path=REVIEW/f'encoded-{i}-{j}.png';at=s['start']+(s['end']-s['start'])*f
            run([FFMPEG,'-y','-v','error','-ss',at,'-i',VIDEO,'-frames:v','1',path],'review-frames.log',15)
            sheet.paste(Image.open(path).resize((270,480)),((i%4)*270,(i//4*2+j)*480))
    sheet.save(REVIEW/'actual-edit-contact-sheet.jpg')
    save(OUT/'validation.json',dict(duration=plan['duration'],frames=round(plan['duration']*FPS),width=540,height=960,fps=FPS,
         full_decode='passed',actual_encoded_visual_review='pending',direct_listening='unavailable; owner review required',
         narration='Provisional built-in voice; no claim of solved naturalness',published=False,creative_approval=False,spend_inr=0))

def work():
    plan,caps=speech();sound(plan)
    if not VIDEO.exists():render(plan,caps)
    review(plan)
    save(OUT/'editable-sources.json',dict(scene=str(ROOT/'explainer_scene.py'),movement_baseline=str(ROOT/'stickman_sample_v3.py'),
         accepted_rig=str(PROJECT/'approved-v3/assets/cipher-rig.blend'),timing=str(WORK/'timing.json'),motion=str(WORK/'shots'),
         captions=str(OUT/'captions.srt'),audio_stems=['narration.wav','action-effects.wav'],
         limitations='Curved cutout deformation is authored in Python; original Blender rig retained as source, not claimed to contain that deformation.'))
    status('rendered_awaiting_actual_visual_and_owner_review',duration=plan['duration'])
    notify('Iron Man review draft rendered with captions and provisional narration. Ready for visual/listening review. Nothing uploaded.')

def supervise():
    try:run([PY,'-u',ROOT/'explainer_worker.py','--work'],'worker.log',1500)
    except Exception as exc:
        status('failed',error=str(exc));notify('Iron Man draft stopped. Logs and completed stages retained; nothing uploaded.')
    finally:(WORK/'active.lock').unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if VIDEO.exists() and (OUT/'validation.json').exists():raise SystemExit('Existing draft retained; duplicate launch refused')
        for path in [PY,VOICEPY,CLIP/'models/whisper-tiny/model.bin',PROJECT/'approved-v3/assets/cipher-rig.blend']:
            if not path.exists():raise FileNotFoundError(path)
        files=['story.json','explainer_scene.py','explainer_voice.py','explainer_worker.py','stickman_sample_v3.py','body_mechanics_v2.py','flight_scene.py']
        digest=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in files)).hexdigest();marker=WORK/'source.json'
        if marker.exists() and json.loads(marker.read_text())['sha256']!=digest:raise RuntimeError('Sources changed; retain old checkpoints and use a new revision')
        save(marker,dict(sha256=digest))
        fd=os.open(WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
        status('launching_not_completed')
        try:
            with (WORK/'supervisor.log').open('ab') as log:
                child=subprocess.Popen([str(PY),'-u',str(ROOT/'explainer_worker.py'),'--supervise'],cwd=ROOT,
                    stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
            if child.poll() is not None:raise RuntimeError('Supervisor exited at launch')
            save(WORK/'launch.json',dict(pid=child.pid,time=time.time(),state='launched_not_completed'))
            print(json.dumps(dict(launched=True,pid=child.pid,status=str(WORK/'status.json'))))
        except Exception:
            (WORK/'active.lock').unlink(missing_ok=True);raise
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
