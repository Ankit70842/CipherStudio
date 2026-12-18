"""One bounded recovery of failed speech coverage; reuse the prepared visuals."""
import json,os,sys,time,hashlib,subprocess,math,traceback
from pathlib import Path
import numpy as np
import explainer_worker as p
from explainer_scene import ROOT,BEATS,FPS

p.WORK=ROOT/'work/full-v3';p.OUT=ROOT/'outputs/full-v3';p.REVIEW=ROOT/'review/full-v3'
p.VIDEO=p.OUT/'cipher-iron-man-review-v3.mp4'
for path in (p.WORK,p.OUT,p.REVIEW,p.WORK/'shots'):path.mkdir(parents=True,exist_ok=True)

def speech():
    if (p.WORK/'timing.json').exists():return json.loads((p.WORK/'timing.json').read_text()),json.loads((p.WORK/'captions.json').read_text())
    p.save(p.WORK/'voice-plan.json',[dict(id=n,text=s) for n,s in BEATS])
    p.status('recovering_checked_short_speech_sections',reason='Long take failed 0.55 script coverage; prior take retained')
    p.run([p.VOICEPY,'-u',ROOT/'recover_narration.py'],'speech-recovery.log',1050)
    chunks=[];shots=[];cues=[];reports=[];cursor=0;rate=None
    for i,(name,text) in enumerate(BEATS):
        path=p.OUT/'narration-beats'/f'{i:02d}.wav';a,sr=p.readwav(path)
        if rate is None:rate=sr
        if sr!=rate:raise ValueError('Speech rates differ')
        report=json.loads(path.with_suffix('.alignment.json').read_text())
        if not report['passed']:raise ValueError('Unverified speech section')
        # Only sub-frame silence padding; never time-stretch generated speech.
        length=math.ceil(len(a)/sr*FPS)/FPS;start=cursor;end=start+length
        a=np.pad(a,((0,max(0,round(length*sr)-len(a))),(0,0)));chunks.append(a)
        shots.append(dict(id=name,text=text,start=start,end=end));authored=text.split();words=report['words'];mapping=report['mapping']
        for j in range(0,len(authored),6):
            k=min(len(authored)-1,j+5);begin=start+words[mapping[str(j)]]['start'];finish=min(end,start+words[mapping[str(k)]]['end'])
            if finish>begin:cues.append(dict(start=begin,end=finish,text=' '.join(authored[j:k+1]),method='Short-section authored caption over measured ASR span'))
        cursor=end;reports.append(report)
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    plan=dict(duration=cursor,shots=shots,words_per_minute=sum(len(t.split()) for _,t in BEATS)/cursor*60,time_stretch=False)
    caps=dict(cues=cues,section_checks=reports,naturalness='Unassessed; same provisional voice, section joins require owner listening')
    p.writewav(p.OUT/'narration-source.wav',np.concatenate(chunks),rate)
    p.writewav(p.OUT/'opening-voice-preview.wav',chunks[0],rate)
    p.save(p.WORK/'timing.json',plan);p.save(p.WORK/'captions.json',caps);p.save(p.OUT/'speech-timing-review.json',caps)
    p.save(p.OUT/'voice-provenance.json',dict(method='Same built-in voice in eight individually checked sections; one attempt each',
        reason='One continuous full-script take failed coverage',prior_take_retained='../full-v1/narration-source.wav',
        time_stretch=False,cloning=False,naturalness='Prior criticism retained; not judged from ASR'))
    def stamp(t):
        n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
    (p.OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    return plan,caps

p.speech=speech

def work():
    try:
        p.work()
        # Correct the inherited one-take description for this repair.
        path=p.OUT/'validation.json';data=json.loads(path.read_text());data['narration']='Eight checked sections in same provisional built-in voice; joins and naturalness require listening';p.save(path,data)
    except Exception as exc:
        p.status('failed',error=str(exc));(p.WORK/'failure.txt').write_text(traceback.format_exc())
        p.notify('Iron Man narration repair stopped. Sections/logs retained; nothing uploaded.');raise
    finally:(p.WORK/'active.lock').unlink(missing_ok=True)

def supervise():
    try:p.run([p.PY,'-u',ROOT/'explainer_recovery.py','--work'],'worker.log',1500)
    except Exception as exc:
        current=json.loads((p.WORK/'status.json').read_text())
        if current['phase']!='failed':
            p.status('failed',error=str(exc));p.notify('Iron Man recovery stopped. Checkpoints retained; nothing uploaded.')
    finally:(p.WORK/'active.lock').unlink(missing_ok=True)

if __name__=='__main__':
    if '--work' in sys.argv:work()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:
        if p.VIDEO.exists():raise SystemExit('Existing repair draft retained')
        files=['explainer_scene.py','explainer_worker.py','explainer_recovery.py','recover_narration.py','check_speech_beat.py','story.json','stickman_sample_v3.py']
        digest=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in files)).hexdigest();marker=p.WORK/'source.json'
        if marker.exists() and json.loads(marker.read_text())['sha256']!=digest:raise RuntimeError('Changed recovery sources: retain checkpoints and use a new revision')
        p.save(marker,dict(sha256=digest));fd=os.open(p.WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
        p.status('launching_recovery_not_completed')
        try:
            with (p.WORK/'supervisor.log').open('ab') as log:
                child=subprocess.Popen([str(p.PY),'-u',str(ROOT/'explainer_recovery.py'),'--supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,
                    stdout=log,stderr=log,creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
            if child.poll() is not None:raise RuntimeError('Recovery supervisor exited at launch')
            p.save(p.WORK/'launch.json',dict(pid=child.pid,time=time.time(),state='launched_not_completed'))
            print(json.dumps(dict(launched=True,pid=child.pid,status=str(p.WORK/'status.json'))))
        except Exception:
            (p.WORK/'active.lock').unlink(missing_ok=True);raise
