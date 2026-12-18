"""Finite commissioned-scene QA. No vision-model approval, paid service or upload."""
from pathlib import Path
import importlib.util,math,subprocess,json,sys
from contract import PROJECT,HERE,load,sha,save,validate_production
from numeric import validate as numeric
def review(runpath):
 runpath=Path(runpath).resolve();runpath.relative_to(PROJECT/'automation/daily/runs')
 run=load(runpath)
 if run.get('state')!='rendered' or run.get('mechanism')!='approved-four-v1':raise ValueError('Rendered commissioned job required')
 prod=Path(run['worker']).parent;story,status=validate_production(prod,run)
 work=prod/'work/v1';out=prod/'outputs/v1';folder=prod/'review/v1';plan=load(work/'timing.json')
 cursor=0.
 for shot,beat in zip(plan['shots'],story['beats'],strict=True):
  if shot['id']!=beat['id'] or not all(type(shot[k]) in (int,float) and math.isfinite(shot[k]) for k in ('start','end')) or abs(shot['start']-cursor)>1e-7 or shot['end']<=shot['start']:raise ValueError('Invalid continuous measured timing')
  cursor=shot['end']
 if not math.isfinite(plan['duration']) or abs(cursor-plan['duration'])>1e-7:raise ValueError('Timing duration mismatch')
 expected=round(plan['duration']*24);geometry=load(work/'geometry-review.json')
 if geometry.get('result')!='ok' or geometry.get('frames')!=expected or any(s.get('violations') for s in geometry['shots']):raise ValueError('Complete source framing check missing')
 if [s['text'] for s in plan['shots']]!=[b['text'] for b in story['beats']]:raise ValueError('Narration timing script mismatch')
 checks=load(out/'speech-review.json')
 if len(checks)!=len(story['beats']) or any(s.get('passed') is not True or s.get('similarity',0)<.78 or s.get('ending_present') is not True or not all(s.get('critical_numbers',{}).values()) or not all(s.get('critical_names',{}).values()) for s in checks):raise ValueError('Speech coverage/critical numbers or names failed')
 audio=load(out/'audio-review.json')
 if audio.get('clipped_samples')!=0 or not -30<audio.get('peak_dbfs',1)<-1:raise ValueError('Audio technical check failed')
 motion=numeric(prod,load(PROJECT/'approved-v3/assets/rig.json'),run['topic_id'],plan)
 manifest=load(run['upload_job']);video=Path(manifest['video']);digest=sha(video)
 if digest!=run['sha256'] or digest!=manifest['sha256'] or manifest['platforms']!=story['metadata']['platforms']:raise ValueError('Video/destination digest mismatch')
 for field in ('title','instagram_caption','contains_synthetic_media','made_for_kids','paid_promotion'):
  wanted=story['metadata'].get(field,{'contains_synthetic_media':True,'made_for_kids':False,'paid_promotion':False}.get(field))
  if manifest.get(field)!=wanted:raise ValueError('Metadata changed: '+field)
 chapters=load(out/'youtube-chapters.json');block='\n\nChapters:\n'+'\n'.join(f"{c['start']} {c['title']}" for c in chapters) if chapters else ''
 if manifest['youtube_description']!=story['metadata']['youtube_description']+block:raise ValueError('Description changed')
 if story['format']=='longform' and len(chapters)<3:raise ValueError('Missing measured chapters')
 import imageio_ffmpeg
 reader=imageio_ffmpeg.read_frames(str(video))
 try:meta=next(reader)
 finally:reader.close()
 if tuple(meta['size'])!=(story['width'],story['height']) or abs(meta['fps']-24)>.001:raise ValueError('Encoded dimensions/frame rate changed')
 ff=imageio_ffmpeg.get_ffmpeg_exe();flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 def command(args,timeout=180):subprocess.run([ff,*map(str,args)],cwd=work,check=True,timeout=timeout,creationflags=flags,capture_output=True)
 progress=work/'final-decode.txt';command(['-v','error','-xerror','-i',video,'-progress',progress,'-f','null','-'])
 counts=[int(line.split('=')[1]) for line in progress.read_text().splitlines() if line.startswith('frame=')]
 if not counts or counts[-1]!=expected:raise ValueError('Delivery full decode failed')
 command(['-v','error','-framerate','24','-i',work/'captioned/frame-%04d.png','-i',video,'-filter_complex','[0:v]format=yuv420p,setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];[a][b]psnr=stats_file=final-fidelity.txt','-frames:v',expected,'-f','null','-'],300)
 values=[float(dict(x.split(':',1) for x in line.split() if ':' in x)['psnr_avg']) for line in (work/'final-fidelity.txt').read_text().splitlines()]
 if len(values)!=expected or any(math.isnan(v) or v==-math.inf for v in values) or min(values)<36:raise ValueError('Encoded/source fidelity failed')
 spec=importlib.util.spec_from_file_location('approved_topic_uploader',PROJECT/'automation/uploader/upload.py');up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
 up.validate(dict(manifest,approved=True),approved=True)
 report=load(run['review']);report.update(status='passed_commissioned_finite_scene',upload_approved=True,sha256=digest,metadata_sha256=up.reviewed_metadata_digest(manifest),
  evidence={'commissioned_review':status['review'],'all_frame_numeric':motion,'decoded_frames':expected,'minimum_encoded_source_psnr_db':min(values),'source_geometry':str(work/'geometry-review.json')},
  direct_listening=False,limits=['Four exact human-approved scripts and commissioned native layouts only','No general creative critic or vision-model release approval','ASR and objective audio checks; no direct listening or popularity prediction'])
 if story['format']=='longform':
  from thumbnail import make
  frame=folder/'thumbnail-source.png';command(['-y','-v','error','-ss',(plan['shots'][3]['start']+plan['shots'][3]['end'])/2,'-i',video,'-frames:v','1',frame],25)
  report['youtube_thumbnail']=make(run['topic_id'],frame,out/'youtube-thumbnail.jpg')
 save(folder/'local-review.json',report);manifest['approved']=True;save(run['upload_job'],manifest);save(run['review'],report);run.update(state='reviewed_ready',approved=True);save(runpath,run)
 return {'state':'reviewed_ready','sha256':digest}
