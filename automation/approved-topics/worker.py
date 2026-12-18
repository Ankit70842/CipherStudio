"""Guarded local production worker. INR0; prepares a manifest but never uploads."""
import os,sys,json,math,re,difflib,subprocess,time,hashlib,traceback,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import support as p
from speech_tokens import join_exact_compounds,critical_numbers_present
ROOT=p.ROOT;PROJECT=p.PROJECT;RUN=p.RUN
JOB=RUN/'upload-job.json';FPS=24
BEATS=[(beat['id'],beat['text']) for beat in json.loads((ROOT/'story.json').read_text())['beats']]

def run_state(state,**extra):
    d=json.loads((RUN/'run.json').read_text());d.update(state=state,updated_at=time.time(),**extra);p.save(RUN/'run.json',d)

def fingerprint():
    files=['story.json','binding.json','worker.py','voice.py','support.py','helpers.py','speech_tokens.py','scene.py','actor.py','actor_motion.py','props.py','motion_models.py','thumbnail.py']
    return hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in files)).hexdigest()

def render(plan,cues):
    p.status('rendering_topic_scene')
    blender=PROJECT.parent/'clipflow/.tools/blender-4.5.9-windows-x64/blender.exe'
    p.run([blender,'--background','--factory-startup','--threads','4','--python-exit-code','1','--python',ROOT/'scene.py'],'blender.log',3600)
    frames=round(plan['duration']*FPS);dest=p.WORK/'captioned';dest.mkdir(exist_ok=True)
    w=plan.get('width',1280);h=plan.get('height',720)
    fontsize=max(24,int(32*w/720))
    font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',fontsize)
    pill_pad=max(10,int(15*w/720));line_h=max(30,int(38*w/720));y1=h-max(70,int(70*w/720));y2=h-max(108,int(108*w/720))
    max_w=w-70
    for i in range(frames):
        im=Image.open(p.WORK/f'frame-{i+1:04d}.png').convert('RGB');d=ImageDraw.Draw(im);t=i/FPS
        shot=next(x for x in plan['shots'] if x['start']<=t<x['end'])
        cue=next((x for x in cues if x['start']<=t<=x['end']),None)
        if cue:
            words=cue['text'].split();lines=[' '.join(words)]
            if d.textlength(lines[0],font=font)>max_w:
                mid=(len(words)+1)//2;lines=[' '.join(words[:mid]),' '.join(words[mid:])]
            if any(d.textlength(x,font=font)>max_w for x in lines):raise ValueError('Caption exceeds safe width')
            if len(lines)==2:
                y=y2
            else:
                y=y1
            width=max(d.textlength(x,font=font) for x in lines)
            d.rounded_rectangle((w/2-width/2-pill_pad,y-9,w/2+width/2+pill_pad,y+len(lines)*line_h+7),radius=14,fill='#0b202c')
            for j,line in enumerate(lines):d.text((w/2-d.textlength(line,font=font)/2,y+j*line_h),line,font=font,fill='#f0f5e9')
        im.save(dest/f'frame-{i+1:04d}.png')
    partial=p.VIDEO.with_suffix('.part.mp4')
    p.run([p.FFMPEG,'-y','-v','error','-framerate',FPS,'-i',dest/'frame-%04d.png','-i',p.OUT/'mix.wav','-frames:v',frames,'-map','0:v','-map','1:a','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-t',plan['duration'],'-movflags','+faststart',partial],'encode.log',360)
    p.run([p.FFMPEG,'-v','error','-xerror','-i',partial,'-progress',p.WORK/'decode.txt','-f','null','-'],'decode.log',180)
    counts=[int(x.split('=')[1]) for x in (p.WORK/'decode.txt').read_text().splitlines() if x.startswith('frame=')]
    if not counts or counts[-1]!=frames:raise ValueError('Incomplete encoded decode')
    partial.replace(p.VIDEO)

