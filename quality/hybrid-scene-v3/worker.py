"""Bounded isolated preview runner; never imports production orchestration."""
import json, os, sys, time, subprocess, traceback, hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'outputs/quality-hybrid-scene-v3'
WORK=OUT/'work'
BLENDER=ROOT.parent/'clipflow/.tools/blender-4.5.9-windows-x64/blender.exe'
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)

def save(name,value):
    WORK.mkdir(parents=True,exist_ok=True)
    p=WORK/name;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2));tmp.replace(p)

def run(args,log,timeout):
    with (WORK/log).open('wb') as stream:
        proc=subprocess.Popen(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=stream,stderr=stream,creationflags=FLAGS)
        try: code=proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=15,creationflags=FLAGS)
            raise TimeoutError(f'Bounded {log} exceeded {timeout}s; stopped')
        if code:raise RuntimeError(f'{log} exited {code}; see retained log')

def main():
    mode=sys.argv[1]
    if mode not in ('still','render'):raise ValueError('Choose still or render')
    WORK.mkdir(parents=True,exist_ok=True)
    lock=WORK/'active.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
    marker=WORK/(mode+'-launch.json')
    try:
        if '--retry-denied-launch' in sys.argv:
            previous=json.loads((WORK/'status.json').read_text())
            if mode!='still' or previous.get('state')!='failed' or '3221225506' not in previous.get('error',''):
                raise RuntimeError('Retry only permitted for the recorded denied Blender launch')
            marker=WORK/'still-retry-launch.json'
        if marker.exists():raise RuntimeError('This phase already launched; inspect retained result instead')
        save(marker.name,{'pid':os.getpid(),'time':time.time(),'mode':mode,'source_sha256':hashlib.sha256((HERE/'scene.py').read_bytes()).hexdigest()})
        save('status.json',{'state':mode+'_running','pid':os.getpid(),'time':time.time()})
        args=[str(BLENDER),'--background','--factory-startup','--threads','4','--python',str(HERE/'scene.py')]
        if mode=='still':args+=['--','--still']
        start=time.monotonic();run(args,mode+'-blender.log',120 if mode=='still' else 600)
        if mode=='render':
            import imageio_ffmpeg
            ff=imageio_ffmpeg.get_ffmpeg_exe()
            final=OUT/'hybrid-preview.mp4'
            run([ff,'-y','-v','error','-framerate','24','-start_number','1','-i',str(WORK/'frame-%04d.png'),'-frames:v','168','-an','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(final)],'encode.log',30)
            run([ff,'-v','error','-xerror','-i',str(final),'-progress',str(WORK/'decode.txt'),'-f','null','-'],'decode.log',30)
            counts=[int(line.split('=')[1]) for line in (WORK/'decode.txt').read_text().splitlines() if line.startswith('frame=')]
            if not counts or counts[-1]!=168:raise RuntimeError('Incomplete encoded decode')
            run([ff,'-y','-v','error','-i',str(final),'-vf','fps=1,scale=180:320,tile=4x2','-frames:v','1',str(OUT/'encoded-sheet.jpg')],'sheet.log',30)
            save('encoded.json',{'sha256':hashlib.sha256(final.read_bytes()).hexdigest(),'decoded_frames':168,'duration':7,'audio':'silent','visual_review':'pending','shared_integration':False,'publication':False})
        save('status.json',{'state':mode+'_complete','elapsed_seconds':round(time.monotonic()-start,2),'time':time.time()})
        print(json.dumps({'state':mode+'_complete','out':str(OUT)}))
    except Exception as exc:
        save('status.json',{'state':'failed','error':str(exc),'traceback':traceback.format_exc()});raise
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':main()
