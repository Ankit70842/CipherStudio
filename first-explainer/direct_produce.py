"""One bounded direct-v3 revision, reusing the existing production functions."""
from pathlib import Path
import os,json,sys,subprocess,time,math,shutil,traceback,re
import numpy as np
import produce as p
from visuals_direct import DirectMovie,check_and_preview

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work/direct-v3';OUT=ROOT.parent/'outputs/voice-note-direct-v3';REVIEW=ROOT/'review/direct-v3'
for folder in (WORK,OUT,REVIEW,WORK/'audio'):folder.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=DirectMovie;p.VIDEO_NAME='cipher-voice-note-direct-v3.mp4'
os.environ.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
 CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),CIPHER_BLEND_NAME='cipher-voice-note-direct-v3.blend',
 CIPHER_STORY_FILE=str(ROOT/'story-direct-v3.json'),CIPHER_VOICE_DIR=str(WORK/'audio'),CIPHER_VISUAL_SOURCE=str(ROOT/'visuals_direct.py'))

def timeline(story):
    if (WORK/'timing.json').exists():return json.loads((WORK/'timing.json').read_text())
    # Existing mechanism speech remains intact; only hook and payoff are new.
    for i in (1,2,3):
        dest=WORK/'audio'/f'beat-{i:02d}.wav'
        if not dest.exists():shutil.copy2(ROOT/'work/audio'/f'aligned-beat-{i:02d}.wav',dest)
    if not all((WORK/'audio'/f'beat-{i:02d}.wav').exists() for i in range(5)):
        p.status('generating_two_changed_narration_beats')
        p.run([p.VOICEPY,'-u',ROOT/'narrate.py'],'narration.log',900)
    cursor=.10;chunks=[];shots=[];rates=[]
    for i,shot in enumerate(story['shots']):
        source=WORK/'audio'/f'beat-{i:02d}.wav';a,rate=p.wav_read(source)
        active=np.flatnonzero(abs(a)>.006)
        if not len(active):raise ValueError('Empty speech beat '+str(i))
        a=a[max(0,int(active[0]) - round(.06*rate)):min(len(a),int(active[-1])+round(.08*rate))]
        trimmed=WORK/'audio'/f'trimmed-{i:02d}.wav';p.wav_write(trimmed,a,rate)
        words=len(shot['text'].split());wpm=words/(len(a)/rate)*60
        tempo=max(.85,min(1,185/wpm))
        dest=WORK/'audio'/f'aligned-beat-{i:02d}.wav'
        if tempo<.995:
            p.run([p.FFMPEG,'-y','-v','error','-i',trimmed,'-af',f'atempo={tempo:.6f}',dest],'pacing.log',30)
            a,rate=p.wav_read(dest)
        else:p.wav_write(dest,a,rate)
        if not chunks:chunks.append(np.zeros(round(cursor*rate),np.float32))
        speech=len(a)/rate
        shots.append(dict(shot,start=cursor,speech_end=cursor+speech,end=cursor+speech+shot['pause']))
        rates.append({'shot':shot['id'],'original_words_per_minute':round(wpm,1),
          'revised_words_per_minute':round(words/speech*60,1),'tempo':tempo,'pause_seconds':shot['pause']})
        chunks.extend([a,np.zeros(round(shot['pause']*rate),np.float32)]);cursor=shots[-1]['end']
    # User's newer direction prioritizes a complete, concise explanation over
    # idle padding. Keep the earlier target where speech naturally supports it.
    if not 16<=cursor<=40:raise ValueError(f'Actual speech is {cursor:.2f}s; retain it for editorial correction')
    duration=math.ceil(cursor*p.FPS)/p.FPS
    audio=np.concatenate(chunks);audio=np.pad(audio,(0,max(0,round(duration*rate)-len(audio))))
    p.wav_write(WORK/'narration.wav',audio,rate)
    result={'duration':duration,'shots':shots,'rate':rate,'voice':'Cached Chatterbox Turbo built-in synthetic voice, no cloning',
      'pacing':rates,'duration_policy':'No idle padding; latest user retention direction takes priority'}
    p.save(WORK/'timing.json',result);return result

def phrase_captions(timing):
    marker=WORK/'phrase-captions.json'
    if marker.exists():return json.loads(marker.read_text())
    result=p.captions(timing);cues=[]
    for transcript,shot in zip(result['transcripts'],timing['shots']):
        words=[w for w in transcript['words'] if w['end']>w['start']]
        if not words:
            cues.extend(c for c in result['cues'] if shot['start']<=c['start']<shot['end']);continue
        sentences=[];sentence=[]
        for word in words:
            sentence.append(word)
            if word['text'].endswith(('.', '?', '!')):sentences.append(sentence);sentence=[]
        if sentence:sentences.append(sentence)
        for sentence in sentences:
            count=1 if len(sentence)<=8 else math.ceil(len(sentence)/6)
            # Balance groups to prevent a final one-word flash.
            for indices in np.array_split(np.arange(len(sentence)),count):
                group=[sentence[int(i)] for i in indices]
                cues.append({'start':group[0]['start'],'end':group[-1]['end'],
                  'text':' '.join(w['text'] for w in group),'timing':'Measured ASR words, regrouped into balanced phrases'})
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    result['cues']=cues;p.save(marker,result)
    # Blender and review evidence consume the same corrected cues as the MP4.
    p.save(WORK/'captions.json',result)
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    return result

