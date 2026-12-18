"""One bounded hidden render of the isolated five-second movement study."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time,traceback
import imageio_ffmpeg
from body_mechanics_v2 import BodyMovie,ROOT,FPS,DURATION

PROJECT=ROOT.parent.parent
WORK=ROOT/'work/body-v2';REVIEW=ROOT/'review/body-v2';OUT=ROOT/'outputs'
VIDEO=OUT/'cipher-body-mechanics-v2.mp4'
PYTHON=PROJECT.parent/'clipflow/.venv/Scripts/python.exe'
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
FFMPEG=imageio_ffmpeg.get_ffmpeg_exe()
for folder in (WORK,REVIEW,OUT):folder.mkdir(parents=True,exist_ok=True)

def save(name,data):
    target=WORK/name;temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(data,indent=2),encoding='utf-8');temp.replace(target)

def status(phase,**extra):
    save('status.json',dict(phase=phase,pid=os.getpid(),updated_at=time.time(),video=str(VIDEO),published=False,creative_approval=False,**extra))

def notify(message):
    save('notification.json',dict(message=message,time=time.time(),receipt='unverified'))
    subprocess.Popen(['powershell.exe','-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass',
                      '-File',str(PROJECT/'first-explainer/notify.ps1'),'-Message',message],
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)

def render():
    movie=BodyMovie();frames=WORK/'frames';frames.mkdir(exist_ok=True)
    total=round(FPS*DURATION);motion=[];status('rendering_short_movement_study',frames=total)
    for i in range(total):
        t=i/FPS;tr,blink,expression,*_=movie.pose(t)
        motion.append(dict(frame=i,world={n:m.tolist() for n,m in tr.items()},blink=blink,expression=expression))
        target=frames/f'{i:05d}.png'
        if not target.exists():movie.frame(t).resize((540,960)).save(target)
    save('editable-motion.json',motion)
    candidate=OUT/'cipher-body-mechanics-v2.part.mp4';status('encoding_movement_study')
    with (WORK/'ffmpeg.log').open('ab') as log:
        subprocess.run([FFMPEG,'-y','-v','error','-framerate',str(FPS),'-i',str(frames/'%05d.png'),
            '-frames:v',str(total),'-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',
            '-movflags','+faststart',str(candidate)],stdout=log,stderr=log,check=True,timeout=45,creationflags=FLAGS)
        subprocess.run([FFMPEG,'-v','error','-xerror','-i',str(candidate),'-progress',str(WORK/'decode.txt'),
            '-nostats','-f','null','-'],stdout=log,stderr=log,check=True,timeout=25,creationflags=FLAGS)
        counts=[int(s.split('=')[1]) for s in (WORK/'decode.txt').read_text().splitlines() if s.startswith('frame=')]
        if not counts or counts[-1]!=total:raise RuntimeError('Incomplete encoded decode')
        candidate.replace(VIDEO)
        subprocess.run([FFMPEG,'-y','-v','error','-i',str(VIDEO),'-vf','fps=1,scale=270:480,tile=5x1',
            '-frames:v','1',str(REVIEW/'actual-encoded-frames.jpg')],stdout=log,stderr=log,check=True,timeout=25,creationflags=FLAGS)
    save('validation.json',dict(duration=DURATION,frames=total,width=540,height=960,fps=FPS,full_decode='passed',
         sampled_actual_visual_review='pending',real_time_owner_motion_review='required',audio='silent',published=False))
    status('rendered_awaiting_actual_visual_and_owner_motion_review',frames=total)
    notify('Five-second body-movement test rendered. Ready for review; the full explainer is not finished. Nothing uploaded.')

def supervise():
    try:
        with (WORK/'render.log').open('ab') as log:
            child=subprocess.Popen([str(PYTHON),'-u',str(Path(__file__).resolve()),'--render'],
                cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=FLAGS)
            try:code=child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],capture_output=True,timeout=10,creationflags=FLAGS)
                raise TimeoutError('Three-minute render limit reached; checkpoints retained')
            if code:raise RuntimeError('Movement study failed; see render.log and failure.txt')
    except Exception as exc:
        status('failed',error=str(exc));notify('Movement test stopped. Checkpoints and logs saved; nothing uploaded.')
    finally:(WORK/'active.lock').unlink(missing_ok=True)

if __name__=='__main__':
    if '--launch' in sys.argv:
        if VIDEO.exists():raise SystemExit('Existing study retained; duplicate launch refused')
        fingerprint=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in ['body_worker_v2.py','body_mechanics_v2.py','flight_scene.py'])).hexdigest()
        marker=WORK/'source.json'
        if marker.exists() and json.loads(marker.read_text())['sha256']!=fingerprint:
            raise SystemExit('Changed source: use a new revision; cached frames retained')
        save('source.json',dict(sha256=fingerprint))
        fd=os.open(WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
        status('launching_not_completed')
        try:
            with (WORK/'supervisor.log').open('ab') as log:
                child=subprocess.Popen([str(PYTHON),'-u',str(Path(__file__).resolve()),'--supervise'],cwd=ROOT,
                    stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
            if child.poll() is not None:raise RuntimeError('Supervisor stopped during launch')
            save('launch.json',dict(pid=child.pid,time=time.time(),state='launched_not_completed'))
            print(json.dumps(dict(launched=True,pid=child.pid,status=str(WORK/'status.json'))))
        except Exception:
            (WORK/'active.lock').unlink(missing_ok=True);raise
    elif '--supervise' in sys.argv:supervise()
    elif '--render' in sys.argv:
        try:render()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
