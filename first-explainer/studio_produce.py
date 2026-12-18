"""Single bounded room/acting/audio revision using existing tools and renderer."""
from pathlib import Path
import os,sys,json,subprocess,time,traceback,math,re,difflib,shutil,importlib.util
import numpy as np
from PIL import Image
import produce as p
from studio_scene import StudioMovie

ROOT=Path(__file__).resolve().parent;WORK=ROOT/'work/studio-v5';OUT=ROOT.parent/'outputs/voice-note-studio-v5';REVIEW=ROOT/'review/studio-v5'
for folder in (WORK,OUT,REVIEW):folder.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.REVIEW=REVIEW;p.Movie=StudioMovie;p.VIDEO_NAME='cipher-voice-note-studio-v5.mp4'
os.environ.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
 CIPHER_WORK_DIR=str(WORK),CIPHER_OUTPUT_DIR=str(OUT),CIPHER_BLEND_NAME='cipher-voice-note-studio-v5.blend',
 CIPHER_STORY_FILE=str(ROOT/'story-studio-v5.json'),CIPHER_VISUAL_SOURCE=str(ROOT/'studio_scene.py'),
 CIPHER_REVIEW_LABEL='Room/stepping revision with continuous narration; actual final-edit and listening approval pending')

def speech_and_timing(story):
    if (WORK/'timing.json').exists():
        return json.loads((WORK/'timing.json').read_text()),json.loads((WORK/'captions.json').read_text())
    voice=OUT/'narration-continuous.wav'
    if not voice.exists():
        p.status('generating_one_continuous_voice_take')
        p.run([p.VOICEPY,'-u',ROOT/'continuous_voice.py'],'continuous-voice.log',900)
    p.status('measuring_continuous_speech_timing')
    p.run([p.FFMPEG,'-y','-v','error','-i',voice,'-ac','1','-ar','16000',WORK/'recognition.wav'],'recognition-convert.log',30)
    from faster_whisper import WhisperModel
    model=WhisperModel(str(p.CLIP/'models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,local_files_only=True)
    a,rate=p.wav_read(WORK/'recognition.wav')
    segments,_=model.transcribe(a,language='en',beam_size=3,word_timestamps=True,vad_filter=False,condition_on_previous_text=False)
    heard=[{'text':w.word.strip(),'start':w.start,'end':w.end,'probability':w.probability} for s in segments for w in (s.words or []) if w.end>w.start]
    if not heard:raise ValueError('No measured speech timestamps; continuous take retained for review')
    expected=[word for s in story['shots'] for word in s['text'].split()]
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    matcher=difflib.SequenceMatcher(None,list(map(norm,expected)),[norm(w['text']) for w in heard],autojunk=False)
    mapping={};corrections=[]
    for tag,a,b,c,d in matcher.get_opcodes():
        for j in range(a,b):
            mapping[j]=min(len(heard)-1,c+int((j-a)*(d-c)/max(1,b-a))) if d>c else min(c,len(heard)-1)
        if tag!='equal':corrections.append({'operation':tag,'script':' '.join(expected[a:b]),'recognition':' '.join(w['text'] for w in heard[c:d]),'timing_policy':'Measured phrase span, no fabricated word timestamps'})
    audio,rate=p.wav_read(voice);duration=math.ceil(len(audio)/rate*24)/24
    audio=np.pad(audio,(0,max(0,round(duration*rate)-len(audio))))
    p.wav_write(WORK/'narration.wav',audio,rate)
    offsets=[];cursor=0
    for s in story['shots']:offsets.append(cursor);cursor+=len(s['text'].split())
    starts=[0]+[heard[mapping[i]]['start'] for i in offsets[1:]]
    if any(b-a<.5 for a,b in zip(starts,starts[1:])):raise ValueError('Ambiguous shot boundary; voice and recognition retained, no repeated synthesis')
    ends=starts[1:]+[duration];shots=[];cues=[]
    for i,(s,offset) in enumerate(zip(story['shots'],offsets)):
        words=s['text'].split();speech_end=min(ends[i],heard[mapping[offset+len(words)-1]]['end'])
        shots.append(dict(s,start=starts[i],end=ends[i],speech_end=speech_end,pause=max(0,ends[i]-speech_end)))
        sentences=[];sentence=[]
        for j,word in enumerate(words):
            sentence.append(offset+j)
            if word.endswith(('.', '?', '!')):sentences.append(sentence);sentence=[]
        if sentence:sentences.append(sentence)
        for sentence in sentences:
            groups=1 if len(sentence)<=8 else math.ceil(len(sentence)/6)
            for group in np.array_split(sentence,groups):
                first,last=int(group[0]),int(group[-1]);start=max(starts[i],heard[mapping[first]]['start']);end=min(ends[i],heard[mapping[last]]['end'])
                if end>start:cues.append({'start':start,'end':end,'text':' '.join(expected[int(j)] for j in group),'timing':'Authored phrase over measured ASR span; corrections retained'})
    for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
    cues=[c for c in cues if c['end']>c['start']]
    result={'duration':duration,'shots':shots,'voice':'Chatterbox Turbo built-in voice; one continuous take at original generated speed',
       'time_stretching':False,'per_shot_synthesis':False,'words_per_minute':round(len(expected)/duration*60,1)}
    caps={'cues':cues,'raw_recognition':heard,'script_recognition_word_similarity':matcher.ratio(),'corrections':corrections,
       'review_flags':['Speech/script differences require listening review'] if corrections else [],'method':'One full-take ASR pass; authored phrase captions with retained measured spans'}
    p.save(WORK/'timing.json',result);p.save(WORK/'captions.json',caps)
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
    p.save(OUT/'speech-timing-review.json',caps)
    return result,caps

def alternate_voice(story):
    target=OUT/'voice-alternative-george.wav'
    if target.exists():return
    try:
        spec=importlib.util.spec_from_file_location('cached_neural_voice',p.CLIP/'backend/studio/neural_voice.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        voice=module.narrator();a,rate=voice.create(' '.join(s['text'] for s in story['shots']),voice='bm_george',speed=.96,lang='en-gb')
        p.wav_write(target,a,rate)
    except Exception as exc:
        p.save(OUT/'alternative-voice-unavailable.json',{'error':str(exc),'policy':'Optional cached comparison only; no retry or download'})

def work():
    story=json.loads((ROOT/'story-studio-v5.json').read_text());plan,captions=speech_and_timing(story)
    p.status('preparing_cached_alternate_voice');alternate_voice(story)
    movie=StudioMovie(plan);count=round(plan['duration']*24)
    for t in np.arange(count)/24:movie.pose(float(t))
    movie.phone_art.save(WORK/'phone-prop.png');movie.room.save(OUT/'room-background.png')
    p.save(WORK/'prop-motion.json',[{'frame':i+1,'world':movie.prop(i/24).tolist()} for i in range(count)])
    p.save(WORK/'foreground-depths.json',[{'frame':i+1,'parts':{'forearm_R_art':-.02 if movie.shot(i/24)[0]==2 else 0,
        'hand_R_art':-.02 if movie.shot(i/24)[0]==2 else 0}} for i in range(count)])
    p.save(OUT/'performance-keys.json',movie.performance.keys)
    p.status('mixing_continuous_narration')
    # Existing quiet score/mix function is reused; voice remains one untouched take.
    p.score(plan,quiet=True)
    p.run([p.FFMPEG,'-hide_banner','-i',OUT/'mix.wav','-af','ebur128=peak=true','-f','null','-'],'audio-meter.log',30)
    a,_=p.wav_read(OUT/'mix.wav');meter=(WORK/'audio-meter.log').read_text(errors='replace')
    lufs=re.findall(r'I:\s*(-?\d+\.\d+)\s*LUFS',meter);peak=re.findall(r'Peak:\s*(-?\d+\.\d+)\s*dBFS',meter)
    p.save(OUT/'audio-review.json',{'source':'One new continuous built-in-voice take, no time stretching or per-shot splices',
       'naturalness':'User listening approval required; current tools cannot hear audio','words_per_minute':plan['words_per_minute'],
       'integrated_lufs':float(lufs[-1]) if lufs else None,'true_peak_dbfs':float(peak[-1]) if peak else None,
       'clipped_pcm_samples':int((abs(a)>=.999).sum()),'comparison_voice':'voice-alternative-george.wav, if available'})
    p.render(plan,captions)
    p.status('building_editable_room_cut')
    p.run([p.BLENDER,'-b','--python-exit-code','1',p.PROJECT/'approved-v3/assets/cipher-rig.blend','--python',ROOT/'build_edit.py',
       '--python',ROOT/'add_performance_phone.py'],'blender-edit.log',180)
    if not (OUT/'cipher-voice-note-studio-v5.blend').exists():raise RuntimeError('Editable export missing')
    p.status('decoding_actual_review_frames');p.review_artifacts(plan)
    original=json.loads((ROOT/'story.json').read_text());p.save(OUT/'editorial-sources.json',{'sources':original['sources'],'notes':original['editorial_notes']})
    p.save(OUT/'technical-validation.json',{'duration':plan['duration'],'frames':count,'full_decode':'passed',
       'metadata':json.loads((WORK/'encoded-metadata.json').read_text()),'visual_changes':['Recording-room scene','Two deliberate steps','Closer motivated camera cuts'],
       'narration_changes':'One continuous take at generated speed; conversational wording; optional cached alternate voice',
       'actual_render_review':'pending','direct_listening':'unavailable; not claimed','creative_approval':False,'spend_inr':0,'publishing':False})
    p.status('rendered_awaiting_agent_review',duration=plan['duration'],frames=count,
       editable_project=str(OUT/'cipher-voice-note-studio-v5.blend'),caption_review_flags=captions['review_flags'])
    p.notify('Room/stepping revision rendered with continuous narration. Alternate voice and review frames saved. Actual edit and listening approval pending; see outputs/voice-note-studio-v5.')

def supervise():
    lock=WORK/'worker.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:p.status('starting');p.run([p.PYTHON,'-u',ROOT/'studio_produce.py','--work'],'worker.log',1500)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Room revision stopped: '+str(exc)[:150]+'. Existing cuts and completed work retained.')
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if (WORK/'worker.lock').exists():raise RuntimeError('Room worker exists; no duplicate launched')
        log=(WORK/'supervisor.log').open('ab')
        child=subprocess.Popen([str(p.PYTHON),'-u',str(ROOT/'studio_produce.py'),'--supervise'],cwd=ROOT,env=os.environ.copy(),stdin=subprocess.DEVNULL,
          stdout=log,stderr=subprocess.STDOUT,creationflags=p.FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
        p.save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
        print(json.dumps({'pid':child.pid,'status':str(WORK/'status.json'),'output':str(OUT)}))
    elif '--supervise' in sys.argv:supervise()
    elif '--work' in sys.argv:
        try:work()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
