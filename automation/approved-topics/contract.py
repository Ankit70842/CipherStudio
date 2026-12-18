"""Fail-closed contract for four finite human-approved productions; no model authority."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parents[1]
FILES=('worker.py','voice.py','support.py','helpers.py','speech_tokens.py','scene.py','actor.py','actor_motion.py','props.py','motion_models.py','thumbnail.py')
TOPICS=('spiderman-train-stop','napoleon-russia-1812','earth-stop-spinning','anglo-zanzibar-war-1896')
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2),encoding='utf-8');tmp.replace(p)
def approved(topic):
 if topic not in TOPICS:raise ValueError('Unsupported finite topic')
 r=load(PROJECT/'automation/approvals/approved-script-registry.json')['scripts'][topic]
 d=load(PROJECT/f'research/selected-four-scripts-2026-11-30/{topic}.json')
 script=Path(r['script_file']).read_text(encoding='utf-8')
 if r.get('approved') is not True or r.get('approval_origin')!='human_chat' or not r.get('owner_statement'):raise ValueError('Human script approval missing')
 if hashlib.sha256(script.encode()).hexdigest()!=r['script_sha256'] or script!='\n\n'.join(d['narration']):raise ValueError('Exact approved narration changed')
 return r,d
def validate_production(prod,run):
 prod=Path(prod).resolve();prod.relative_to(PROJECT/'second-explainer')
 status=load(HERE/'commissioning.json');topic=run['topic_id'];r,d=approved(topic)
 if status.get('state')!='commissioned' or topic not in status['topics']:raise ValueError('Scene commissioning incomplete')
 if run.get('commissioning_sha256')!=sha(HERE/'commissioning.json'):raise ValueError('Commissioning record changed')
 for name,digest in status['qa_sha256'].items():
  if sha(HERE/name)!=digest:raise ValueError('Commissioned QA changed: '+name)
 for name,digest in status['source_sha256'].items():
  if sha(prod/name)!=digest:raise ValueError('Commissioned source changed: '+name)
 for name,digest in status['asset_sha256'].items():
  if sha(PROJECT/name)!=digest:raise ValueError('Canonical asset changed')
 story=load(prod/'story.json');binding=load(prod/'binding.json')
 if [b['text'] for b in story['beats']]!=d['narration'] or story['format']!=d['format'] or story['topic_id']!=topic:raise ValueError('Story differs from exact human approval')
 if run['approved_script_sha256']!=r['script_sha256'] or sha(prod/'story.json')!=run['story_sha256'] or sha(prod/'binding.json')!=run['binding_sha256']:raise ValueError('Run content binding changed')
 if Path(binding['run_dir']).resolve()!=PROJECT/'automation/daily/runs'/run['date']/run['slot']:raise ValueError('Run directory mismatch')
 if (story['width'],story['height'])!=((720,1280) if d['format']=='short' else (1280,720)):raise ValueError('Delivery dimensions changed')
 return story,status
