"""One offline use of ClipFlow's cached Turbo narrator, with retained beats."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
from pathlib import Path
import json, wave
import numpy as np
import torch
from chatterbox.tts_turbo import ChatterboxTurboTTS

ROOT=Path(__file__).resolve().parent
CLIP=ROOT.parent.parent/'clipflow'
story=json.loads(Path(os.environ.get('CIPHER_STORY_FILE',ROOT/'story.json')).read_text(encoding='utf-8'))
folder=Path(os.environ.get('CIPHER_VOICE_DIR',ROOT/'work/audio'));folder.mkdir(parents=True,exist_ok=True)
torch.set_num_threads(4);torch.manual_seed(story['seed'])
model=ChatterboxTurboTTS.from_local(CLIP/'models/chatterbox-turbo',device='cpu')
rate=model.sr
for i,shot in enumerate(story['shots']):
    output=folder/f'beat-{i:02d}.wav'
    if output.exists():
        with wave.open(str(output),'rb') as w:
            if w.getnframes()>rate*.25:continue
    a=model.generate(shot['text']).detach().cpu().numpy().reshape(-1)
    if not np.isfinite(a).all() or len(a)<rate*.25:raise ValueError('Invalid narration beat '+str(i))
    temp=output.with_suffix('.part.wav')
    with wave.open(str(temp),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes())
    temp.replace(output)
    print('Retained narration beat',i,round(len(a)/rate,2),flush=True)

