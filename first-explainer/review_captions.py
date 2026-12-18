"""Small caption-only revision. Retain the original video, audio and frames."""
from pathlib import Path
import json, math, os, shutil, subprocess
from PIL import Image
from visuals import Movie,FPS
from produce import FFMPEG,BLENDER,FLAGS

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work';OLD=ROOT.parent/'outputs/voice-note-v1'
OUT=OLD/'caption-review-r1';EDIT=WORK/'caption-review-r1/edit'
OUT.mkdir(exist_ok=True);EDIT.mkdir(parents=True,exist_ok=True)
data=json.loads((WORK/'captions.json').read_text());old=data['cues'];timing=json.loads((WORK/'timing.json').read_text())

def cue(words,end=None):
    return {'start':words[0]['start'],'end':end or words[-1]['end'],
      'text':' '.join(w['text'] for w in words),'timing':'recognized words; phrase regrouping after visual review'}

opening=data['transcripts'][0]['words'];ending=data['transcripts'][5]['words']
cues=[cue(opening[:7]),cue(opening[7:])]
cues+=old[3:7]
cues.append({'start':old[7]['start'],'end':old[8]['end'],
             'text':old[7]['text']+' '+old[8]['text'],'timing':'recognized words; merged orphan final word'})
cues+=old[9:11]
cues += [cue(ending[:4]),cue(ending[4:],min(timing['duration']-.2,timing['shots'][-1]['speech_end']+.4))]
assert all(a['end']<=b['start']+.001 for a,b in zip(cues,cues[1:]))
assert all(c['end']>c['start'] and len(c['text'].split())>=2 for c in cues)
data['cues']=cues;data['review_change']='Phrase grouping; no new speech generation or guessed word timestamps'
(OUT/'captions.json').write_text(json.dumps(data,indent=2))

def stamp(t):
    ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
(OUT/'captions.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i,c in enumerate(cues)),encoding='utf-8')
movie=Movie(timing);changed=0
for i in range(round(timing['duration']*FPS)):
    target=EDIT/f'{i:05d}.png'
    if target.exists():raise RuntimeError('Revision already exists; do not overwrite its frames')
    t=i/FPS
    previous=next((c for c in old if c['start']<=t<c['end']),None)
    revised=next((c for c in cues if c['start']<=t<c['end']),None)
    if previous==revised:
        shutil.copy2(WORK/'edit'/f'{i:05d}.png',target)
    else:
        background=Image.open(WORK/'graphics'/f'{i:05d}.png').convert('RGBA')
        background.alpha_composite(Image.open(WORK/'character'/f'{i:05d}.png').convert('RGBA'))
        movie.caption(background,revised).convert('RGB').save(target)
        changed+=1

video=OUT/'cipher-voice-note-reviewed.mp4'
with (OUT/'encode.log').open('wb') as log:
    subprocess.run([str(x) for x in [FFMPEG,'-y','-v','error','-framerate',FPS,'-i',EDIT/'%05d.png',
       '-i',OLD/'cipher-voice-note-v1.mp4','-map','0:v','-map','1:a','-frames:v',round(timing['duration']*FPS),
       '-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',video]],
       check=True,timeout=30,stdout=log,stderr=subprocess.STDOUT,creationflags=FLAGS)
subprocess.run([str(x) for x in [FFMPEG,'-v','error','-xerror','-i',video,'-f','null','-']],check=True,timeout=15,creationflags=FLAGS)
for i,t in enumerate((.8,2.8,12.9,18.5,21.1)):
    subprocess.run([str(x) for x in [FFMPEG,'-y','-v','error','-ss',t,'-i',video,'-frames:v','1',OUT/f'review-{i}.png']],check=True,timeout=5,creationflags=FLAGS)
shutil.copy2(OLD/'mix.wav',OUT/'mix.wav')
shutil.copy2(OLD/'editorial-sources.json',OUT/'editorial-sources.json')
print(json.dumps({'state':'caption_video_revised','changed_caption_frames':changed,'video':str(video)}),flush=True)
