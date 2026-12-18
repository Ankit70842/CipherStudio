"""Plain-text next-ten intake. No approval, model calls, paths or production."""
import html,json
from pathlib import Path
QUEUE_FILE=Path(__file__).with_name('content_queue.json');MAX_QUEUE=10;MAX_TOPIC_LEN=160;MAX_SCRIPT_LEN=20000;MAX_TOTAL_HTTP=262144

def _initial_rows():return [dict(number=i+1,format='short' if i%2==0 else 'longform',topic='',script='',request_local_draft=True,state='awaiting_topic',approved=False) for i in range(10)]
def _validated(rows):
 if not isinstance(rows,list) or len(rows)>10:raise ValueError('Maximum 10 rows required')
 out=[];counts={'short':0,'longform':0}
 for i,r in enumerate(rows):
  if not isinstance(r,dict):raise ValueError('Row must be an object')
  fmt=r.get('format')
  if fmt not in counts:raise ValueError('Invalid format')
  counts[fmt]+=1
  if counts[fmt]>5:raise ValueError('Maximum 5 short and 5 long-form')
  if r.get('approved') is True or r.get('state')=='approved':raise ValueError('Intake cannot approve scripts')
  topic,script=r.get('topic',''),r.get('script','')
  if not isinstance(topic,str) or len(topic)>160:raise ValueError('Topic exceeds 160 characters or is invalid')
  if not isinstance(script,str) or len(script)>20000:raise ValueError('Script exceeds 20000 characters or is invalid')
  if script.strip() and not topic.strip():raise ValueError('Script requires a topic')
  if type(r.get('request_local_draft',False)) is not bool:raise ValueError('Draft flag must be boolean')
  topic=topic.strip();script=script.strip();state='awaiting_topic' if not topic else 'awaiting_approval' if script else 'awaiting_script'
  out.append(dict(number=i+1,format=fmt,topic=topic,script=script,request_local_draft=r.get('request_local_draft',False),state=state,approved=False))
 if len(json.dumps(out).encode())>MAX_TOTAL_HTTP:raise ValueError('Submission too large')
 return out

def get_rows():
 if not QUEUE_FILE.exists():return _initial_rows()
 rows=_validated(json.loads(QUEUE_FILE.read_text(encoding='utf-8')))
 from script_approvals import approved_record
 for row in rows:
  record=approved_record(row['topic'],row['format'],row['script'])
  row['script_approved']=record is not None
  row['production_queued']=bool(record and record.get('scene_commissioned') is True and record.get('state')=='queued_for_production')
  if record:row['approval_id']=record['id']
 return rows
def submit_queue(data):
 if not isinstance(data,dict):raise ValueError('Invalid submission')
 rows=_validated(data.get('rows'));tmp=QUEUE_FILE.with_suffix('.tmp');tmp.write_text(json.dumps(rows,indent=2),encoding='utf-8');tmp.replace(QUEUE_FILE)
 return {'ok':True,'count':len(rows)}
def clear_queue():QUEUE_FILE.unlink(missing_ok=True)
def render_queue_html(rows):
 esc=html.escape;out=['<article><h2>Next 10 topics/scripts</h2><p>Intake only. Topic/source and scene checks, then exact script approval, are required before generation. A draft request does not mean a script has been written.</p>']
 for r in rows:
  label='Script approved; production queued' if r.get('production_queued') else 'Script approved; scene validation pending' if r.get('script_approved') else {'awaiting_topic':'Awaiting topic','awaiting_script':'Awaiting script','awaiting_approval':'Awaiting source/scene validation'}[r['state']]
  out.append('<p>'+esc(str(r['number']))+' Â· '+('Short' if r['format']=='short' else 'Long-form')+' Â· '+esc(r['topic'] or '(blank)')+' Â· '+label+'</p>')
 return ''.join(out)+'</article>'
def render_queue_form(rows):
 esc=html.escape;out=['<article><h2>Save next-ten topics and scripts</h2><form method="post" action="/queue"><input type="hidden" name="token" value="{TOKEN}">']
 for i,r in enumerate(rows):
  fmt=r['format'];label='Short' if fmt=='short' else 'Long-form'
  out.append(f'<details><summary>{i+1}. {label}</summary><input type="hidden" name="rows[{i}][format]" value="{fmt}"><label>Topic</label><input name="rows[{i}][topic]" maxlength="160" value="{esc(r["topic"],quote=True)}"><label>Script (plain narration; leave blank to request a draft)</label><textarea name="rows[{i}][script]" maxlength="20000">{esc(r["script"])}</textarea><label><input type="checkbox" name="rows[{i}][request_local_draft]" '+('checked' if r['request_local_draft'] else '')+'> Request local draft after topic/source support is ready</label></details>')
 return ''.join(out)+'<button>Save intake (does not approve or generate)</button></form></article>'
