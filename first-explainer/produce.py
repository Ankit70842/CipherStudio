"""One-video local worker: bounded stages, retained checkpoints, no publishing.

The supervisor process enforces the overall time limit even inside model calls.
Run --preflight for short checks or --launch to detach; no monitoring required.
"""
from pathlib import Path
import argparse, ctypes, difflib, hashlib, json, math, os, re
import subprocess, sys, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw
import imageio_ffmpeg
from visuals import Movie, W, H, FPS, font, S

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
CLIP=PROJECT.parent/'clipflow'
WORK=ROOT/'work'; OUTPUT=PROJECT/'outputs/voice-note-v1'; REVIEW=ROOT/'review'
FFMPEG=Path(imageio_ffmpeg.get_ffmpeg_exe())
PYTHON=CLIP/'.venv/Scripts/python.exe'
VOICEPY=CLIP/'.tools/chatterbox/Scripts/python.exe'
BLENDER=CLIP/'.tools/blender-4.5.9-windows-x64/blender.exe'
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
VIDEO_NAME='cipher-voice-note-v1.mp4'
for p in (WORK,OUTPUT,REVIEW):p.mkdir(parents=True,exist_ok=True)

def save(path,value):
    path=Path(path);temp=path.with_suffix('.part.json')
    temp.write_text(json.dumps(value,indent=2),encoding='utf-8');temp.replace(path)

def status(state,**extra):
    save(WORK/'status.json',dict(state=state,pid=os.getpid(),updated_at=time.time(),
         video=str(OUTPUT/VIDEO_NAME),visual_review='pending',**extra))

def notify(message):
    save(WORK/'notification.json',{'message':message,'time':time.time()})
    subprocess.Popen(['powershell.exe','-NoProfile','-STA','-WindowStyle','Hidden',
      '-ExecutionPolicy','Bypass','-File',str(ROOT/'notify.ps1'),'-Message',message],
      creationflags=FLAGS,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def run(cmd,log,timeout=120):
    with (WORK/log).open('ab') as f:
        proc=subprocess.Popen([str(v) for v in cmd],cwd=ROOT,stdin=subprocess.DEVNULL,
             stdout=f,stderr=subprocess.STDOUT,creationflags=FLAGS)
        try:code=proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,creationflags=FLAGS,timeout=15)
            raise TimeoutError(f'{log} exceeded {timeout}s; checkpoints retained')
        if code:raise RuntimeError(f'{log} exited {code}; see retained log')

def wav_read(path):
    with wave.open(str(path),'rb') as f:
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(np.float32)/32768,f.getframerate()

def wav_write(path,a,rate):
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1 if a.ndim==1 else a.shape[1]);f.setsampwidth(2);f.setframerate(rate)
        f.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())

def fingerprint():
    files=[ROOT/'story.json',ROOT/'visuals.py',ROOT/'produce.py',ROOT/'build_edit.py',ROOT/'narrate.py',PROJECT/'approved-v3/assets/rig.json']
    h=hashlib.sha256()
    for p in files:h.update(p.read_bytes())
    return h.hexdigest()

def preflight():
    needed=[FFMPEG,PYTHON,VOICEPY,BLENDER,PROJECT/'approved-v3/assets/cipher-rig.blend',
       CLIP/'models/whisper-tiny/model.bin']
    needed += [CLIP/'models/chatterbox-turbo'/n for n in ('t3_turbo_v1.safetensors','s3gen_meanflow.safetensors','conds.pt','ve.safetensors')]
    for p in needed:
        if not p.is_file():raise FileNotFoundError(p)
    story=json.loads((ROOT/'story.json').read_text())
    movie=Movie({'duration':30,'shots':[dict(s,start=i*5,end=(i+1)*5,speech_end=(i+1)*5-.2) for i,s in enumerate(story['shots'])]})
    for t in (0,2,6,11,16,21,26,29.8):
        frame=movie.frame(t)
        assert frame.size==(720,1280)
        tr,blink,eye,point,i=movie.pose(t)
        for name,spec in __import__('visuals').v3.SPECS.items():
            parent=spec[0]
            local=np.linalg.inv(tr[parent])@tr[name]
            # Corrected joint offsets are never replaced by guessed pivots.
            assert abs(local[0,2]-spec[4][0])<1e-6
            assert abs(local[1,2]-spec[4][1])<(.701 if name=='torso' else 1e-6)
    print('PASS: local tools, cached models, eight compositions, and v3 joint offsets.')

