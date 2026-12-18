"""One bounded framing repair; preserve v1 encode and original affected frames."""
import json,os,time,shutil,hashlib
from pathlib import Path
import worker as w
import imageio_ffmpeg

def main():
    marker=w.WORK/'wide-repair-launch.json'
    if marker.exists():raise RuntimeError('Repair already launched; inspect retained result')
    fd=os.open(w.WORK/'active.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(fd)
    try:
        w.save(marker.name,{'pid':os.getpid(),'reason':'Encoded wide camera clips helmet left edge; repair framing only','time':time.time()})
        w.save('status.json',{'state':'wide_framing_repair_running'})
        final=w.OUT/'hybrid-preview.mp4';shutil.copy2(final,w.OUT/'astronaut-preview-v1.mp4')
        retained=w.WORK/'original-wide-frames';retained.mkdir()
        start=__import__('math').ceil((json.loads((w.OUT/'timing.json').read_text())['release_time']+.42)*24)+1
        for frame in range(start,169):shutil.copy2(w.WORK/f'frame-{frame:04d}.png',retained/f'frame-{frame:04d}.png')
        w.run([str(w.BLENDER),'--background','--factory-startup','--threads','4','--python',str(w.HERE/'scene-wide-v2.py')],'wide-repair-blender.log',600)
        w.caption_frames();ff=imageio_ffmpeg.get_ffmpeg_exe()
        w.run([ff,'-y','-v','error','-framerate','24','-start_number','1','-i',str(w.WORK/'captioned/frame-%04d.png'),'-i',str(w.OUT/'preview-narration.wav'),'-frames:v','168','-map','0:v','-map','1:a','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-t','7','-movflags','+faststart',str(final)],'repair-encode.log',30)
        w.run([ff,'-v','error','-xerror','-i',str(final),'-progress',str(w.WORK/'repair-decode.txt'),'-f','null','-'],'repair-decode.log',30)
        counts=[int(x.split('=')[1]) for x in (w.WORK/'repair-decode.txt').read_text().splitlines() if x.startswith('frame=')]
        if not counts or counts[-1]!=168:raise RuntimeError('Incomplete repaired decode')
        w.run([ff,'-y','-v','error','-i',str(final),'-vf','fps=1,scale=180:320,tile=4x2','-frames:v','1',str(w.OUT/'encoded-sheet-v2.jpg')],'repair-sheet.log',30)
        w.save('encoded-v2.json',{'sha256':hashlib.sha256(final.read_bytes()).hexdigest(),'frames':168,'duration':7,'revision':'wide framing only','audio_source_sha256':hashlib.sha256((w.OUT/'preview-narration.wav').read_bytes()).hexdigest()})
        w.save('status.json',{'state':'render_complete_wide_v2','time':time.time()})
        print('Repaired wide-shot preview completed.')
    except Exception as exc:
        w.save('status.json',{'state':'repair_failed','error':str(exc)});raise
    finally:(w.WORK/'active.lock').unlink(missing_ok=True)

if __name__=='__main__':main()
