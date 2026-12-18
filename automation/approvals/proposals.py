"""Source-bounded script drafts from a local model; no executable model output."""
from pathlib import Path
import hashlib,json,re,sys,time,uuid
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
DATA=HERE/'data';DATA.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'automation/local-model'))
from client import LocalModel,Busy
IDS=['hook','outcome','contact','forces','mass','release','coast','finish']

def save(p,d):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2));tmp.replace(p)
def digest(d):
    fields={k:d[k] for k in ('topic_id','question','mechanism','beats','source','facts','bounds')}
    return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()
def validate(beats):
    if not isinstance(beats,list) or len(beats)!=8:raise ValueError('Eight short narration beats required')
    texts=[b.get('text') if isinstance(b,dict) else b if isinstance(b,str) else None for b in beats]
    if any(not isinstance(t,str) or not t.strip() or len(t)>260 for t in texts):raise ValueError('Invalid narration beat')
    count=len(' '.join(texts).split())
    if not 65<=count<=135:raise ValueError('Draft should contain65-135 words')
    if re.search(r'\d',' '.join(texts)):raise ValueError('Unverified numeric claim in draft')
    if any(x in ' '.join(texts).lower() for x in ('guaranteed','always safe','buy now','subscribe')):raise ValueError('Unsupported claim or promotional copy')
    return [{'id':name,'text':t.strip()} for name,t in zip(IDS,texts)]

def draft():
    for p in DATA.glob('*.json'):
        d=json.loads(p.read_text())
        if d.get('state')=='awaiting_owner_approval':return {'existing_proposal':d['id']}
    completed={json.loads(p.read_text()).get('topic_id'):True for p in DATA.glob('*.json')}
    for p in (ROOT/'automation/daily/runs').glob('*/*/run.json'):
        d=json.loads(p.read_text());completed[d.get('topic_id')]=True
    catalog=json.loads((HERE/'catalog.json').read_text())['topics']
    topic=next((t for t in catalog if t['id'] not in completed),None)
    if not topic:raise ValueError('Supported source-backed topic catalog exhausted; no automatic repeats')
    system='You write calm, natural, original short science narration. You have no tools. Use ONLY the supplied facts and bounds. Do not add measurements, new causes or guarantees. Return one JSON object with beats: eight objects each containing text. No other keys are needed. Do not say an object wants to move. Avoid unqualified only, never, or no force claims. Mention ignored friction explicitly when it matters; gravity acts downward after the ball leaves the tray.'
    prompt=json.dumps({'question':topic['question'],'verified_facts':topic['facts'],'boundaries':topic['bounds'],'eight_visual_beats_in_order':topic['shot_beats'],'requirements':'65-135 spoken words total,8 beats,short conversational sentences,first beat asks the supplied question,no numerals,no copied reference wording,no CTA or product promotion.'})
    with LocalModel() as model:answer,stats=model.ask(system,prompt,max_tokens=1500)
    save(HERE/'last-draft-response.json',{'answer':answer,'stats':stats})
    beats=validate(answer.get('beats'))
    d={k:topic[k] for k in ('question','mechanism','source','facts','bounds')}
    d.update(id=uuid.uuid4().hex,topic_id=topic['id'],beats=beats,state='awaiting_owner_approval',created_at=time.time(),local_model=stats,approved=False)
    d['content_sha256']=digest(d);save(DATA/(d['id']+'.json'),d)
    return {'proposal':d['id'],'state':d['state']}

if __name__=='__main__':
    try:result=draft();save(HERE/'last-draft.json',result);print(json.dumps(result))
    except Exception as exc:
        save(HERE/'last-draft.json',{'state':'held','error':str(exc),'time':time.time()});raise