def audio_timeline(story):
    marker=WORK/'timing.json'
    if marker.exists():return json.loads(marker.read_text())
    paths=[WORK/'audio'/f'beat-{i:02d}.wav' for i in range(len(story['shots']))]
    if not all(p.exists() for p in paths):
        status('generating_narration')
        run([VOICEPY,'-u',ROOT/'narrate.py'],'narration.log',1500)
    arrays=[wav_read(p) for p in paths]
    rate=arrays[0][1]
    if any(r!=rate for a,r in arrays):raise ValueError('Narrator sample rates differ')
    raw=sum(len(a)/rate for a,r in arrays)+sum(s['pause'] for s in story['shots'])+.15
    tempo=max(1,(raw-1.85)/35.0) if raw>39 else 1
    if tempo>1.2:raise ValueError('Narration needs editorial shortening; beats retained instead of aggressive time compression')
    cursor=.15;chunks=[np.zeros(round(cursor*rate),np.float32)];shots=[]
    for i,(shot,(a,r)) in enumerate(zip(story['shots'],arrays)):
        if tempo>1:
            adjusted=WORK/'audio'/f'beat-{i:02d}-paced.wav'
            run([FFMPEG,'-y','-v','error','-i',paths[i],'-af',f'atempo={tempo}',adjusted],'pacing.log')
            a,r=wav_read(adjusted)
        # Remove only near-silent trailing/leading samples; retain 60ms room.
        active=np.flatnonzero(abs(a)>.006)
        if len(active):a=a[max(0,int(active[0]) - round(.06*rate)):min(len(a),int(active[-1])+round(.08*rate))]
        speech=len(a)/rate;pause=shot['pause']
        shots.append(dict(shot,start=cursor,speech_end=cursor+speech,end=cursor+speech+pause))
        chunks.extend([a,np.zeros(round(pause*rate),np.float32)]);cursor+=speech+pause
        wav_write(WORK/'audio'/f'aligned-beat-{i:02d}.wav',a,rate)
    if not 20<=cursor<=40:raise ValueError(f'Narration duration {cursor:.2f}s outside 20–40s; retained for editorial correction')
    duration=math.ceil(cursor*FPS)/FPS
    audio=np.concatenate(chunks);audio=np.pad(audio,(0,max(0,round(duration*rate)-len(audio))))
    wav_write(WORK/'narration.wav',audio,rate)
    timing={'duration':duration,'shots':shots,'rate':rate,'tempo':tempo,'voice':'Cached Chatterbox Turbo built-in voice; no voice cloning'}
    save(marker,timing);return timing

def captions(timing):
    marker=WORK/'captions.json'
    if marker.exists():return json.loads(marker.read_text())
    from faster_whisper import WhisperModel
    model=WhisperModel(str(CLIP/'models/whisper-tiny'),device='cpu',compute_type='int8',
                      cpu_threads=4,num_workers=1,local_files_only=True)
    cues=[];transcripts=[];flags=[]
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    for i,shot in enumerate(timing['shots']):
        converted=WORK/'audio'/f'asr-{i:02d}.wav'
        run([FFMPEG,'-y','-v','error','-i',WORK/'audio'/f'aligned-beat-{i:02d}.wav','-ar','16000','-ac','1',converted],'asr-convert.log')
        a,rate=wav_read(converted)
        segments,_=model.transcribe(a,language='en',beam_size=3,word_timestamps=True,
                                   vad_filter=False,condition_on_previous_text=False)
        words=[{'text':w.word.strip(),'start':w.start+shot['start'],
                'end':min(shot['speech_end'],w.end+shot['start']),'probability':w.probability}
               for s in segments for w in (s.words or []) if w.end>w.start]
        heard=' '.join(w['text'] for w in words)
        similarity=difflib.SequenceMatcher(None,norm(shot['text']),norm(heard),autojunk=False).ratio()
        transcripts.append({'shot':i,'expected':shot['text'],'heard':heard,'similarity':similarity,'words':words})
        if similarity<.86:flags.append(f'Shot {i+1}: speech/script similarity {similarity:.2f}; listen before approval')
        # Correct punctuation/spelling only for one-to-one recognized tokens.
        scriptwords=shot['text'].split()
        if len(scriptwords)==len(words) and similarity>=.9:
            for word,expected in zip(words,scriptwords):word['text']=expected
        if not words:
            flags.append(f'Shot {i+1}: sentence-timed captions used; ASR found no reliable words')
            cues.append({'start':shot['start'],'end':shot['speech_end'],'text':shot['text'],'timing':'sentence bounds'})
            continue
        group=[]
        for word in words:
            if word['end']<=word['start']:continue
            if group and (len(group)>=6 or word['end']-group[0]['start']>2.2):
                cues.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(w['text'] for w in group),'timing':'recognized words'})
                group=[]
            group.append(word)
        if group:cues.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(w['text'] for w in group),'timing':'recognized words'})
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    cues=[c for c in cues if c['end']>c['start']]
    result={'cues':cues,'transcripts':transcripts,'review_flags':flags,'method':'Local Whisper word timestamps; no fabricated word gaps'}
    save(marker,result)
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUTPUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    return result

