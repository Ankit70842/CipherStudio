"""Create isolated silent scene checks, never daily runs or publication jobs."""
from pathlib import Path
import json,ast
ROOT=Path(__file__).resolve().parents[2]
def save(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2),encoding='utf-8')
for p in (ROOT/'automation/approved-topics').glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'))
for topic in ('spiderman-train-stop','earth-stop-spinning','napoleon-russia-1812','anglo-zanzibar-war-1896'):
 d=json.loads((ROOT/f'research/selected-four-scripts-2026-11-30/{topic}.json').read_text())
 dest=Path(__file__).parent/'proofs/v6'/topic
 beats=[{'id':f'beat-{i:02}','text':text} for i,text in enumerate(d['narration'])]
 save(dest/'story.json',{'topic_id':topic,'format':d['format'],'width':360 if d['format']=='short' else 640,'height':640 if d['format']=='short' else 360,'beats':beats})
 save(dest/'binding.json',{'production_dir':str(dest)})
 save(dest/'work/v1/timing.json',{'duration':len(beats),'shots':[dict(b,start=i,end=i+1) for i,b in enumerate(beats)]})
print('Four isolated proof configurations; no production launch')
