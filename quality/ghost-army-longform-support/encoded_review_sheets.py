"""Bounded encoded frame review sheets, sampled coverage is explicit."""
import sys,json,subprocess,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path('long-form/ghost-army').resolve()));import support as p
video=p.ROOT/'outputs/v2/publish/cipher-ghost-army.mp4';out=p.ROOT/'review/v2';out.mkdir(exist_ok=True);samples=out/'samples';samples.mkdir(exist_ok=True);plan=json.loads((p.WORK/'timing.json').read_text());selection=[]
for shot in plan['shots']:
 lo=round(shot['start']*24);hi=round(shot['end']*24)-1
 for fraction in (.1,.5,.9):selection.append({'shot':shot['id'],'index':round(lo+(hi-lo)*fraction)})
indices=[x['index'] for x in selection];expr='+'.join(f'eq(n,{i})' for i in indices)
subprocess.run([p.FFMPEG,'-y','-v','error','-i',str(video),'-vf',f'select={expr.replace(",",chr(92)+",")},scale=480:270','-fps_mode','vfr',str(samples/'sample-%03d.png')],check=True,timeout=120,creationflags=p.FLAGS)
for chapter in ('reveal','people','visual','sound','impersonation','viersen','ending'):
 selected=[(i,x) for i,x in enumerate(selection) if x['shot'].startswith(chapter+'-')];rows=len(selected)//3;sheet=Image.new('RGB',(1440,rows*295),'#13222b');draw=ImageDraw.Draw(sheet)
 for k,(i,x) in enumerate(selected):
  im=Image.open(samples/f'sample-{i+1:03}.png');sheet.paste(im,((k%3)*480,(k//3)*295+25));draw.text(((k%3)*480+5,(k//3)*295+4),x['shot']+' t='+str(round(x['index']/24,2)),fill='white')
 sheet.save(out/f'chapter-{chapter}.jpg',quality=91)
(out/'sampling.json').write_text(json.dumps({'video':str(video),'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'samples':selection,'limits':'Three encoded poses per shot, not continuous playback or direct listening; dense critical contact sheet separate'},indent=2))
print('Seven encoded chapter sheets ready')