def score(timing,quiet=False):
    rate=24000;n=round(timing['duration']*rate);bed=np.zeros((n,2),np.float32)
    def note(at,freq,length,level,pan=0):
        begin=round(at*rate);count=min(n-begin,round(length*rate))
        if count<=0:return
        t=np.arange(count)/rate;env=np.minimum(t/.012,1)*np.exp(-t*7)
        a=np.sin(2*np.pi*freq*t)*env*level
        bed[begin:begin+count,0]+=a*(1-.3*pan);bed[begin:begin+count,1]+=a*(1+.3*pan)
    for i,at in enumerate(np.arange(.1,timing['duration'],1.2 if quiet else .6)):
        note(at,[164.81,220,246.94,329.63,196,293.66,246.94,220][i%8],.5,.009 if quiet else .024,(-1)**i)
    for i,s in enumerate(timing['shots']):
        if quiet:continue
        note(s['start'],660 if i in (0,3) else 440,.25,.06)
        if i==2:
            for j in range(3):note(s['start']+.2+j*.11,220*2**(j/12),.25,.045)
        if i==5:
            for j,f in enumerate([329.63,440,659.25]):note(s['speech_end']-.15+j*.12,f,.5,.05)
    if quiet:
        for at,freq in [(1.8,210),(3.3,880),(timing['shots'][-1]['start']+.65,880)]:note(at,freq,.07,.035)
    for s in timing['shots']:bed[round(s['start']*rate):round(s['speech_end']*rate)]*=.5
    bed*=np.minimum(np.arange(n)/rate/.3,1)[:,None]
    bed*=np.minimum((n-np.arange(n))/rate/.6,1)[:,None]
    wav_write(WORK/'sound-bed.wav',bed,rate)
    run([FFMPEG,'-y','-v','error','-i',WORK/'narration.wav','-i',WORK/'sound-bed.wav',
        '-filter_complex','[0:a]loudnorm=I=-16:TP=-2:LRA=9[v];[v][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
        '-map','[a]','-ar','48000','-ac','2',OUTPUT/'mix.wav'],'mix.log')

def render(timing,caption_data):
    status('rendering_edit',duration=timing['duration'])
    movie=Movie(timing);count=round(timing['duration']*FPS)
    motion=[]
    for i in range(count):
        tr,blink,expression,pointing,shot=movie.pose(i/FPS)
        motion.append({'frame':i+1,'world':{n:a.tolist() for n,a in tr.items()},
          'blink':blink,'expression':expression,'pointing':pointing,'shot':shot})
    save(WORK/'rig-motion.json',motion)
    for folder in ('graphics','character','edit'):(WORK/folder).mkdir(exist_ok=True)
    for i in range(count):
        edited=WORK/'edit'/f'{i:05d}.png'
        if edited.exists():continue
        t=i/FPS;g=movie.graphics(t);c=movie.character(t)
        g.save(WORK/'graphics'/f'{i:05d}.png');c.save(WORK/'character'/f'{i:05d}.png')
        g.alpha_composite(c)
        cue=next((v for v in caption_data['cues'] if v['start']<=t<v['end']),None)
        movie.caption(g,cue).convert('RGB').save(edited)
    candidate=OUTPUT/(Path(VIDEO_NAME).stem+'.part.mp4')
    run([FFMPEG,'-y','-v','error','-framerate',FPS,'-i',WORK/'edit/%05d.png','-i',OUTPUT/'mix.wav',
         '-map','0:v','-map','1:a','-frames:v',count,'-c:v','libx264','-preset','fast','-crf','18',
         '-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',candidate],'encode.log',240)
    run([FFMPEG,'-v','error','-xerror','-i',candidate,'-progress',WORK/'decode-progress.txt',
         '-nostats','-f','null','-'],'decode.log',120)
    decoded=[int(v.split('=',1)[1]) for v in (WORK/'decode-progress.txt').read_text().splitlines() if v.startswith('frame=')]
    if not decoded or decoded[-1]!=count:raise ValueError('Decoded frame count differs from the planned edit')
    reader=imageio_ffmpeg.read_frames(str(candidate))
    try:metadata=next(reader)
    finally:reader.close()
    if tuple(metadata['size'])!=(W,H) or abs(metadata['fps']-FPS)>.01:raise ValueError('Encoded size or frame rate differs')
    if abs(metadata['duration']-timing['duration'])>.15:raise ValueError('Encoded duration differs from narration timeline')
    if metadata.get('codec')!='h264' or not str(metadata.get('pix_fmt','')).startswith('yuv420p'):
        raise ValueError('Encoded video format differs from H.264/yuv420p')
    save(WORK/'encoded-metadata.json',metadata)
    candidate.replace(OUTPUT/VIDEO_NAME)
    return count

