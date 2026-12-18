"""Same approved built-in narrator, one checked take per meaningful section. INR0."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1')
from pathlib import Path
import json,wave,subprocess
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent
story=json.loads((ROOT/'story.json').read_text());binding=json.loads((ROOT/'binding.json').read_text())
BEATS=[(beat['id'],beat['text']) for beat in story['beats']]
OUT=ROOT/'outputs/v1/narration-beats';OUT.mkdir(parents=True,exist_ok=True)
torch.set_num_threads(4);torch.manual_seed(binding.get('seed',2712));model=None
for i,(name,text) in enumerate(BEATS):
    path=OUT/f'{i:02d}.wav';check=path.with_suffix('.alignment.json')
    if check.exists() and json.loads(check.read_text())['passed']:continue
    if path.exists():raise RuntimeError('Existing unchecked take retained; no blind regeneration')
    if model is None:model=ChatterboxTurboTTS.from_local(PROJECT.parent/'clipflow/models/chatterbox-turbo',device='cpu')
    a=model.generate(text,temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
    sr=model.sr
    if not np.isfinite(a).all() or not .5<len(a)/sr<30:raise ValueError('Narration section outside finite bounds')
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
    subprocess.run([str(PROJECT.parent/'clipflow/.venv/Scripts/python.exe'),str(ROOT/'worker.py'),'--check',str(i)],check=True,timeout=75,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print('One checked section retained:',name,flush=True)
