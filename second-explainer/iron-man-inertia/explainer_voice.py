"""One new-script take using the installed built-in narrator, entirely offline.

No voice cloning, George, speed change, seed sweep or automatic regeneration.
Previous owner criticism of synthetic delivery remains unresolved.
"""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
from pathlib import Path
import json,wave,functools
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'outputs/full-v1';OUT.mkdir(parents=True,exist_ok=True)
target=OUT/'narration-source.wav'
if target.exists():raise SystemExit('Take retained; duplicate synthesis refused')
story=json.loads((ROOT/'story.json').read_text())
torch.set_num_threads(4);torch.manual_seed(2712)
model=ChatterboxTurboTTS.from_local(ROOT.parent.parent.parent/'clipflow/models/chatterbox-turbo',device='cpu')
# Installed Turbo's default 1000-token cap can cut off this longer script.
# Extend only this instance's finite ceiling; no cached package is modified.
model.t3.inference_turbo=functools.partial(model.t3.inference_turbo,max_gen_len=2000)
a=model.generate(story['narration'],temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
rate=model.sr
if not np.isfinite(a).all() or not 30<len(a)/rate<85:raise ValueError('Take outside finite/duration bounds; no retry')
active=np.flatnonzero(abs(a)>.006)
if not len(active):raise ValueError('Silent narration')
a=a[max(0,int(active[0]) - round(.12*rate)):min(len(a),int(active[-1])+round(.20*rate))]
temp=target.with_suffix('.part.wav')
with wave.open(str(temp),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
    w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
temp.replace(target)
(OUT/'voice-provenance.json').write_text(json.dumps(dict(source='Cached Chatterbox Turbo built-in voice',seed=2712,continuous_take=True,
    time_stretch=False,cloning=False,seconds=len(a)/rate,naturalness='Unassessed; prior owner criticism retained. Provisional review voice.',
    delivery_preview='opening-voice-preview.wav, extracted from this same take; no separate generation'),indent=2))
print('One narration take retained:',round(len(a)/rate,2),'seconds',flush=True)
