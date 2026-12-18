"""One bounded offline delivery experiment; never rebuilds the video."""
import os
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
from pathlib import Path
import json, subprocess, sys, wave

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs/voice-delivery-test'
OUT.mkdir(parents=True,exist_ok=True)
PY=ROOT.parent.parent/'clipflow/.tools/chatterbox/Scripts/python.exe'
FLAGS=0x08000000
def save(data):
    (OUT/'status.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
def generate():
    import numpy as np
    import torch
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    target=OUT/'conversational-preview.wav'
    if target.exists():
        raise RuntimeError('Preview already exists; no automatic regeneration')
    torch.set_num_threads(4); torch.manual_seed(2712)
    model=ChatterboxTurboTTS.from_local(ROOT.parent.parent/'clipflow/models/chatterbox-turbo',device='cpu')
    text="Ever played back your voice and thought, wait... is that me? Here's why it sounds different."
    a=model.generate(text,temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
    if not np.isfinite(a).all() or not 3<len(a)/model.sr<20:
        raise RuntimeError('Preview failed bounded audio checks')
    with wave.open(str(target),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(model.sr)
        w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
    (OUT/'test-settings.json').write_text(json.dumps({'text':text,'temperature':.85,'top_p':.95,'repetition_penalty':1.1,'seed':2712,'seconds':len(a)/model.sr,'time_stretch':False,'naturalness':'Unassessed; owner listening required','policy':'One preview, no video render, no downloads'},indent=2))
def supervise():
    save({'state':'generating_one_voice_preview'})
    try:
        with (OUT/'generation.log').open('ab') as log:
            child=subprocess.Popen([str(PY),'-u',str(Path(__file__)),'--generate'],stdout=log,stderr=subprocess.STDOUT,creationflags=FLAGS)
            try: code=child.wait(timeout=600)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],capture_output=True,creationflags=FLAGS)
                raise RuntimeError('Preview generation exceeded 10-minute bound; no retry')
        if code or not (OUT/'conversational-preview.wav').exists():raise RuntimeError('Preview generation failed; see generation.log')
        save({'state':'ready_for_listening','file':str(OUT/'conversational-preview.wav'),'naturalness':'Unassessed'})
        message='Voice-only preview ready for listening. No video rebuilt. See outputs/voice-delivery-test.'
    except Exception as exc:
        save({'state':'failed','error':str(exc)});message='Voice preview stopped. See outputs/voice-delivery-test/status.json.'
    (OUT/'notification.txt').write_text(message)
    subprocess.Popen(['powershell','-NoProfile','-WindowStyle','Hidden','-File',str(ROOT/'notify.ps1'),'-Message',message],creationflags=FLAGS)
if __name__=='__main__':
    if '--generate' in sys.argv:generate()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:
        if (OUT/'status.json').exists():raise RuntimeError('Existing test retained; do not launch twice')
        with (OUT/'supervisor.log').open('ab') as log:
            child=subprocess.Popen([str(PY),'-u',str(Path(__file__)),'--supervise'],stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=FLAGS|0x00000008|0x00000200)
        (OUT/'launch.json').write_text(json.dumps({'pid':child.pid,'state':'launched_not_completed'}))
        print('Detached voice-only test launched:',child.pid)
