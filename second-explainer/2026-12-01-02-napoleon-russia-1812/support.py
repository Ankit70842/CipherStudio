"""Support utilities for approved topics worker. INR0."""
import os,sys,json,time,subprocess,hashlib,wave,math,traceback
from pathlib import Path
import numpy as np
import imageio_ffmpeg
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent.parent
story=json.loads((ROOT/'story.json').read_text());binding=json.loads((ROOT/'binding.json').read_text())
RUN=Path(binding['run_dir']).resolve()
RUN.relative_to(PROJECT/'automation/daily/runs')
WORK=ROOT/'work/v1';OUT=ROOT/'outputs/v1';REVIEW=ROOT/'review/v1'
PY=PROJECT.parent/'clipflow/.venv/Scripts/python.exe'
VOICEPY=PROJECT.parent/'clipflow/.tools/chatterbox/Scripts/python.exe'
FFMPEG=imageio_ffmpeg.get_ffmpeg_exe();FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
VIDEO=OUT/'cipher-review-v1.mp4'
for folder in (WORK,OUT,REVIEW):folder.mkdir(parents=True,exist_ok=True)

def save(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,indent=2),encoding='utf-8');temp.replace(path)

def status(phase,**extra):
    save(WORK/'status.json',dict(phase=phase,pid=os.getpid(),updated_at=time.time(),video=str(VIDEO),published=False,creative_approval=False,**extra))

def run(cmd,log,timeout):
    with (WORK/log).open('ab') as f:
        proc=subprocess.Popen(list(map(str,cmd)),cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,creationflags=FLAGS)
        try:code=proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=12,creationflags=FLAGS)
            raise TimeoutError(f'{log}: time limit reached; checkpoints retained')
        if code:raise RuntimeError(f'{log}: stage failed; see retained log')

def notify(message):
    save(WORK/'notification.json',dict(message=message,time=time.time(),receipt='unverified'))
    subprocess.Popen(['powershell.exe','-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',
        str(PROJECT/'first-explainer/notify.ps1'),'-Message',message],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)

def readwav(path):
    with wave.open(str(path),'rb') as w:
        a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768
        return a.reshape(-1,w.getnchannels()),w.getframerate()

def writewav(path,a,rate):
    if a.ndim==1:a=a[:,None]
    with wave.open(str(path),'wb') as w:
        w.setnchannels(a.shape[1]);w.setsampwidth(2);w.setframerate(rate);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