def review_bundle(plan):
    p.run([p.FFMPEG,'-y','-v','error','-i',p.VIDEO,'-vf','fps=1/5,scale=256:144,tile=5x10','-frames:v','1',p.REVIEW/'encoded-overview.jpg'],'sheet.log',40)
    for shot in plan['shots']:
        p.run([p.FFMPEG,'-y','-v','error','-ss',shot['start'],'-t',shot['end']-shot['start'],'-i',p.VIDEO,'-vf','fps=2,scale=256:144,tile=5x5','-frames:v','1',p.REVIEW/('motion-'+shot['id']+'.jpg')],'motion-'+shot['id']+'.log',40)
    publish=p.OUT/'publish';publish.mkdir(exist_ok=True);delivery=publish/'cipher-video.mp4'
    p.run([p.FFMPEG,'-y','-v','error','-i',p.VIDEO,'-map','0:v','-map','0:a','-c','copy','-use_editlist','0','-movflags','+faststart',delivery],'delivery.log',30)
    sha=hashlib.sha256(delivery.read_bytes()).hexdigest()
    story=json.loads((ROOT/'story.json').read_text());binding=json.loads((ROOT/'binding.json').read_text())
    chapters_data=[]
    chapters=story.get('chapters',[])
    format_type=story.get('format','longform')
    if format_type=='longform' and len(chapters)>=3:
        for ch in chapters:
            first_id=ch['id']+'-00'
            first_beat=next((b for b in story['beats'] if b['id']==first_id),None)
            if not first_beat:continue
            shot=next((s for s in plan['shots'] if s['id']==first_beat['id']),None)
            if not shot:continue
            start_sec=math.floor(shot['start'])
            mm=start_sec//60;ss=start_sec%60
            title=binding.get('chapter_titles',{}).get(ch['id'],ch['id'].capitalize())
            chapters_data.append(dict(start=f'{mm:02d}:{ss:02d}',title=title))
        starts=[int(c['start'][:2])*60+int(c['start'][3:]) for c in chapters_data]
        if starts and starts[0]!=0:raise ValueError('First chapter must start at 00:00')
        if any(starts[i]>=starts[i+1] for i in range(len(starts)-1)):raise ValueError('Chapter starts not strictly increasing')
        for i,s in enumerate(starts):
            end=starts[i+1] if i+1<len(starts) else math.floor(plan['duration'])
            if end-s<10:raise ValueError(f'Chapter {i} duration {end-s}s <10s')
    p.save(p.OUT/'youtube-chapters.json',chapters_data)
    chapter_block=''
    if chapters_data:
        chapter_block='\n\nChapters:\n'+'\n'.join(f"{c['start']} {c['title']}" for c in chapters_data)
    if not JOB.exists():
        p.run([p.PY,PROJECT/'automation/uploader/upload.py','prepare',delivery,'--out',JOB],'prepare-job.log',30)
        job=json.loads(JOB.read_text())
        metadata=story.get('metadata',{})
        desc=metadata.get('youtube_description','')+chapter_block
        job.update(metadata);job.update(approved=False,owner_final_review_required=False,owner_final_approval=False,contains_synthetic_media=True,made_for_kids=False,paid_promotion=False,youtube_category_id='27',youtube_description=desc)
        p.save(JOB,job)
    p.save(RUN/'review.json',{'status':'awaiting_actual_encoded_review','owner_final_review_required':False,'video':str(delivery),'sha256':sha,'metadata_prepared':True,'upload_approved':False,'direct_listening':False,'review_folder':str(p.REVIEW),'limits':story.get('factual_boundaries',[])})
    run_state('rendered',video=str(delivery),sha256=sha,upload_job=str(JOB),review_encode=str(p.VIDEO))

def work():
    if fingerprint()!=json.loads((p.WORK/'source.json').read_text())['sha256']:raise ValueError('Sources changed after launch')
    run_state('rendering');plan,cues=speech();sound(plan)
    if not p.VIDEO.exists():render(plan,cues)
    review_bundle(plan);p.status('rendered_awaiting_actual_encoded_review',upload_approved=False)
    p.notify('Topic rendered. Encoded review required before release; no upload yet.')

def supervise():
    try:p.run([p.PY,'-B','-u',ROOT/'worker.py','--work'],'worker.log',6000)
    except Exception as exc:
        p.status('held',error=str(exc));run_state('held',reason=str(exc));p.notify('Generation held on a concrete issue; sources and takes retained. No upload.')
    finally:(p.WORK/'active.lock').unlink(missing_ok=True)

