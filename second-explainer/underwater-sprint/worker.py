"""Bounded underwater production; existing worker helpers, no public upload call.

Actual encoded review is required before uploader approval; release already authorized.
"""
import os,sys,json,math,re,difflib,subprocess,time,hashlib,traceback
from scene import ROOT,PROJECT,BEATS,PoolMovie,np,Image,ImageDraw,FPS,v3
import explainer_worker as p
p.WORK=ROOT/'work/v1';p.OUT=ROOT/'outputs/v1';p.REVIEW=ROOT/'review/v1';p.VIDEO=p.OUT/'cipher-underwater-review-v1.mp4'
p.ROOT=ROOT
RUN=PROJECT/'automation/daily/runs/2026-11-28/02'
JOB=RUN/'upload-job-underwater-v1.json'
for path in (p.WORK,p.OUT,p.REVIEW,p.WORK/'shots'):path.mkdir(parents=True,exist_ok=True)

def run_state(state,**extra):
    path=RUN/'run.json';data=json.loads(path.read_text());data.update(state=state,updated_at=time.time(),**extra);p.save(path,data)

def check_section(i):
    from faster_whisper import WhisperModel
    path=p.OUT/'narration-beats'/f'{i:02d}.wav'
    rec=path.with_suffix('.16k.wav');p.run([p.FFMPEG,'-y','-v','error','-i',path,'-ar','16000','-ac','1',rec],f'check-{i}.log',20)
    a,sr=p.readwav(rec)
    model=WhisperModel(str(PROJECT.parent/'clipflow/models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
    segments,_=model.transcribe(a[:,0],language='en',word_timestamps=True,beam_size=3,vad_filter=False,condition_on_previous_text=False)
    words=[dict(text=w.word.strip(),start=w.start,end=w.end) for s in segments for w in (s.words or []) if w.end>w.start]
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    left=[norm(w) for w in BEATS[i][1].split()];right=[norm(w['text']) for w in words]
    matcher=difflib.SequenceMatcher(None,left,right,autojunk=False);ending=set(left[-2:]).issubset(set(right[-5:]))
    passed=bool(words) and matcher.ratio()>=.78 and ending
    mapping={};differences=[]
    for tag,a0,b,c,d in matcher.get_opcodes():
        if tag!='equal':differences.append(dict(operation=tag,script=' '.join(BEATS[i][1].split()[a0:b]),recognition=' '.join(w['text'] for w in words[c:d])))
        for k in range(a0,b):mapping[k]=min(len(words)-1,c+int((k-a0)*(d-c)/max(1,b-a0))) if d>c else min(c,len(words)-1)
    p.save(path.with_suffix('.alignment.json'),dict(passed=passed,similarity=matcher.ratio(),ending_present=ending,words=words,mapping=mapping,differences=differences,direct_listening=False))
    if not passed:raise ValueError('Speech coverage uncertain; retain take and stop without rerolls')

def speech():
    if (p.WORK/'timing.json').exists():return json.loads((p.WORK/'timing.json').read_text()),json.loads((p.WORK/'captions.json').read_text())
    p.status('generating_checked_underwater_narration')
    p.run([p.VOICEPY,'-u',ROOT/'voice.py'],'voice.log',1000)
    chunks=[];shots=[];cues=[];cursor=0;reports=[]
    for i,(name,text) in enumerate(BEATS):
        path=p.OUT/'narration-beats'/f'{i:02d}.wav';a,sr=p.readwav(path);r=json.loads(path.with_suffix('.alignment.json').read_text());reports.append(r)
        if not r['passed']:raise ValueError('Unchecked narration section')
        active=np.flatnonzero(abs(a[:,0])>.006)
        if not len(active):raise ValueError('Silent section')
        begin=max(0,int(active[0])-round(.12*sr));finish=min(len(a),int(active[-1])+round(.18*sr))
        trimmed=a[begin:finish];length=math.ceil(len(trimmed)/sr*FPS)/FPS
        trimmed=np.pad(trimmed,((0,max(0,round(length*sr)-len(trimmed))),(0,0)))
        start=cursor;cursor+=length;shots.append(dict(id=name,text=text,start=start,end=cursor));chunks.append(trimmed)
        words=r['words'];mapping=r['mapping'];authored=text.split();groups=[];group=[]
        # Sentence boundaries override the six-word cap; avoid dangling next-sentence words.
        sentence=[]
        for k,word in enumerate(authored):
            sentence.append(k)
            if re.search(r'[.!?]$',word) or k==len(authored)-1:
                count=math.ceil(len(sentence)/6)
                sizes=[len(sentence)//count+(j<len(sentence)%count) for j in range(count)]
                offset=0
                for size in sizes:
                    groups.append(sentence[offset:offset+size]);offset+=size
                sentence=[]
        for group in groups:
            lo=words[mapping[str(group[0])]]['start']-begin/sr;hi=words[mapping[str(group[-1])]]['end']-begin/sr
            c=dict(start=max(start,start+lo),end=min(cursor,start+hi),text=' '.join(authored[k] for k in group))
            if c['end']<=c['start']:raise ValueError('Ambiguous caption span')
            cues.append(c)
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    plan=dict(duration=cursor,shots=shots,time_stretch=False)
    p.writewav(p.OUT/'narration-source.wav',np.concatenate(chunks),sr)
    p.writewav(p.OUT/'opening-voice-preview.wav',chunks[0],sr)
    p.save(p.WORK/'timing.json',plan);p.save(p.WORK/'captions.json',cues);p.save(p.OUT/'speech-review.json',reports)
    def stamp(t):
        n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
    (p.OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    p.save(p.OUT/'voice-provenance.json',dict(engine='Cached Chatterbox Turbo built-in',settings=dict(seed=2712,temperature=.85,top_p=.95,repetition_penalty=1.1),one_attempt_per_section=True,cloning=False,tempo_factor=1,owner_reference='outputs/quality-fitness-preview-2026-11-28/owner-approval.json',naturalness='Owner accepted short preview direction; this new full narration still needs listening. Original section takes preserved.'))
    return plan,cues

def sound(plan):
    if (p.OUT/'mix.wav').exists():return
    source=p.OUT/'narration-source.wav';target=p.OUT/'narration.wav'
    result=subprocess.run([p.FFMPEG,'-hide_banner','-i',str(source),'-af','highpass=f=65,loudnorm=I=-16:TP=-2:LRA=9:print_format=json','-f','null','-'],capture_output=True,text=True,check=True,timeout=40,creationflags=p.FLAGS)
    match=re.search(r'\{\s*"input_i".*?\}',result.stderr,re.S)
    if not match:raise ValueError('Missing loudness measurements')
    m=json.loads(match.group());p.save(p.OUT/'loudness-measurement.json',m)
    if any(not math.isfinite(float(m[k])) for k in ('input_i','input_tp','input_lra','input_thresh','target_offset')):raise ValueError('Nonfinite loudness')
    filt=f"highpass=f=65,loudnorm=I=-16:TP=-2:LRA=9:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
    p.run([p.FFMPEG,'-y','-v','error','-i',source,'-af',filt,'-ar','48000','-ac','2',target],'narration-level.log',40)
    speech,sr=p.readwav(target);stem=np.zeros_like(speech)
    # No generic synthetic noise bed or fabricated splash. Retain editable stem.
    p.writewav(p.OUT/'action-effects.wav',stem,sr);p.writewav(p.OUT/'background-only.wav',stem,sr)
    p.save(p.OUT/'sound-cues.json',dict(events=[],music='none',ambience='none',reason='Narration-led explanatory contrast; omit unsourced/noisy effects. Silent editable stem retained.'))
    p.run([p.FFMPEG,'-y','-v','error','-i',target,'-i',p.OUT/'action-effects.wav','-filter_complex','[0:a][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95:level=false[a]','-map','[a]','-ar','48000',p.OUT/'mix.wav'],'mix.log',40)
    mix,_=p.readwav(p.OUT/'mix.wav')
    if not np.isfinite(mix).all() or abs(mix).max()>=.999:raise ValueError('Invalid/clipped audio')
    p.save(p.OUT/'audio-review.json',dict(peak_dbfs=20*math.log10(max(1e-10,float(abs(mix).max()))),clipped_samples=0,processing=filt,effects_under_speech=True,direct_listening=False,owner_full_review_required=False))

def render(plan,cues):
    movie=PoolMovie(plan);paths=[]
    for i,s in enumerate(plan['shots']):
        path=p.WORK/'shots'/f'{i:02d}-{s["id"]}.mp4';paths.append(path)
        if path.exists():continue
        p.status('rendering_underwater_scene',scene=s['id']);first=round(s['start']*FPS);last=round(s['end']*FPS);temp=path.with_suffix('.part.mp4')
        cmd=[p.FFMPEG,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(temp)]
        motion=[]
        with (p.WORK/f'scene-{i}.log').open('wb') as log:
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=p.FLAGS)
            try:
                for frame in range(first,last):
                    im,tr=movie.frame(frame/FPS,cues);proc.stdin.write(im.resize((540,960)).tobytes())
                    if tr:motion.append(dict(frame=frame,joints={k:v.tolist() for k,v in tr.items()}))
                proc.stdin.close()
                if proc.wait(timeout=30):raise RuntimeError('Scene encode failed')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        temp.replace(path);p.save(p.WORK/'shots'/f'{i:02d}-motion.json',motion)
    listing=p.WORK/'concat.txt';listing.write_text('\n'.join("file '"+str(path).replace('\\','/')+"'" for path in paths))
    p.run([p.FFMPEG,'-y','-v','error','-f','concat','-safe','0','-i',listing,'-c','copy',p.OUT/'visuals-silent.mp4'],'concat.log',40)
    temp=p.VIDEO.with_suffix('.part.mp4')
    p.run([p.FFMPEG,'-y','-v','error','-i',p.OUT/'visuals-silent.mp4','-i',p.OUT/'mix.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-t',plan['duration'],'-movflags','+faststart',temp],'mux.log',40)
    p.run([p.FFMPEG,'-v','error','-xerror','-i',temp,'-progress',p.WORK/'decode.txt','-f','null','-'],'decode.log',60)
    frames=[int(l.split('=')[1]) for l in (p.WORK/'decode.txt').read_text().splitlines() if l.startswith('frame=')]
    if not frames or frames[-1]!=round(plan['duration']*FPS):raise ValueError('Incomplete decode')
    temp.replace(p.VIDEO)

def prepare_review(plan):
    p.run([p.FFMPEG,'-y','-v','error','-i',p.VIDEO,'-vf','fps=1,scale=180:320,tile=7x6','-frames:v','1',p.REVIEW/'actual-encoded.jpg'],'review-sheet.log',40)
    # Consecutive encoded sequences for later bend/contact/effort/hand review.
    for shot in plan['shots']:
        if shot['id'] not in ('land','pool','drag','hand'):continue
        length=min(shot['end']-shot['start'],12)
        p.run([p.FFMPEG,'-y','-v','error','-ss',shot['start'],'-t',length,'-i',p.VIDEO,'-vf','fps=5,scale=128:228,tile=8x8','-frames:v','1',p.REVIEW/('encoded-motion-'+shot['id']+'.jpg')], 'motion-sheet-'+shot['id']+'.log',40)
    publish=p.OUT/'publish';publish.mkdir(exist_ok=True);delivery=publish/'cipher-underwater.mp4'
    # Same existing Meta-compatible delivery fix used for the published Iron Man.
    # Retain the review encode; only remux, never a second video/audio encode.
    p.run([p.FFMPEG,'-y','-v','error','-i',p.VIDEO,'-map','0:v','-map','0:a','-c','copy','-use_editlist','0','-movflags','+faststart',delivery],'delivery-remux.log',30)
    p.run([p.FFMPEG,'-v','error','-xerror','-i',delivery,'-f','null','-'],'delivery-decode.log',60)
    sha=hashlib.sha256(delivery.read_bytes()).hexdigest()
    p.save(p.OUT/'validation.json',dict(duration=plan['duration'],frames=round(plan['duration']*FPS),fps=FPS,width=540,height=960,full_decode='passed for review encode and delivery remux',owner_view_video=str(delivery),actual_encoded_review='pending',direct_listening=False,owner_final_review_required=False,approved=False,sha256=sha))
    prepare_upload_job(delivery,sha)

def prepare_upload_job(delivery,sha):
    if JOB.exists():raise RuntimeError('Revision upload job already exists; reconcile it instead of overwriting')
    p.run([p.PY,PROJECT/'automation/uploader/upload.py','prepare',delivery,'--out',JOB],'prepare-upload-v1.log',25)
    job=json.loads(JOB.read_text());meta=json.loads((ROOT/'story.json').read_text())['metadata'];job.update(meta);job.update(approved=False,owner_final_review_required=False,owner_final_approval=False,contains_synthetic_media=True,made_for_kids=False,paid_promotion=False,youtube_category_id='27');p.save(JOB,job)
    p.save(RUN/'review.json',dict(status='awaiting_actual_encoded_review',owner_final_review_required=False,owner_final_approval=False,video=str(delivery),review_encode=str(p.VIDEO),sha256=sha,metadata_prepared=True,upload_approved=False,limitations=['No agent direct listening','Original frontal 2.5D illustrative pool demonstration; not measured athletic performance','Inspect actual encoded motion, factual clarity, costume, captions and audio before autonomous approval and authorized release']))
    run_state('rendered',owner_review_status='not_required_release_authorized',video=str(delivery),review_encode=str(p.VIDEO),sha256=sha,upload_job=str(JOB))

def work():
    recorded=json.loads((p.WORK/'source.json').read_text())['sha256']
    current=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in ('scene.py','voice.py','worker.py','story.json'))).hexdigest()
    if current!=recorded:raise ValueError('Source changed since launch; retain checkpoints without reuse')
    run_state('rendering',worker_status=str(p.WORK/'status.json'))
    plan,cues=speech();sound(plan)
    if not p.VIDEO.exists():render(plan,cues)
    prepare_review(plan)
    p.status('underwater_rendered_awaiting_actual_encoded_review',owner_final_approval=False,upload_approved=False)
    p.notify('Underwater sprint rendered. Actual encoded review required before authorized upload; not published yet.')

def supervise():
    try:p.run([p.PY,'-u',ROOT/'worker.py','--work'],'worker.log',1800)
    except Exception as exc:
        p.status('underwater_generation_stopped_no_upload',error=str(exc));run_state('held',reason=str(exc))
        p.notify('Underwater generation stopped on a concrete issue. Sources/logs retained; no upload. No automatic reroll.')
    finally:(p.WORK/'active.lock').unlink(missing_ok=True)

def launch():
    if (p.WORK/'launch.json').exists():raise RuntimeError('Prior launch retained; inspect checkpoint instead of duplicating')
    for path in (p.PY,p.VOICEPY,PROJECT.parent/'clipflow/models/whisper-tiny/model.bin'):
        if not path.exists():raise FileNotFoundError(path)
    fd=os.open(p.WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
    p.save(p.WORK/'source.json',dict(sha256=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in ('scene.py','voice.py','worker.py','story.json'))).hexdigest()))
    p.status('launching_underwater_not_completed',owner_final_approval=False)
    try:
        with (p.WORK/'supervisor.log').open('ab') as log:
            child=subprocess.Popen([str(p.PY),'-u',str(ROOT/'worker.py'),'--supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        if child.poll() is not None:raise RuntimeError('Supervisor exited at launch')
        p.save(p.WORK/'launch.json',dict(pid=child.pid,time=time.time(),state='launched_not_completed'));print(json.dumps(dict(launched=True,pid=child.pid,status=str(p.WORK/'status.json'),owner_final_review_required=False,upload_launched=False)))
    except Exception:(p.WORK/'active.lock').unlink(missing_ok=True);raise

if __name__=='__main__':
    if '--launch' in sys.argv:launch()
    elif '--supervise' in sys.argv:supervise()
    elif '--check' in sys.argv:check_section(int(sys.argv[-1]))
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (p.WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
