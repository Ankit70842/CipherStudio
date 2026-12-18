"""Sparse action-linked sound, cached reference analysis and stream-copy delivery."""
from pathlib import Path
import os,sys,json,subprocess,time,shutil,hashlib,math
import numpy as np
import produce as p

ROOT=Path(__file__).resolve().parent
REV=os.environ.get('CIPHER_SOUND_REVISION','action-sound-v6')
if REV not in ('action-sound-v6','natural-sound-v7','audible-sound-v8'):raise ValueError('Unknown local sound revision')
NATURAL=REV in ('natural-sound-v7','audible-sound-v8')
AUDIBLE=REV=='audible-sound-v8'
OUT=ROOT.parent/'outputs'/('voice-note-'+REV)
WORK=ROOT/'work'/REV
for d in (OUT,WORK):d.mkdir(parents=True,exist_ok=True)
p.WORK=WORK;p.OUTPUT=OUT;p.VIDEO_NAME='cipher-voice-note-'+REV+'.mp4'
SOURCE=ROOT.parent/'outputs/voice-note-studio-v5'
REFERENCE=ROOT.parent/'references/audio/Untitled.wav'
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')

def sound():
    plan=json.loads((ROOT/'work/studio-v5/timing.json').read_text())
    rate=48000;n=round(plan['duration']*rate);stem=np.zeros((n,2),np.float32)
    rng=np.random.default_rng(1127);events=[]
    def cue(at,kind,duration,level,pan=0):
        length=round(duration*rate);t=np.arange(length)/rate
        noise=rng.standard_normal(length)
        soft=np.convolve(noise,np.ones(15)/15,mode='same')
        if kind=='footstep':a=(.7*np.sin(2*np.pi*95*t)+soft)*np.exp(-t*33)
        elif kind=='pickup':a=(soft+.25*np.sin(2*np.pi*420*t))*np.exp(-t*55)
        elif kind=='cloth':a=soft*np.sin(np.pi*np.minimum(t/duration,1))**2
        elif kind=='playback':a=np.sin(2*np.pi*(650*t+700*t*t))*np.sin(np.pi*t/duration)**2
        else:a=np.sin(2*np.pi*440*t)*np.sin(np.pi*t/duration)**2
        if NATURAL:level*=2.1 if AUDIBLE else .65
        a*=np.minimum(t/.004,1);a*=level/max(.001,float(abs(a).max()))
        # Caption-derived speech windows protect intelligibility. No continuous music.
        cues=json.loads((ROOT/'work/studio-v5/captions.json').read_text())['cues']
        times=at+t;duck=np.ones(length)
        for c in cues:duck[(times>=c['start']-.08)&(times<c['end']+.1)]=.5
        a*=duck
        start=round(at*rate);count=min(length,n-start)
        stem[start:start+count,0]+=a[:count]*(1-.25*pan)
        stem[start:start+count,1]+=a[:count]*(1+.25*pan)
        events.append({'time_seconds':at,'frame_24fps':round(at*24)+1,'kind':kind,'duration':duration,'peak_before_speech_duck_dbfs':round(20*math.log10(level),1),'pan':pan})
    cue(1.1,'footstep',.13,.045,.1)
    cue(1.8,'footstep',.13,.04,-.1)
    cue(1.85,'pickup',.065,.025,.45)
    cue(2.05,'cloth',.25,.012,.3)
    cue(7.35,'cloth',.25,.012,-.2)
    if not NATURAL:cue(plan['shots'][-1]['start']+.5,'playback',.09,.025,.35)
    else:cue(plan['shots'][-1]['start']+.4,'cloth',.22,.012,.35)
    cue(plan['shots'][-1]['start']+1.8,'cloth',.19,.014,.1)
    p.wav_write(OUT/'action-effects.wav',stem,rate)
    ambience=np.zeros_like(stem)
    if NATURAL:
        for channel in range(2):
            noise=rng.standard_normal(n)
            low=np.convolve(noise,np.ones(81)/81,mode='same')
            low-=low.mean()
            low*=(.0055 if AUDIBLE else .00055)/max(1e-8,float(np.sqrt(np.mean(low**2))))
            times=np.arange(n)/rate
            low*=(.9+.1*np.sin(2*np.pi*.071*times+channel))
            low*=np.minimum(times/1.2,1)*np.minimum((plan['duration']-times)/.8,1)
            ambience[:,channel]=low
    p.wav_write(OUT/'room-tone.wav',ambience,rate)
    p.wav_write(OUT/'background-only.wav',stem+ambience,rate)
    def stats(a):
        return {'rms_dbfs':round(20*math.log10(max(1e-10,float(np.sqrt(np.mean(a*a))))),2),'peak_dbfs':round(20*math.log10(max(1e-10,float(abs(a).max()))),2)}
    p.save(OUT/'background-levels.json',{'room_tone':stats(ambience),'effects':stats(stem),'background_combined':stats(stem+ambience),'change_from_v7':'Room tone +20 dB; action cues approximately +10.2 dB' if AUDIBLE else 'Original quieter settings','listening_approval':'Required; objective levels do not prove perceptual audibility on the owner device'})
    p.save(OUT/'sound-cues.json',{'events':events,'provenance':'Original procedural Foley-style textures generated locally with NumPy; no downloaded or recorded Foley','ducking':'Effects reduced 6 dB during measured caption speech windows','music':'None; prior repeating notes removed','ambience':'Quiet filtered-noise room-tone approximation, no pitched notes or audible loop seam' if NATURAL else 'None','limitations':'Synthetic approximations; listening approval pending. No screen-tap sound without visible tap.'})
    p.run([p.FFMPEG,'-y','-v','error','-i',ROOT/'work/studio-v5/narration.wav','-af','loudnorm=I=-16:TP=-2:LRA=9','-ar',48000,'-ac',2,OUT/'narration.wav'],'narration-level.log',30)
    p.run([p.FFMPEG,'-y','-v','error','-i',OUT/'narration.wav','-i',OUT/'action-effects.wav','-i',OUT/'room-tone.wav','-filter_complex','[0:a][1:a][2:a]amix=inputs=3:normalize=0,alimiter=limit=0.95:level=false[a]','-map','[a]','-ar',48000,OUT/'mix.wav'],'mix.log',30)
    p.run([p.FFMPEG,'-y','-v','error','-i',SOURCE/'cipher-voice-note-studio-v5.mp4','-i',OUT/'mix.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',OUT/p.VIDEO_NAME],'mux.log',30)
    p.run([p.FFMPEG,'-v','error','-xerror','-i',OUT/p.VIDEO_NAME,'-progress',WORK/'decode-progress.txt','-f','null','-'],'decode.log',40)
    decoded=[int(x.split('=')[1]) for x in (WORK/'decode-progress.txt').read_text().splitlines() if x.startswith('frame=')]
    if not decoded or decoded[-1]!=454:raise ValueError('Frame count differs')
    p.run([p.FFMPEG,'-hide_banner','-i',OUT/'mix.wav','-af','ebur128=peak=true','-f','null','-'],'meter.log',30)
    p.run([p.FFMPEG,'-y','-v','error','-ss',14.3,'-i',OUT/p.VIDEO_NAME,'-frames:v',1,OUT/'encoded-review.png'],'review.log',20)
    script=WORK/'update_sound.py'
    script.write_text('''import bpy
from pathlib import Path
out=Path(r"'''+str(OUT)+'''")
scene=bpy.data.scenes.get('Cipher Explainer Edit')
if scene is None:
    scene=next(s for s in bpy.data.scenes if s.sequence_editor)
editor=scene.sequence_editor
for strip in list(editor.strips):
    if strip.type=='SOUND':editor.strips.remove(strip)
editor.strips.new_sound('Narration - provisional owner feedback retained',str(out/'narration.wav'),channel=3,frame_start=1)
editor.strips.new_sound('Action effects - editable stem',str(out/'action-effects.wav'),channel=5,frame_start=1)
editor.strips.new_sound('Room tone - editable stem',str(out/'room-tone.wav'),channel=6,frame_start=1)
bpy.ops.wm.save_as_mainfile(filepath=str(out/('cipher-'+out.name+'.blend')),relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(out/('cipher-'+out.name+'.blend')))
''',encoding='utf-8')
    p.run([p.BLENDER,'-b','--python-exit-code',1,SOURCE/'cipher-voice-note-studio-v5.blend','--python',script],'blender-sound.log',120)
    p.save(OUT/'validation.json',{'full_decode':'passed','frames':454,'duration':plan['duration'],'video':'Stream-copied from reviewed studio-v5; visuals unchanged','audio':'Sparse action effects replace repeating bed; narration remains provisional','direct_listening':'Unavailable; not claimed','creative_approval':False,'reference_used_for_cloning':False})

