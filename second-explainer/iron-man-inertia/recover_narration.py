"""Repair long-take coverage failure using short sections in the same voice.

One attempt per section, checked before proceeding. No seed/style sweeps,
cloning, package modifications or claims of improved voice naturalness.
"""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
from pathlib import Path
import json,wave,subprocess
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS

ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent
OUT=ROOT/'outputs/full-v3/narration-beats';OUT.mkdir(parents=True,exist_ok=True)
plan=json.loads((ROOT/'work/full-v3/voice-plan.json').read_text())
torch.set_num_threads(4);torch.manual_seed(2712)
model=None
for i,beat in enumerate(plan):
    path=OUT/f'{i:02d}.wav';check=path.with_suffix('.alignment.json')
    if check.exists() and json.loads(check.read_text())['passed']:continue
    if path.exists():raise RuntimeError('Unchecked/failed existing section retained; no automatic regeneration')
    if model is None:model=ChatterboxTurboTTS.from_local(PROJECT.parent/'clipflow/models/chatterbox-turbo',device='cpu')
    a=model.generate(beat['text'],temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
    rate=model.sr
    if not np.isfinite(a).all() or not 1<len(a)/rate<22:raise ValueError('Speech section outside bounds')
    active=np.flatnonzero(abs(a)>.006)
    if not len(active):raise ValueError('Empty section')
    a=a[max(0,int(active[0])-round(.12*rate)):min(len(a),int(active[-1])+round(.18*rate))]
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
    subprocess.run([str(PROJECT.parent/'clipflow/.venv/Scripts/python.exe'),str(ROOT/'check_speech_beat.py'),str(path),str(i)],
                   check=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print('Section retained and checked:',i,flush=True)
