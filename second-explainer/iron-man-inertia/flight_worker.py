"""Bounded, detached action-proof renderer; no narration or publication."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, time, traceback
import imageio_ffmpeg
from flight_scene import FlightMovie, ROOT, PROJECT, W, H, FPS, np

WORK=ROOT/'work/flight-proof'; OUT=ROOT/'outputs'; REVIEW=ROOT/'review'
PYTHON=PROJECT.parent/'clipflow/.venv/Scripts/python.exe'
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
FFMPEG=imageio_ffmpeg.get_ffmpeg_exe()
VIDEO=OUT/'cipher-armored-flight-proof.mp4'
for folder in (WORK,OUT,REVIEW):folder.mkdir(parents=True,exist_ok=True)


def save(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,indent=2),encoding='utf-8');temp.replace(path)


def status(phase,**extra):
    save(WORK/'status.json',{'phase':phase,'updated_at':time.time(),'pid':os.getpid(),'video':str(VIDEO),'published':False,**extra})


def notify(message):
    save(WORK/'notification.json',{'message':message,'time':time.time()})
    subprocess.Popen(['powershell.exe','-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass',
                      '-File',str(PROJECT/'first-explainer/notify.ps1'),'-Message',message],
                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)


def render():
    from PIL import Image
    movie=FlightMovie();frames=WORK/'frames';frames.mkdir(exist_ok=True)
    status('rendering_action_proof',duration=8,frames=192)
    motion=[]
    for i in range(192):
        t=i/FPS;tr,blink,expression,_,_=movie.pose(t)
        motion.append({'frame':i+1,'world':{name:matrix.tolist() for name,matrix in tr.items()},'blink':blink,'expression':expression})
        target=frames/f'{i:05d}.png'
        if not target.exists():movie.frame(t).save(target)
    save(WORK/'rig-motion.json',motion)
    candidate=OUT/'cipher-armored-flight-proof.part.mp4'
    status('encoding_action_proof')
    with (WORK/'ffmpeg.log').open('ab') as log:
        subprocess.run([FFMPEG,'-y','-v','error','-framerate',str(FPS),'-i',str(frames/'%05d.png'),
                        '-frames:v','192','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',
                        '-movflags','+faststart',str(candidate)],stdout=log,stderr=log,check=True,timeout=60,creationflags=FLAGS)
        subprocess.run([FFMPEG,'-v','error','-xerror','-i',str(candidate),'-progress',str(WORK/'decode-progress.txt'),
                        '-nostats','-f','null','-'],stdout=log,stderr=log,check=True,timeout=40,creationflags=FLAGS)
    decoded=[int(line.split('=')[1]) for line in (WORK/'decode-progress.txt').read_text().splitlines() if line.startswith('frame=')]
    if not decoded or decoded[-1]!=192:raise ValueError('Action proof decode did not confirm all 192 frames')
    candidate.replace(VIDEO)
    # Actual encoded frame evidence, distinct from source-pose contact sheet.
    with (WORK/'ffmpeg.log').open('ab') as log:
        subprocess.run([FFMPEG,'-y','-v','error','-i',str(VIDEO),'-vf','fps=1,scale=270:480,tile=4x2',
                        '-frames:v','1',str(REVIEW/'encoded-flight-contact-sheet.jpg')],stdout=log,stderr=log,
                       check=True,timeout=40,creationflags=FLAGS)
    save(OUT/'flight-proof-validation.json',{'duration':8,'frames':192,'width':W,'height':H,'fps':FPS,
         'full_decode':'passed','audio':'silent movement proof','actual_encoded_visual_review':'pending',
         'source_pose_review':'eight poses inspected before render; crossed braking legs and ground transition corrected',
         'purpose':'Action proof only; not the full Iron Man explainer','creative_approval':False,'published':False})
    status('rendered_awaiting_actual_motion_review',frames=192)
    notify('Cipher flight action proof rendered: crouch, launch, fly, palm-brake and land. Silent 8-second preview saved in second-explainer/iron-man-inertia/outputs. Full explainer not yet assembled.')


def supervise():
    proc=None
    try:
        with (WORK/'worker.log').open('ab') as log:
            proc=subprocess.Popen([str(PYTHON),'-u',str(Path(__file__).resolve()),'--render'],stdout=log,stderr=log,
                                  stdin=subprocess.DEVNULL,cwd=ROOT,creationflags=FLAGS)
            try:code=proc.wait(timeout=240)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=15,creationflags=FLAGS)
                raise TimeoutError('Flight proof exceeded four-minute limit; checkpoints retained')
            if code:raise RuntimeError('Flight proof failed; see retained worker.log')
    except Exception as exc:
        status('failed',error=str(exc));notify('Cipher flight proof stopped. Logs and checkpoints retained; no video was published.')
    finally:
        (WORK/'active.lock').unlink(missing_ok=True)


if __name__=='__main__':
    if '--launch' in sys.argv:
        if VIDEO.exists():raise SystemExit('Existing proof retained; no duplicate render launched')
        fingerprint=hashlib.sha256((ROOT/'flight_scene.py').read_bytes()+Path(__file__).read_bytes()).hexdigest()
        marker=WORK/'source.json'
        if marker.exists() and json.loads(marker.read_text())['sha256']!=fingerprint:
            raise SystemExit('Sources changed after a prior launch; retain that checkpoint and use a new revision folder')
        save(marker,{'sha256':fingerprint})
        fd=os.open(WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
        status('launching')
        try:
            with (WORK/'supervisor.log').open('ab') as log:
                child=subprocess.Popen([str(PYTHON),'-u',str(Path(__file__).resolve()),'--supervise'],stdout=log,stderr=log,
                                       stdin=subprocess.DEVNULL,cwd=ROOT,creationflags=FLAGS|getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
            # One launch check; worker owns the rest and notification.
            if child.poll() is not None:raise RuntimeError('Supervisor exited during launch')
            save(WORK/'launch.json',{'pid':child.pid,'launched_at':time.time(),'state':'launched_not_completed'})
            print(json.dumps({'launched':True,'pid':child.pid,'status':str(WORK/'status.json'),'planned_video':str(VIDEO)}))
        except Exception:
            (WORK/'active.lock').unlink(missing_ok=True);raise
    elif '--supervise' in sys.argv:supervise()
    elif '--render' in sys.argv:
        try:render()
        except Exception:
            (WORK/'failure.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
