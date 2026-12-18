"""Materialize the four approved scripts once; no generation or publication here."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import shutil,sys
from contract import HERE,PROJECT,TOPICS,FILES,approved,sha,save,load,validate_production
sys.path.insert(0,str(PROJECT/'automation/daily'))
from schedule_policy import policy
INTRO={
 'spiderman-train-stop':'Could Spider-Man stop a moving train? See how momentum, stopping time and average braking force relate, and where fictional strength enters the story.',
 'earth-stop-spinning':'What if Earth suddenly stopped spinning? A deliberately impossible ground-only stop makes inertia easier to see. Gravity stays on.',
 'napoleon-russia-1812':"Why did Napoleon’s 1812 invasion of Russia fail? Supply problems, Russian resistance and disease weakened the army before winter intensified the disaster.",
 'anglo-zanzibar-war-1896':'Why did the Anglo-Zanzibar War end in under an hour? Follow the succession dispute, British ultimatum and unequal naval firepower in August 1896.'}
CHAPTERS={
 'napoleon-russia-1812':[('opening','Before winter'),('supplies','The supply problem'),('retreat','Moscow and the retreat')],
 'anglo-zanzibar-war-1896':[('opening','The deadline'),('power','Succession and British power'),('outcome','Fighting, timing and consequences')]}
def prepare(date='2026-12-01'):
 now=datetime.now(timezone(timedelta(hours=5,minutes=30)))
 target=datetime.strptime(date,'%Y-%m-%d').date()
 if not now.date()<=target<=now.date()+timedelta(days=14):raise ValueError('Target date outside allowed horizon')
 settings=policy(load(PROJECT/'automation/daily/settings.json'),date)
 status=load(HERE/'commissioning.json')
 if status.get('state')!='commissioned':raise ValueError('Scene commissioning pending')
 result=[]
 for i,topic in enumerate(TOPICS):
  slot=f'{i+1:02}';record,draft=approved(topic);run_dir=PROJECT/'automation/daily/runs'/date/slot
  prod=PROJECT/'second-explainer'/f'{date}-{slot}-{topic}'
  if settings['upload_windows'][slot]['format']!=draft['format']:raise ValueError('Slot format mismatch')
  if (run_dir/'run.json').exists():
   existing=load(run_dir/'run.json')
   if existing.get('topic_id')!=topic:raise ValueError('Reserved slot belongs to another topic')
   validate_production(prod,existing);result.append({'slot':slot,'state':existing['state'],'existing':True});continue
  if prod.exists() or run_dir.exists():raise ValueError('Existing partial directory; inspect rather than overwrite')
  prod.mkdir();run_dir.mkdir(parents=True)
  for name in FILES:shutil.copyfile(HERE/name,prod/name)
  long=draft['format']=='longform';chapters=[dict(id=k,title=v) for k,v in CHAPTERS.get(topic,[])]
  beats=[];counts={}
  for j,text in enumerate(draft['narration']):
   chapter=chapters[0]['id'] if long and j<3 else chapters[1]['id'] if long and j<6 else chapters[2]['id'] if long else 'beat'
   n=counts.get(chapter,0);counts[chapter]=n+1;beats.append({'id':f'{chapter}-{n:02}','text':text})
  disclosure='Original stylized animation with synthetic narration. Illustrative scenes; not archival footage or an exact reconstruction.'
  bounds='\n'.join(draft['bounds']);sources='\n'.join(draft['sources'])
  description=INTRO[topic]+'\n\n'+disclosure+'\n\nScope and assumptions:\n'+bounds+'\n\nSources:\n'+sources
  platforms=['youtube'] if long else ['youtube','instagram']
  metadata={'title':draft['title'],'youtube_description':description,'caption':INTRO[topic],
   'instagram_caption':INTRO[topic]+'\n\n'+disclosure+'\n#ScienceExplained #Curiosity #Animation',
   'platforms':platforms,'youtube_visibility':'public'}
  story={'topic_id':topic,'format':draft['format'],'width':1280 if long else 720,'height':720 if long else 1280,
   'beats':beats,'chapters':chapters,'metadata':metadata,'factual_boundaries':draft['bounds'],'sources':draft['sources']}
  save(prod/'story.json',story);save(prod/'binding.json',{'run_dir':str(run_dir),'seed':2712+i,'chapter_titles':{c['id']:c['title'] for c in chapters}})
  run={'date':date,'slot':slot,'topic_id':topic,'format':draft['format'],'platforms':platforms,'state':'prepared',
   'mechanism':'approved-four-v1','script_accepted':True,'owner_generation_authorized':True,'approved':False,
   'owner_final_review_required':False,'release_authorized_after_passing_review':True,
   'approved_script_sha256':record['script_sha256'],'script_approval':str(PROJECT/f'automation/approvals/approved-scripts/{topic}/approval.json'),
   'story':str(prod/'story.json'),'story_sha256':sha(prod/'story.json'),'binding_sha256':sha(prod/'binding.json'),
   'worker':str(prod/'worker.py'),'worker_status':str(prod/'work/v1/status.json'),'review':str(run_dir/'review.json'),
   'upload_job':str(run_dir/'upload-job.json'),'commissioning':str(HERE/'commissioning.json'),
   'commissioning_sha256':sha(HERE/'commissioning.json'),
   'owner_start_statement':'Produce and start uploading','scope':'Exact approved script; dated plan and all normal launch/release safeguards; no today override'}
  validate_production(prod,run);save(run_dir/'run.json',run);result.append({'slot':slot,'topic':topic,'state':'prepared'})
 return result
if __name__=='__main__':
 import json
 print(json.dumps(prepare(),indent=2))
