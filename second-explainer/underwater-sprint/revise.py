"""One bounded visual-only correction. No voice generation or upload."""
import json,shutil,time
import worker as w
p=w.p
p.WORK=w.ROOT/'work/v2';p.OUT=w.ROOT/'outputs/v2';p.REVIEW=w.ROOT/'review/v2'
p.VIDEO=p.OUT/'cipher-underwater-review-v2.mp4';w.JOB=w.RUN/'upload-job-underwater-v2.json'
for path in (p.WORK,p.OUT,p.REVIEW,p.WORK/'shots'):path.mkdir(parents=True,exist_ok=True)
if (p.WORK/'revision-start.json').exists():raise RuntimeError('Revision already started; inspect retained result')
p.save(p.WORK/'revision-start.json',dict(time=time.time(),scope='only hand shot, reuse all other video shots and exact mix'))
plan=json.loads((w.ROOT/'work/v1/timing.json').read_text());cues=json.loads((w.ROOT/'work/v1/captions.json').read_text())
for i,shot in enumerate(plan['shots']):
 if shot['id']=='hand':continue
 for name in (f'{i:02d}-{shot["id"]}.mp4',f'{i:02d}-motion.json'):
  shutil.copy2(w.ROOT/'work/v1/shots'/name,p.WORK/'shots'/name)
shutil.copy2(w.ROOT/'outputs/v1/mix.wav',p.OUT/'mix.wav')
p.save(p.WORK/'timing.json',plan);p.save(p.WORK/'captions.json',cues)
p.save(p.OUT/'reuse.json',dict(narration_and_audio='unchanged outputs/v1 originals',changed_shot='hand',reason='measured then quickly cue alignment',other_shots='copied exact prior encoded checkpoints'))
try:
 w.render(plan,cues);w.prepare_review(plan)
 p.status('underwater_v2_rendered_awaiting_encoded_review')
except Exception as exc:
 p.status('underwater_visual_revision_failed',error=str(exc));w.run_state('held',reason=str(exc));raise