def audio_mix(timing):
    rate=24000;n=round(timing['duration']*rate);bed=np.zeros((n,2),np.float32)
    def note(at,freq,length,level):
        start=round(at*rate);count=min(n-start,round(length*rate))
        if count<=0:return
        t=np.arange(count)/rate;y=np.sin(2*np.pi*freq*t)*np.minimum(t/.008,1)*np.exp(-t*9)*level
        bed[start:start+count]+=y[:,None]
    for j,at in enumerate(np.arange(.2,timing['duration'],1.2)):note(at,[164.81,220,246.94,196][j%4],.4,.009)
    for at,f in [(.57,1000),(timing['shots'][3]['start']+.57,760),(timing['shots'][4]['start']+.48,1000)]:note(at,f,.09,.06)
    bed*=np.minimum((n-np.arange(n))/rate/.2,1)[:,None]
    p.wav_write(WORK/'sound-bed.wav',bed,rate)
    p.run([p.FFMPEG,'-y','-v','error','-i',WORK/'narration.wav','-i',WORK/'sound-bed.wav',
       '-filter_complex','[0:a]loudnorm=I=-16:TP=-2:LRA=9[v];[v][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
       '-map','[a]','-ar','48000','-ac','2',OUT/'mix.wav'],'mix.log',60)
    p.run([p.FFMPEG,'-hide_banner','-i',OUT/'mix.wav','-af','ebur128=peak=true','-f','null','-'],'audio-meter.log',30)
    report={'method':'Signal measurements and ASR alignment; not direct listening',
       'perceptual_voice_naturalness':'unassessed; tools cannot hear browser or local speaker output',
       'pacing':timing['pacing'],'speech_pauses_seconds':sum(s['pause'] for s in timing['shots']),
       'music_policy':'Reduced background bed; cues tied to play/record contact, no unrelated scene chimes',
       'loudness_meter_log':'../../first-explainer/work/direct-v3/audio-meter.log'}
    meter=(WORK/'audio-meter.log').read_text(errors='replace')
    integrated=re.findall(r'I:\s*(-?\d+\.\d+)\s*LUFS',meter)
    peaks=re.findall(r'Peak:\s*(-?\d+\.\d+)\s*dBFS',meter)
    if integrated:report['measured_integrated_lufs']=float(integrated[-1])
    if peaks:report['measured_true_peak_dbfs']=float(peaks[-1])
    for name,path in [('narration',WORK/'narration.wav'),('background_and_contact',WORK/'sound-bed.wav'),('mix',OUT/'mix.wav')]:
        a,rate=p.wav_read(path);peak=max(float(np.max(abs(a))),1e-9);rms=max(float(np.sqrt(np.mean(a*a))),1e-9)
        report[name]={'peak_dbfs':round(20*np.log10(peak),2),'rms_dbfs':round(20*np.log10(rms),2),
                      'clipped_pcm_samples':int((abs(a)>=.999).sum())}
    p.save(OUT/'audio-review.json',report)

def work():
    story=json.loads((ROOT/'story-direct-v3.json').read_text())
    timing=timeline(story);check_and_preview(timing,REVIEW)
    p.status('aligning_and_grouping_captions');caption_data=phrase_captions(timing)
    p.status('mixing_and_measuring_audio');audio_mix(timing)
    count=p.render(timing,caption_data)
    p.status('building_editable_project')
    p.run([p.BLENDER,'-b','--python-exit-code','1',ROOT.parent/'approved-v3/assets/cipher-rig.blend',
            '--python',ROOT/'build_edit.py'],'blender-edit.log',180)
    if not (OUT/'cipher-voice-note-direct-v3.blend').exists():raise RuntimeError('Editable project export missing')
    p.status('decoding_review_material');p.review_artifacts(timing)
    original=json.loads((ROOT/'story.json').read_text())
    p.save(OUT/'editorial-sources.json',{'sources':original['sources'],'notes':original['editorial_notes'],
       'rights':original['rights'],'creator_inspiration':'../../first-explainer/reference-observations.json'})
    p.save(OUT/'technical-validation.json',{'duration':timing['duration'],'frames':count,'decoded_without_errors':True,
       'metadata':json.loads((WORK/'encoded-metadata.json').read_text()),'caption_review_flags':caption_data['review_flags'],
       'actual_render_visual_review':'pending','direct_listening':'unavailable with current tools; not claimed',
       'audio_signal_review':'audio-review.json','creative_approval':False,'public_posting':False,'spend_inr':0})
    p.status('rendered_awaiting_agent_review',duration=timing['duration'],frames=count,
       editable_project=str(OUT/'cipher-voice-note-direct-v3.blend'),caption_review_flags=caption_data['review_flags'])
    p.notify('Direct five-shot explainer rendered. Review frames, audio measurements and editable project saved. Actual edit/voice approval remains pending; see outputs/voice-note-direct-v3.')

def supervise():
    lock=WORK/'worker.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        p.status('starting');p.run([p.PYTHON,'-u',ROOT/'direct_produce.py','--work'],'worker.log',1500)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Direct edit stopped: '+str(exc)[:150]+'. Completed stages and prior cuts retained.')
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if (WORK/'worker.lock').exists():raise RuntimeError('Existing direct-v3 worker; no duplicate launched')
        log=(WORK/'supervisor.log').open('ab')
        child=subprocess.Popen([str(p.PYTHON),'-u',str(ROOT/'direct_produce.py'),'--supervise'],cwd=ROOT,
          env=os.environ.copy(),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
          creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        p.save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':child.pid,'status':str(WORK/'status.json'),'output':str(OUT)}))
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