def review_artifacts(timing):
    video=OUTPUT/VIDEO_NAME
    # Review images are decoded from the encoded edit, including actual captions.
    samples=[]
    for i,s in enumerate(timing['shots']):
        for j,f in enumerate((.12,.48,.86)):
            t=s['start']+(s['end']-s['start'])*f
            target=REVIEW/f'decoded-{i:02d}-{j}.png'
            run([FFMPEG,'-y','-v','error','-ss',t,'-i',video,'-frames:v','1',target],'review.log')
            samples.append(target)
    # Six rows: one shot per row, three phases across; preserve readable thumbnail size.
    contact=Image.new('RGB',(1080,3840),'#07101c')
    for i,p in enumerate(samples):contact.paste(Image.open(p).resize((360,640)),((i%3)*360,(i//3)*640))
    contact.save(REVIEW/'decoded-edit-review.jpg',quality=94)
    # Low resolution all-frame visual review, no audio; final MP4 retains the mix.
    run([FFMPEG,'-y','-v','error','-i',video,'-vf','fps=8,scale=270:480','-loop','0',REVIEW/'decoded-edit-review.gif'],'review-gif.log',90)

def produce():
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1')
    preflight();key=fingerprint();manifest=WORK/'input-fingerprint.json'
    if manifest.exists() and json.loads(manifest.read_text())['sha256']!=key:
        raise RuntimeError('Inputs changed since checkpoint; use a new production revision to preserve prior work')
    save(manifest,{'sha256':key})
    story=json.loads((ROOT/'story.json').read_text());timing=audio_timeline(story)
    status('aligning_captions');caption_data=captions(timing)
    score(timing);count=render(timing,caption_data)
    status('building_editable_project');run([BLENDER,'-b','--python-exit-code','1',PROJECT/'approved-v3/assets/cipher-rig.blend',
         '--python',ROOT/'build_edit.py'],'blender-edit.log',180)
    if not (OUTPUT/'cipher-voice-note-v1.blend').exists():raise RuntimeError('Editable Blender export missing; see blender-edit.log')
    status('decoding_review_material');review_artifacts(timing)
    # Machine evidence is separate from human visual/listening review.
    save(OUTPUT/'technical-validation.json',{'decoded_without_errors':True,'frames':count,'fps':FPS,
      'width':W,'height':H,'duration':timing['duration'],'video':'H.264 yuv420p','audio':'AAC stereo',
      'fast_start':True,'caption_method':caption_data['method'],'caption_review_flags':caption_data['review_flags'],
      'actual_render_visual_review':'pending','narration_listening_review':'pending','creative_approval':False,
      'encoded_metadata':json.loads((WORK/'encoded-metadata.json').read_text()),
      'input_sha256':key,'publishing':False,'spend_inr':0})
    save(OUTPUT/'editorial-sources.json',{'sources':story['sources'],'notes':story['editorial_notes'],'rights':story['rights']})
    status('rendered_awaiting_agent_review',duration=timing['duration'],frames=count,
           editable_project=str(OUTPUT/'cipher-voice-note-v1.blend'),caption_review_flags=caption_data['review_flags'])
    notify('Explainer rendered. Actual edit review is pending. Open CipherStudio/outputs/voice-note-v1; status and decoded review frames are saved.')

def supervise():
    lock=WORK/'worker.lock'
    try:fd=os.open(str(lock),os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise RuntimeError('Worker lock exists; inspect saved status before restarting')
    os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        status('starting')
        run([PYTHON,'-u',ROOT/'produce.py','--work'],'worker.log',2400)
    except Exception as exc:
        status('failed',error=str(exc),checkpoints='retained')
        notify('Explainer stopped: '+str(exc)[:160]+'. Check first-explainer/work/status.json; retained work was not restarted.')
        raise
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--launch',action='store_true');parser.add_argument('--supervise',action='store_true')
    parser.add_argument('--work',action='store_true');args=parser.parse_args()
    if args.preflight:preflight()
    elif args.launch:
        preflight()
        if (WORK/'worker.lock').exists():raise RuntimeError('Existing worker lock; no duplicate launched')
        log=(WORK/'supervisor.log').open('ab')
        env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
        p=subprocess.Popen([str(PYTHON),'-u',str(ROOT/'produce.py'),'--supervise'],cwd=ROOT,env=env,
             stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
             creationflags=FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        save(WORK/'launch.json',{'pid':p.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':p.pid,'status_file':str(WORK/'status.json'),'output_folder':str(OUTPUT)}))
    elif args.supervise:supervise()
    elif args.work:
        try:produce()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
    else:parser.print_help()
