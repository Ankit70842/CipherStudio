import sys,json,subprocess,re,difflib,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path('long-form/ghost-army').resolve()));import support as p
from speech_tokens import join_exact_compounds
q=p.PROJECT/'quality/ghost-army-speech-repair';dest=p.ROOT/'outputs/v2';dest.mkdir(exist_ok=True)
repairs=json.loads((q/'recognition.json').read_text());story=json.loads((p.ROOT/'story.json').read_text());plan=json.loads((p.WORK/'timing.json').read_text());cues=json.loads((p.WORK/'captions.json').read_text());mix,sr=p.readwav(p.OUT/'mix.wav');before=mix.copy();reports=[]
for repair in repairs:
 i=repair['index'];shot=plan['shots'][i];text=story['beats'][i]['text'];words,audit=join_exact_compounds(repair['words'],text)
 # Only exact same-value aliases for observed ordinal/numeric spellings.
 for w in words:
  if i==22 and w['text'].lower()=='9th':w['text']='Ninth'
  if i==25 and w['text']=='20':w['text']='twenty'
 heard=' '.join(w['text'] for w in words)
 if i==22:assert 'ninth army' in heard.lower()
 if i==25:assert 'stayed secret' in heard.lower()
 norm=lambda s:re.sub('[^a-z0-9]','',s.lower());left=[norm(w) for w in text.split()];right=[norm(w['text']) for w in words];matcher=difflib.SequenceMatcher(None,left,right,autojunk=False)
 assert matcher.ratio()>=.9
 mapping={}
 for tag,a,b,c,d in matcher.get_opcodes():
  for k in range(a,b):mapping[k]=min(len(words)-1,c+int((k-a)*(d-c)/max(1,b-a))) if d>c else min(c,len(words)-1)
 raw,rate=p.readwav(q/f'{i:02}.wav');begin=repair['trim_begin_samples'];finish=repair['trim_end_samples'];target=round((shot['end']-shot['start'])*rate)
 if finish-begin>target:
  # Only remove trailing silence; never cut detected speech.
  assert finish-begin-target<=round(.06*rate)
  assert np.max(abs(raw[begin+target:finish]))<.006
  finish=begin+target
 chunk=np.pad(raw[begin:finish],((0,max(0,target-(finish-begin))),(0,0)));p.writewav(q/f'{i:02}.fit.wav',chunk,rate)
 filt=json.loads((p.OUT/'audio-review.json').read_text())['processing'];normalized=q/f'{i:02}.normalized.wav'
 subprocess.run([p.FFMPEG,'-y','-v','error','-i',str(q/f'{i:02}.fit.wav'),'-af',filt,'-ar',str(sr),'-ac','2',str(normalized)],check=True,timeout=25,creationflags=p.FLAGS)
 a,_=p.readwav(normalized);lo=round(shot['start']*sr);hi=round(shot['end']*sr);assert abs(len(a)-(hi-lo))<=1
 if len(a)<hi-lo:a=np.pad(a,((0,hi-lo-len(a)),(0,0)))
 mix[lo:hi]=a[:hi-lo];groups=[];sentence=[];authored=text.split()
 for k,w in enumerate(authored):
  sentence.append(k)
  if re.search(r'[.!?]$',w) or k==len(authored)-1:
   count=int(np.ceil(len(sentence)/6));sizes=[len(sentence)//count+(j<len(sentence)%count) for j in range(count)];off=0
   for size in sizes:groups.append(sentence[off:off+size]);off+=size
   sentence=[]
 cues=[c for c in cues if not shot['start']<=c['start']<shot['end']]
 for group in groups:
  cues.append(dict(start=max(shot['start'],shot['start']+words[mapping[group[0]]]['start']-begin/rate),end=min(shot['end'],shot['start']+words[mapping[group[-1]]]['end']-begin/rate),text=' '.join(authored[k] for k in group)))
 reports.append({'index':i,'recognition':heard,'similarity':matcher.ratio(),'one_repair_take':True,'unchanged_words':True,'exact_same_value_aliases_only':True,'trimmed_or_silence_padded_to_existing_slot':True,'residual':'ASR deceptions/disruptions ambiguity remains' if i==25 else None})
cues.sort(key=lambda c:c['start'])
for a,b in zip(cues,cues[1:]):a['end']=min(a['end'],b['start'])
assert all(c['end']>c['start'] for c in cues)
mask=np.ones(len(mix),bool)
for i in (22,25):s=plan['shots'][i];mask[round(s['start']*sr):round(s['end']*sr)]=False
assert np.array_equal(mix[mask],before[mask]);assert abs(mix).max()<.999
# Preserve exact PCM outside the repairs (avoid float-to-PCM double attenuation).
import wave
with wave.open(str(dest/'mix.wav'),'wb') as w:
 w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes((np.clip(mix,-1,1)*32768).astype('<i2').tobytes())
(dest/'captions.json').write_text(json.dumps(cues,indent=2));
def stamp(t):
 n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
(dest/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
q.joinpath('repair-review.json').write_text(json.dumps({'sections':reports,'other_28_audio_sections_sample_exact':True,'direct_listening':False,'peak_dbfs':float(20*np.log10(abs(mix).max())),'clipped_samples':0,'no_new_3d_render':True},indent=2));print(json.dumps(reports))
