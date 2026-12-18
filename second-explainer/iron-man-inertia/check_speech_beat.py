"""Check one recovered speech section before allowing the next generation."""
from pathlib import Path
import json,sys,wave,re,difflib,subprocess
import imageio_ffmpeg
import numpy as np
from faster_whisper import WhisperModel
from explainer_scene import ROOT,PROJECT,BEATS

path=Path(sys.argv[1]);index=int(sys.argv[2])
with wave.open(str(path),'rb') as w:
    rate=w.getframerate();a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768
if rate!=24000:raise ValueError('Unexpected narrator rate')
model=WhisperModel(str(PROJECT.parent/'clipflow/models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
# Cached PyAV lacks the metadata_errors option used by this Whisper version.
# Use the existing FFmpeg resampler; leave ClipFlow's packages untouched.
recognition=path.with_suffix('.16k.wav')
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','error','-i',str(path),'-ac','1','-ar','16000',str(recognition)],
               check=True,capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
with wave.open(str(recognition),'rb') as w:
    speech=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768
segments,_=model.transcribe(speech,language='en',beam_size=3,word_timestamps=True,vad_filter=False,condition_on_previous_text=False)
words=[dict(text=w.word.strip(),start=w.start,end=w.end) for s in segments for w in (s.words or []) if w.end>w.start]
expected=BEATS[index][1];recognized=' '.join(w['text'] for w in words)
norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
left=[norm(w) for w in expected.split()];right=[norm(w['text']) for w in words]
matcher=difflib.SequenceMatcher(None,left,right,autojunk=False)
ending=set(left[-2:]).issubset(set(right[-5:]))
passed=matcher.ratio()>=.78 and ending
mapping={}
for tag,a,b,c,d in matcher.get_opcodes():
    for j in range(a,b):mapping[j]=min(len(words)-1,c+int((j-a)*(d-c)/max(1,b-a))) if d>c else min(c,len(words)-1)
report=dict(index=index,expected=expected,recognized=recognized,similarity=matcher.ratio(),ending_present=ending,
            passed=passed,words=words,mapping=mapping,naturalness='Not assessed; ASR coverage check only')
path.with_suffix('.alignment.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:report[k] for k in ['index','recognized','similarity','ending_present','passed']}))
if not passed:raise SystemExit('Section coverage uncertain; stopped without blind retries')
