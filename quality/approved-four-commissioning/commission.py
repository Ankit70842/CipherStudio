"""Record this session's actual creative setup review and prepare authorized future jobs."""
from pathlib import Path
import json,sys,hashlib
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2];TASK=Path(__file__).parent;SOURCE=ROOT/'automation/approved-topics';sys.path.insert(0,str(SOURCE))
from contract import TOPICS,FILES,sha,load,save,approved
from numeric import validate
assets=load(TASK/'asset-baseline.json')
for path,digest in assets.items():
 if sha(ROOT/path)!=digest:raise ValueError('Canonical asset changed: '+path)
topics={}
for topic in TOPICS:
 r,d=approved(topic);proof=TASK/'proofs/v6'/topic;geometry=load(proof/'work/v1/geometry-review.json')
 if geometry['result']!='ok' or len(geometry['shots'])!=len(d['narration']):raise ValueError('Final source check failed')
 numeric=validate(SOURCE,load(ROOT/'approved-v3/assets/rig.json'),topic,load(proof/'work/v1/timing.json'))
 topics[topic]={'script_sha256':r['script_sha256'],'format':d['format'],'final_geometry':str(proof/'work/v1/geometry-review.json'),'numeric':numeric}
evidence=load(TASK/'proof-decodes.json')
if sum(x['frames'] for x in evidence)!=936 or not all(x['full_decode'] for x in evidence):raise ValueError('Encoded proof coverage missing')
report={'state':'accepted_for_four_exact_native_scene_productions','reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
 'owner_start_statement':'Produce and start uploading','topics':topics,'asset_sha256':assets,'source_sha256':{n:sha(SOURCE/n) for n in FILES},
 'actual_review':['All four encoded v3 topic/beat overviews','12 encoded samples across Spider-Man stopping/palm-web continuity','12 encoded samples of v4 Earth stop/retained velocity/gravity diagram','Long-form encoded v5 text-layout montage covering every beat','Final v6 every-frame framing and source samples of corrected Moscow/Palace label spacing','Final fixed thumbnail typography/overflow/crop layouts'],
 'corrections':['Kilo binding/run path and global speech list repaired','Launch gate and exact commissioned source/approval validation added','Wrong/missing numeric values and named entities hold speech review','Zanzibar 11 beats matched to all approved paragraphs','Earth tangent/radial visibility corrected','Retreat arrow reversed and depleted supplies/causal history cards added','History text enlarged/wrapped; overlapping old place labels moved','Thumbnail text overflow and cropped background labels repaired'],
 'tests':{'new_contract':10,'physics':5,'daily_regressions':55,'approval_suite':'52/53 passed on host; one transient socket abort; that exact host-rejection case subsequently passed in isolation'},
 'limits':['Silent accelerated proofs only; no new full narration or full production encoded review yet','Latest long-form spacing repairs inspected as source stills; unchanged animation verified in earlier encoded proofs; future release must pass every-frame encoded/source fidelity','Projected frontal actor and stylized schematic props, not a complete physical or historical reconstruction','No direct continuous playback/listening or popularity prediction; no universal scene generation','No upload permission from setup review alone; each exact full encoded job must pass local QA and all publishing gates']}
save(TASK/'codex-review.json',report)
commission={'state':'commissioned','topics':topics,'source_sha256':report['source_sha256'],'asset_sha256':assets,
 'qa_sha256':{n:sha(SOURCE/n) for n in ('contract.py','factory.py','reviewer.py','numeric.py')},'review':str(TASK/'codex-review.json'),'scope':'Four exact approved scripts/native scenes only; no vision-model release authority'}
save(SOURCE/'commissioning.json',commission)
from factory import prepare
jobs=prepare('2026-12-01');save(TASK/'production-queue.json',jobs)
registry_path=ROOT/'automation/approvals/approved-script-registry.json';registry=load(registry_path)
for i,topic in enumerate(TOPICS):
 registry['scripts'][topic].update(scene_commissioned=True,production_ready=True,state='queued_for_production',production_date='2026-12-01',production_slot=f'{i+1:02}',commissioning=str(SOURCE/'commissioning.json'))
save(registry_path,registry)
print(json.dumps(jobs,indent=2))
