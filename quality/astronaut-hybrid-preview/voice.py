"""One approved narration excerpt, current cached built-in voice, no rerolls."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1')
from pathlib import Path
import json,wave,hashlib
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/quality-astronaut-hybrid-preview';OUT.mkdir(parents=True,exist_ok=True)
PLAN=ROOT/'research/astronaut-ball-recoil-plan-2026-11-29.json'
text=json.loads(PLAN.read_text())['narration'].split('\n\n')[1]
path=OUT/'approved-excerpt-source.wav'
if path.exists():raise RuntimeError('Existing take retained; no blind reroll')
torch.set_num_threads(4);torch.manual_seed(2712)
model=ChatterboxTurboTTS.from_local(ROOT.parent/'clipflow/models/chatterbox-turbo',device='cpu')
a=model.generate(text,temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
if not np.isfinite(a).all() or not 1<len(a)/model.sr<6.2:raise ValueError('Nonfinite or overlong excerpt; no retry')
with wave.open(str(path),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(model.sr);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
(OUT/'voice-provenance.json').write_text(json.dumps({'text':text,'script_sha256':hashlib.sha256(PLAN.read_bytes()).hexdigest(),'engine':'Existing cached Chatterbox Turbo built-in','settings':{'seed':2712,'temperature':.85,'top_p':.95,'repetition_penalty':1.1},'duration':len(a)/model.sr,'sample_rate':model.sr,'takes':1,'cloning':False,'spending_inr':0,'direct_listening':False},indent=2))
print('One approved excerpt take retained.',flush=True)
