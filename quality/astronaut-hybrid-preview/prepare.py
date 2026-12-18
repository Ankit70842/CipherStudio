"""Check one retained excerpt and derive cue timing; no TTS or rendering."""
from pathlib import Path
import json,subprocess,math,wave,re,difflib,sys
import numpy as np
import imageio_ffmpeg
from faster_whisper import WhisperModel
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'outputs/quality-astronaut-hybrid-preview';WORK=OUT/'work'
ff=imageio_ffmpeg.get_ffmpeg_exe();flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
raw=OUT/'approved-excerpt-source.wav';rec=WORK/'excerpt-16k.wav'
subprocess.run([ff,'-y','-v','error','-i',str(raw),'-ar','16000','-ac','1',str(rec)],check=True,timeout=20,creationflags=flags)
model=WhisperModel(str(ROOT.parent/'clipflow/models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
with wave.open(str(rec),'rb') as w:
    recognition=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.float32)/32768
segments,_=model.transcribe(recognition,language='en',word_timestamps=True,beam_size=3,vad_filter=False,condition_on_previous_text=False)
words=[{'text':w.word.strip(),'start':float(w.start),'end':float(w.end)} for s in segments for w in (s.words or [])]
text=json.loads((OUT/'voice-provenance.json').read_text())['text'];norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
expected=[norm(w) for w in text.split()];heard=[norm(w['text']) for w in words]
ratio=difflib.SequenceMatcher(None,expected,heard,autojunk=False).ratio()
passed=ratio>=.88 and all(w in heard for w in ('ball','forward','drift','backward'))
review={'text':text,'words':words,'similarity':ratio,'coverage_passed':passed,'direct_listening':False,'naturalness':'unassessed; same existing narrator and settings'}
(OUT/'speech-review.json').write_text(json.dumps(review,indent=2))
if not passed:raise ValueError('Retained excerpt coverage uncertain; no blind reroll')
offset=.45;release=max(1.15,min(2.3,offset+next(w['start'] for w in words if norm(w['text'])=='forward')))
last=words[-1]['end']+offset
if last>6.8:raise ValueError('Excerpt exceeds bounded preview; source retained')
captions=[{'start':offset+words[0]['start'],'end':offset+next(w['end'] for w in words if norm(w['text'])=='forward'),'text':'The ball flies forward...'},
          {'start':offset+next(w['start'] for w in words if norm(w['text'])=='and'),'end':last,'text':'and you drift backward.'}]
timing={'duration':7,'audio_offset':offset,'release_time':release,'captions':captions,'excerpt_end':last}
(OUT/'timing.json').write_text(json.dumps(timing,indent=2))
subprocess.run([ff,'-y','-v','error','-i',str(raw),'-af','highpass=f=65,loudnorm=I=-16:TP=-2:LRA=9,adelay=450|450,apad=whole_dur=7','-t','7','-ar','48000','-ac','2',str(OUT/'preview-narration.wav')],check=True,timeout=35,creationflags=flags)
with wave.open(str(OUT/'preview-narration.wav'),'rb') as w:
    a=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(float)/32768
    peak=float(np.max(np.abs(a)));clipped=int(np.count_nonzero(np.abs(a)>=1))
if not np.isfinite(a).all() or clipped or peak==0:raise ValueError('Invalid preview audio')
(OUT/'audio-review.json').write_text(json.dumps({'finite':True,'peak_dbfs':20*math.log10(peak),'clipped_samples':clipped,'duration':7,'target_lufs_heuristic':-16,'direct_listening':False,'sfx':'none; external space scene'},indent=2))
sys.path.insert(0,str(Path(__file__).resolve().parent));import motion
rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
(OUT/'motion-samples.json').write_text(json.dumps(motion.snapshot(rig,release),indent=2))
print(json.dumps({'coverage_passed':passed,'release_time':release,'excerpt_end':last}))
