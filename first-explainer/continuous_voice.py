"""One cached-model take, never per-shot regeneration or network loading."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
from pathlib import Path
import json,wave
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS

ROOT=Path(__file__).resolve().parent
WORK=Path(os.environ['CIPHER_WORK_DIR']);OUT=Path(os.environ['CIPHER_OUTPUT_DIR'])
story=json.loads((ROOT/'story-studio-v5.json').read_text())
destination=OUT/'narration-continuous.wav'
if destination.exists():raise SystemExit('Continuous take already retained; not regenerating.')
torch.set_num_threads(4);torch.manual_seed(story['seed'])
model=ChatterboxTurboTTS.from_local(ROOT.parent.parent/'clipflow/models/chatterbox-turbo',device='cpu')
text=' '.join(s['text'] for s in story['shots'])
a=model.generate(text,temperature=.7,top_p=.9,repetition_penalty=1.2).detach().cpu().numpy().reshape(-1)
if not np.isfinite(a).all():raise ValueError('Non-finite generated speech')
rate=model.sr;active=np.flatnonzero(abs(a)>.006)
if not len(active):raise ValueError('Empty speech')
# Keep leading consonants/breath and the phrase tail. Nothing is time-stretched.
a=a[max(0,int(active[0])-round(.12*rate)):min(len(a),int(active[-1])+round(.20*rate))]
if not 10<len(a)/rate<40:raise ValueError('Continuous take outside bounded duration; no automatic retry')
temp=destination.with_suffix('.part.wav')
with wave.open(str(temp),'wb') as w:
 w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
temp.replace(destination)
print('Retained one continuous take:',round(len(a)/rate,2),'seconds; no per-shot joins or speed changes.',flush=True)
