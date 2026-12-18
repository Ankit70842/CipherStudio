"""Reuse rendered frames; two narration/caption fixes only. Never grants release."""
import json,sys,os,hashlib,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path('long-form/ghost-army').resolve()));import support as p
oldwork=p.WORK;p.WORK=p.ROOT/'work/v2';p.WORK.mkdir(exist_ok=True);out=p.ROOT/'outputs/v2';plan=json.loads((oldwork/'timing.json').read_text());cues=json.loads((out/'captions.json').read_text());dest=p.WORK/'captioned';dest.mkdir(exist_ok=True);font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',32);total=round(plan['duration']*24)
if not p.VIDEO.exists():raise RuntimeError('Wait for completed original producer; no overlap')
for i in range(total):
 name=f'frame-{i+1:04}.png';target=dest/name;t=i/24
 if target.exists():continue
 changed=any(plan['shots'][j]['start']<=t<plan['shots'][j]['end'] for j in (22,25))
 if not changed:
  os.link(oldwork/'captioned'/name,target);continue
 with Image.open(oldwork/name) as raw:im=raw.convert('RGB')
 d=ImageDraw.Draw(im);cue=next((x for x in cues if x['start']<=t<=x['end']),None)
 if cue:
  words=cue['text'].split();lines=[' '.join(words)]
  if d.textlength(lines[0],font=font)>1160:
   mid=(len(words)+1)//2;lines=[' '.join(words[:mid]),' '.join(words[mid:])]
  assert all(d.textlength(x,font=font)<=1160 for x in lines);y=620 if len(lines)>1 else 650;width=max(d.textlength(x,font=font) for x in lines)
  d.rounded_rectangle((640-width/2-15,y-9,640+width/2+15,y+len(lines)*38+7),radius=14,fill='#0b202c')
  for j,line in enumerate(lines):d.text((640-d.textlength(line,font=font)/2,y+j*38),line,font=font,fill='#f0f5e9')
 im.save(target)
video=out/'cipher-ghost-army-review-v2.mp4';partial=video.with_suffix('.part.mp4')
if not video.exists():
 p.run([p.FFMPEG,'-y','-v','error','-framerate',24,'-i',dest/'frame-%04d.png','-i',out/'mix.wav','-frames:v',total,'-map','0:v','-map','1:a','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-t',plan['duration'],'-movflags','+faststart',partial],'encode.log',360)
 p.run([p.FFMPEG,'-v','error','-xerror','-i',partial,'-progress',p.WORK/'decode.txt','-f','null','-'],'decode.log',180)
 counts=[int(x.split('=')[1]) for x in (p.WORK/'decode.txt').read_text().splitlines() if x.startswith('frame=')];assert counts[-1]==total;partial.replace(video)
publish=out/'publish';publish.mkdir(exist_ok=True);delivery=publish/'cipher-ghost-army.mp4'
p.run([p.FFMPEG,'-y','-v','error','-i',video,'-map','0:v','-map','0:a','-c','copy','-use_editlist','0','-movflags','+faststart',delivery],'delivery.log',30)
assert delivery.stat().st_size<=128*1024*1024
p.save(out/'encoding-review.json',{'frames':total,'full_decode':True,'duration':plan['duration'],'sha256':hashlib.sha256(delivery.read_bytes()).hexdigest(),'bytes':delivery.stat().st_size,'source_frames_reused':True,'unchanged_28_captioned_sections_hardlinked':True,'actual_encoded_review_pending':True})
print('Repaired encode ready for actual review',flush=True)
