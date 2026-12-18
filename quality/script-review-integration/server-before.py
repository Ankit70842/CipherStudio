"""Loopback-only human topic/script approval page. No models or agents in server."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from datetime import datetime,timedelta,timezone
import hashlib,hmac,html,json,os,re,secrets,sys,time,urllib.parse,threading
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));from proposals import digest,validate,save,DATA
PORT=8766;IST=timezone(timedelta(hours=5,minutes=30))
TOKEN=secrets.token_urlsafe(32)
DECISION_LOCK=threading.Lock()
STYLE='body{font:17px system-ui;background:#102431;color:#eef2e9;margin:0}main{max-width:880px;margin:auto;padding:32px}article{background:#1b3542;padding:24px;border-radius:18px;margin:20px 0}textarea,input,select{box-sizing:border-box;width:100%;padding:12px;margin:8px 0;background:#0c202a;color:#eef2e9;border:1px solid #60808c;border-radius:8px;font:inherit}textarea{min-height:270px}button{padding:13px 20px;border:0;border-radius:9px;background:#57d4d5;color:#102431;font-weight:bold;cursor:pointer;margin:8px}a{color:#79dedf}small{color:#b8cbd1}h1{font-size:30px}.muted{color:#b8cbd1}label{display:block;margin-top:14px}'

def page(body):return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CipherStudio approvals</title><style>'+STYLE+'</style><main>'+body+'</main>').encode()
def proposals():
    return sorted([json.loads(p.read_text()) for p in DATA.glob('*.json')],key=lambda x:x.get('created_at',0),reverse=True)
def snapshot():
    today=datetime.now(IST).date().isoformat();runs=[]
    for p in (ROOT/'automation/daily/runs'/today).glob('0[12]/run.json'):
        d=json.loads(p.read_text());runs.append({'topic':d.get('topic_id'),'state':d.get('state'),'slot':d.get('slot')})
    model=ROOT/'automation/local-model/download-status.json'
    return {'date':today,'runs':runs,'model':json.loads(model.read_text()) if model.exists() else {'state':'not_ready'},'proposals':proposals(),'connection':json.loads((ROOT/'automation/daily/local-runtime/connection-hold.json').read_text()) if (ROOT/'automation/daily/local-runtime/connection-hold.json').exists() else {}}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,body,status=200,ctype='text/html; charset=utf-8'):
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'):
            self.respond(b'Invalid host',403);return
        if self.path=='/health':self.respond(b'{"service":"cipher-approvals","ready":true}',ctype='application/json');return
        if self.path=='/api/status':self.respond(json.dumps(snapshot()).encode(),ctype='application/json');return
        if self.path!='/':self.respond(b'Not found',404);return
        data=snapshot();esc=html.escape
        now=datetime.now(IST);reserved={r['slot'] for r in data['runs']}
        reserved|={d.get('target_slot') for d in data['proposals'] if d.get('approved') and d.get('target_date')==data['date']}
        available=[slot for slot,end in [('01',11),('02',21)] if slot not in reserved and now.hour<end]
        default_slot=available[0] if available else '01';default_date=data['date'] if available else (now.date()+timedelta(days=1)).isoformat()
        body='<h1>CipherStudio approvals</h1><p>Approve a topic and its exact script. Generation stays held until approval; upload still requires review and the scheduled safety checks.</p>'
        body+='<article><h2>Today</h2>'
        labels={'prepared':'Waiting to generate','rendering':'Generating','rendered':'Checking finished video','reviewed_ready':'Ready for the upload window','upload_launched':'Uploading / confirming publication','published':'Published on both accounts','held':'Held for review'}
        for r in data['runs']:body+=f'<p>{esc(str(r["topic"]))} · slot {esc(r["slot"])} · <b>{esc(labels.get(r["state"],r["state"]))}</b></p>'
        body+='<p class="muted">Local model: '+esc(str(data['model'].get('state')))+'. INR 0; no paid or agent fallback.</p></article>'
        if data['connection'].get('state')=='blocked':
            body+='<article><h2>Publishing needs attention</h2><p>Instagram returned API access blocked. The finished video is retained; neither destination will be started while this connection is held.</p><p>Check required actions in your existing Meta app or business account using the ClipFlow profile. The exact cause has not been verified.</p><form method="post" action="/connection"><input type="hidden" name="token" value="'+TOKEN+'"><button>Check publishing connection again</button></form></article>'
        pending=[d for d in data['proposals'] if d.get('state')=='awaiting_owner_approval']
        accepted=[d for d in data['proposals'] if d.get('approved')]
        if accepted:
            body+='<article><h2>Approved scripts</h2>'
            for d in accepted:
                label='Scheduled' if d.get('state')=='scheduled_after_owner_approval' else 'Approved; visual setup checks pending'
                body+='<p>'+esc(d['question'])+' · '+esc(label)+'</p>'
            body+='</article>'
        if not pending:body+='<article><h2>No script waiting</h2><p>A new source-backed proposal appears when local drafting is ready. An unavailable model, unsupported scene or uncertain review holds work safely.</p></article>'
        for d in pending:
            text='\n\n'.join(x['text'] for x in d['beats']);facts=''.join('<li>'+esc(x)+'</li>' for x in d['facts']);bounds=''.join('<li>'+esc(x)+'</li>' for x in d['bounds'])
            body+='<article><h2>'+esc(d['question'])+'</h2><p><a target="_blank" rel="noreferrer" href="'+esc(d['source'],quote=True)+'">Factual source</a></p><details><summary>Facts and limits</summary><ul>'+facts+bounds+'</ul></details>'
            body+='<form method="post" action="/decision"><input type="hidden" name="token" value="'+TOKEN+'"><input type="hidden" name="id" value="'+d['id']+'"><input type="hidden" name="hash" value="'+d['content_sha256']+'"><label>Script — edit if needed, retaining eight short paragraphs</label><textarea name="script">'+esc(text)+'</textarea>'
            body+='<label>Publication date (IST)</label><input type="date" name="date" required min="'+data['date']+'" value="'+default_date+'"><label>Slot</label><select name="slot"><option value="01"'+(' selected' if default_slot=='01' else '')+'>Morning · 05:00–11:00</option><option value="02"'+(' selected' if default_slot=='02' else '')+'>Evening · 17:00–21:00</option></select><button name="decision" value="approve">Approve topic + script</button><button name="decision" value="reject">Reject</button></form></article>'
        body+='<small>This page is local to this laptop. New source-backed topics and scene types must be supported; the program does not invent facts, run model-generated code or silently publish uncertain output.</small>'
        self.respond(page(body))
    def do_POST(self):
        with DECISION_LOCK:self.decide()
    def decide(self):
        try:
            if self.path not in ('/decision','/connection'):raise ValueError('Unknown action')
            if self.headers.get('Host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'):raise ValueError('Invalid host')
            origin=self.headers.get('Origin')
            if origin not in (None,f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):raise ValueError('Invalid origin')
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=32768:raise ValueError('Invalid request size')
            data={k:v[0] for k,v in urllib.parse.parse_qs(self.rfile.read(size).decode()).items()}
            if not hmac.compare_digest(data.get('token',''),TOKEN):raise ValueError('Approval token changed; reload page')
            if self.path=='/connection':
                from jobs import launch
                launch('connection',str(time.time_ns()))
                self.send_response(303);self.send_header('Location','/');self.end_headers();return
            identity=data.get('id','')
            if not re.fullmatch('[0-9a-f]{32}',identity):raise ValueError('Invalid proposal')
            path=DATA/(identity+'.json');d=json.loads(path.read_text())
            if d.get('state')!='awaiting_owner_approval' or d['content_sha256']!=data.get('hash'):raise ValueError('Proposal changed; reload page')
            if data.get('decision')=='reject':d.update(state='rejected',approved=False);save(path,d)
            elif data.get('decision')=='approve':
                beats=validate([{'text':s.strip()} for s in re.split(r'\n\s*\n',data['script'].strip())])
                chosen=datetime.strptime(data['date'],'%Y-%m-%d').date();now=datetime.now(IST)
                if not now.date()<=chosen<=now.date()+timedelta(days=14):raise ValueError('Choose a current/future date within14days')
                slot=data.get('slot')
                if slot not in ('01','02'):raise ValueError('Invalid slot')
                if chosen==now.date() and now.hour>=(11 if slot=='01' else 21):raise ValueError('That upload window has passed; choose a future slot')
                run=ROOT/'automation/daily/runs'/chosen.isoformat()/slot/'run.json'
                if run.exists() or any(p.get('approved') and p.get('id')!=identity and p.get('target_date')==chosen.isoformat() and p.get('target_slot')==slot for p in proposals()):raise ValueError('That slot is already reserved; select another')
                d.update(beats=beats,state='owner_approved_pending_scene_validation',approved=True,target_date=chosen.isoformat(),target_slot=slot,approved_at_utc=datetime.now(timezone.utc).isoformat(),approval_origin='human_local_form')
                d['content_sha256']=digest(d);save(path,d)
            else:raise ValueError('Choose approve or reject')
            self.send_response(303);self.send_header('Location','/');self.end_headers()
        except (ValueError,KeyError,FileNotFoundError) as exc:self.respond(page('<h1>Not changed</h1><p>'+html.escape(str(exc))+'</p><a href="/">Back</a>'),400)

if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
