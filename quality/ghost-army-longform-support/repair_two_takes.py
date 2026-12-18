"""One isolated repair take each for two concrete ASR ambiguities. No active inputs changed."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1')
import json,wave
from pathlib import Path
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS
root=Path.cwd();q=root/'quality/ghost-army-speech-repair';q.mkdir(exist_ok=True)
story=json.loads((root/'long-form/ghost-army/story.json').read_text());torch.set_num_threads(2);torch.manual_seed(2724)
model=ChatterboxTurboTTS.from_local(root.parent/'clipflow/models/chatterbox-turbo',device='cpu')
for i in (22,25):
 p=q/f'{i:02}.wav'
 if p.exists():raise RuntimeError('Existing repair retained, no duplicate')
 text=story['beats'][i]['text'];a=model.generate(text,temperature=.85,top_p=.95,repetition_penalty=1.1).detach().cpu().numpy().reshape(-1)
 if not np.isfinite(a).all() or not .5<len(a)/model.sr<22:raise ValueError('Invalid section')
 with wave.open(str(p),'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(model.sr);w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
 print(json.dumps({'repair_index':i,'seconds':len(a)/model.sr,'text_unchanged':True}),flush=True)
