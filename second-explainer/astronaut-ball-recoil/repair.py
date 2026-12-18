"""Bounded repair of cropped close shots. Original v1 and all audio retained."""
import json,shutil,inspect,subprocess,sys,time
from pathlib import Path
import worker as w
p=w.p
p.WORK=p.ROOT/'work/v2';p.OUT=p.ROOT/'outputs/v2';p.REVIEW=p.ROOT/'review/v2';p.VIDEO=p.OUT/'cipher-astronaut-review-v2.mp4'
w.JOB=w.RUN/'upload-job-astronaut-v2.json'
def repair():
    w.run_state('rendering',repair='close-shot framing only, cached audio and other raw frames retained')
    for src in (p.ROOT/'work/v1').glob('frame-*.png'):
        if not (p.WORK/src.name).exists():shutil.copy2(src,p.WORK/src.name)
    for name in ['mix.wav','narration.wav','effects.wav']:
        src=p.ROOT/'outputs/v1'/name
        if src.exists():shutil.copy2(src,p.OUT/name)
    plan=json.loads((p.WORK/'timing.json').read_text());cues=json.loads((p.ROOT/'work/v1/captions.json').read_text())
    source=inspect.getsource(w.render).replace("ROOT/'scene.py'","ROOT/'repair_scene.py'")
    exec(source,w.__dict__)
    w.render(plan,cues);w.review_bundle(plan)
    p.status('rendered_awaiting_actual_encoded_review',upload_approved=False)
if __name__=='__main__':
    if '--work' in sys.argv:
        try:repair()
        except Exception as e:p.status('held',error=str(e));w.run_state('held',reason=str(e));raise
    else:
        marker=p.WORK/'repair-launch.json'
        if marker.exists():raise RuntimeError('Repair already launched; do not duplicate')
        log=(p.WORK/'repair.log').open('ab')
        child=subprocess.Popen([str(p.PY),'-B','-u',__file__,'--work'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=p.FLAGS|subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)
        p.save(marker,{'pid':child.pid,'time':time.time()});print(json.dumps({'repair_launched':True,'pid':child.pid}))