def launch():
    sys.path.insert(0,str(PROJECT/'automation/daily'))
    from local_runner import decision,read,history
    from idle_gate import check
    from datetime import datetime,timezone,timedelta
    state=read(RUN/'run.json');settings=read(PROJECT/'automation/daily/settings.json')
    count=len(list(RUN.parent.glob('0[1-4]/run.json')))
    if decision(datetime.now(timezone(timedelta(hours=5,minutes=30))),check(),settings,state,last_publications=history(),started_count=count)!='generate':raise RuntimeError('Launch date/idle/AC/cap/approval gate held')
    sys.path.insert(0,str(PROJECT/'automation/approved-topics'))
    from contract import validate_production
    validate_production(ROOT,state)
    if any(read(other).get('state') in ('rendering','dispatching_generation') for other in (PROJECT/'automation/daily/runs').glob('*/*/run.json') if other!=RUN/'run.json'):raise RuntimeError('Another production is active')
    if (p.WORK/'launch.json').exists():raise RuntimeError('Existing launch; no duplicate')
    fd=os.open(p.WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
    p.save(p.WORK/'source.json',{'sha256':fingerprint()});p.status('launching_not_completed')
    with (p.WORK/'supervisor.log').open('ab') as log:
        child=subprocess.Popen([str(p.PY),'-B','-u',str(ROOT/'worker.py'),'--supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
    if child.poll() is not None:raise RuntimeError('Supervisor exited at launch')
    p.save(p.WORK/'launch.json',{'pid':child.pid,'time':time.time()});run_state('rendering',worker_pid=child.pid);print(json.dumps({'launched':True,'pid':child.pid,'upload_launched':False}))

def check_section(i):
    from faster_whisper import WhisperModel
    path=p.OUT/'narration-beats'/f'{i:02d}.wav'
    rec=path.with_suffix('.16k.wav');p.run([p.FFMPEG,'-y','-v','error','-i',path,'-ar','16000','-ac','1',rec],f'check-{i}.log',20)
    a,sr=p.readwav(rec)
    model=WhisperModel(str(PROJECT.parent/'clipflow/models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
    segments,_=model.transcribe(a[:,0],language='en',word_timestamps=True,beam_size=3,vad_filter=False,condition_on_previous_text=False)
    words=[dict(text=w.word.strip(),start=w.start,end=w.end) for s in segments for w in (s.words or []) if w.end>w.start]
    raw_words=words;words,token_merges=join_exact_compounds(words,BEATS[i][1])
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    left=[norm(w) for w in BEATS[i][1].split()];right=[norm(w['text']) for w in words]
    matcher=difflib.SequenceMatcher(None,left,right,autojunk=False);ending=set(left[-2:]).issubset(set(right[-5:]))
    critical_numbers=critical_numbers_present(words,BEATS[i][1])
    critical_names={name:name in right for name in ('napoleon','moscow','khalid','hamoud','zanzibar','hamad','alexander','borodino','smolensk') if name in left}
    passed=bool(words) and matcher.ratio()>=.78 and ending and all(critical_numbers.values()) and all(critical_names.values())
    mapping={};differences=[]
    for tag,a0,b,c,d in matcher.get_opcodes():
        if tag!='equal':differences.append(dict(operation=tag,script=' '.join(BEATS[i][1].split()[a0:b]),recognition=' '.join(w['text'] for w in words[c:d])))
        for k in range(a0,b):mapping[k]=min(len(words)-1,c+int((k-a0)*(d-c)/max(1,b-a0))) if d>c else min(c,len(words)-1)
    p.save(path.with_suffix('.alignment.json'),dict(passed=passed,similarity=matcher.ratio(),ending_present=ending,critical_numbers=critical_numbers,critical_names=critical_names,words=words,raw_words=raw_words,exact_compound_merges=token_merges,mapping=mapping,differences=differences,direct_listening=False))
    if not passed:raise ValueError('Speech coverage uncertain; retain take and stop without rerolls')

def speech():
    story=json.loads((ROOT/'story.json').read_text());binding=json.loads((ROOT/'binding.json').read_text())
    BEATS=[(beat['id'],beat['text']) for beat in story['beats']]
    if (p.WORK/'timing.json').exists():return json.loads((p.WORK/'timing.json').read_text()),json.loads((p.WORK/'captions.json').read_text())
    p.status('generating_checked_topic_narration')
    p.run([p.VOICEPY,'-u',ROOT/'voice.py'],'voice.log',2600)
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
    plan=dict(duration=cursor,shots=shots,time_stretch=False,width=story.get('width',1280),height=story.get('height',720))
    p.writewav(p.OUT/'narration-source.wav',np.concatenate(chunks),sr)
    p.writewav(p.OUT/'opening-voice-preview.wav',chunks[0],sr)
    p.save(p.WORK/'timing.json',plan);p.save(p.WORK/'captions.json',cues);p.save(p.OUT/'speech-review.json',reports)
    def stamp(t):
        n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
    (p.OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    p.save(p.OUT/'voice-provenance.json',dict(engine='Cached Chatterbox Turbo built-in',settings=dict(seed=binding.get('seed',2712),temperature=.85,top_p=.95,repetition_penalty=1.1),one_attempt_per_section=True,cloning=False,tempo_factor=1,owner_reference='outputs/quality-fitness-preview-2026-11-28/owner-approval.json',naturalness='Owner accepted short preview direction; this new full narration still needs listening. Original section takes preserved.'))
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
    speech,sr=p.readwav(target)
    p.writewav(p.OUT/'narration.wav',speech,sr)
    p.run([p.FFMPEG,'-y','-v','error','-i',target,'-af','alimiter=limit=0.95:level=false','-ar','48000',p.OUT/'mix.wav'],'mix.log',40)
    mix,_=p.readwav(p.OUT/'mix.wav')
    if not np.isfinite(mix).all() or abs(mix).max()>=.999:raise ValueError('Invalid/clipped audio')
    p.save(p.OUT/'audio-review.json',dict(peak_dbfs=20*math.log10(max(1e-10,float(abs(mix).max()))),clipped_samples=0,processing=filt,effects_under_speech=False,direct_listening=False,owner_full_review_required=False))

if __name__=='__main__':
    if '--launch' in sys.argv:launch()
    elif '--supervise' in sys.argv:supervise()
    elif '--check' in sys.argv:check_section(int(sys.argv[-1]))
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (p.WORK/'failure.txt').write_text(traceback.format_exc());raise