def reference():
    if (REFERENCE.parent/'reference-analysis.json').exists():return
    p.run([p.FFMPEG,'-y','-v','error','-i',REFERENCE,'-ar',16000,'-ac',1,WORK/'reference-16k.wav'],'reference-convert.log',20)
    from faster_whisper import WhisperModel
    model=WhisperModel(str(p.CLIP/'models/whisper-tiny'),device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,local_files_only=True)
    audio,_=p.wav_read(WORK/'reference-16k.wav')
    segments,info=model.transcribe(audio,beam_size=3,language='en',vad_filter=False)
    segments=[{'start':s.start,'end':s.end,'text':s.text} for s in segments]
    p.save(REFERENCE.parent/'reference-analysis.json',{'file':str(REFERENCE),'sha256':hashlib.sha256(REFERENCE.read_bytes()).hexdigest(),'duration_seconds':14.9,'sample_rate':48000,'channels':2,'transcript_machine_generated':segments,'limitations':'ASR is not direct listening and does not establish tone, accent, quality, preference or permission to clone. Reference retained only; not substituted into narration.'})

def work():
    p.status('building_action_sound_pass');sound()
    p.status('analysing_uploaded_reference');reference()
    p.status('ready_for_owner_listening',sample_review='unchanged reviewed v5 imagery; decoded review sample saved')
    p.notify('Sound cut ready. Narration is still provisional; reference retained without cloning. See '+str(OUT))

def supervise():
    try:p.run([p.PYTHON,'-u',Path(__file__),'--work'],'worker.log',420)
    except Exception as exc:
        p.status('failed',error=str(exc));p.notify('Action sound pass stopped; retained files/logs in work/action-sound-v6.')

if __name__=='__main__':
    if '--work' in sys.argv:work()
    elif '--supervise' in sys.argv:supervise()
    elif '--launch' in sys.argv:
        if (WORK/'launch.json').exists():raise RuntimeError('Existing job retained; no duplicate launch')
        with (WORK/'supervisor.log').open('ab') as log:
            child=subprocess.Popen([p.PYTHON,'-u',Path(__file__),'--supervise'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=p.FLAGS|0x8|0x200)
        p.save(WORK/'launch.json',{'pid':child.pid,'state':'launched_not_completed'})
        print('Launched bounded action sound/reference job:',child.pid)
