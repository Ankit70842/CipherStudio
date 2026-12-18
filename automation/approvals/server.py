"""Loopback-only human topic/script approval page. No models or agents in server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime, timedelta, timezone
import hashlib, hmac, html, json, os, re, secrets, sys, time, urllib.parse, threading
ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'automation/daily'))
from proposals import digest, validate, save, DATA
from script_review import review_script
import schedule_policy as sp
import content_queue as cq
BUILD=hashlib.sha256(Path(__file__).read_bytes()+Path(cq.__file__).read_bytes()+Path(sp.__file__).read_bytes()).hexdigest()
PORT = 8766
IST = timezone(timedelta(hours=5, minutes=30))
TOKEN = secrets.token_urlsafe(32)
DECISION_LOCK = threading.Lock()
STYLE = 'body{font:17px system-ui;background:#102431;color:#eef2e9;margin:0}main{max-width:880px;margin:auto;padding:32px}article{background:#1b3542;padding:24px;border-radius:18px;margin:20px 0}textarea,input,select{box-sizing:border-box;width:100%;padding:12px;margin:8px 0;background:#0c202a;color:#eef2e9;border:1px solid #60808c;border-radius:8px;font:inherit}textarea{min-height:270px}button{padding:13px 20px;border:0;border-radius:9px;background:#57d4d5;color:#102431;font-weight:bold;cursor:pointer;margin:8px}a{color:#79dedf}small{color:#b8cbd1}h1{font-size:30px}.muted{color:#b8cbd1}label{display:block;margin-top:14px}table{width:100%;border-collapse:collapse;font-size:14px}th,td{padding:8px;border-bottom:1px solid #304048;text-align:left}th{border-bottom:1px solid #60808c}details{margin:8px 0}summary{cursor:pointer}'

def page(body):
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CipherStudio approvals</title><style>' + STYLE + '</style><main>' + body + '</main>').encode()

def proposals():
    return sorted([json.loads(p.read_text()) for p in DATA.glob('*.json')], key=lambda x: x.get('created_at', 0), reverse=True)

RULE_DESCRIPTIONS = {
    'hook_missing_question_mark': 'Hook has no question mark',
    'beat_exceeds_35_words': 'Paragraph over 35 words',
    'sentence_exceeds_22_words': 'Sentence over 22 words',
    'repetitive_opening_three_words': 'Same opening three words repeat',
    'anthropomorphic_phrase': 'Object described as wanting',
    'absolute_claim_term': 'Absolute term (always/never/only)'
}

def writing_checks(beats):
    esc = html.escape
    try:
        issues = review_script(beats)
    except ValueError:
        return '<details open><summary>Writing checks</summary><p class="muted">Writing checks could not be computed from the saved draft. This is not approval or a readiness result.</p></details>'
    out = ['<details open><summary>Writing checks</summary><p class="muted">Editorial hints only — not factual or audio verification and not release approval.</p>']
    if not issues:
        out.append('<p>No editorial hints were flagged. This does not mean the script is approved, passed or ready for release.</p>')
    else:
        out.append('<ul>')
        for it in issues:
            out.append('<li>' + esc(RULE_DESCRIPTIONS.get(it['rule'], it['rule'])) + ' · ' + esc(str(it['beat'])) + ' · "' + esc(str(it['evidence'])) + '"</li>')
        out.append('</ul>')
    out.append('</details>')
    return ''.join(out)

def snapshot():
    today = datetime.now(IST).date().isoformat()
    settings = json.loads((ROOT / 'automation/daily/settings.json').read_text())
    runs = []
    for p in (ROOT / 'automation/daily/runs' / today).glob('0[1-4]/run.json'):
        d = json.loads(p.read_text())
        runs.append({'topic': d.get('topic_id'), 'state': d.get('state'), 'slot': d.get('slot')})
    model = ROOT / 'automation/local-model/download-status.json'
    queue_rows = cq.get_rows()
    return {
        'date': today,
        'runs': runs,
        'model': json.loads(model.read_text()) if model.exists() else {'state': 'not_ready'},
        'proposals': proposals(),
        'connection': json.loads((ROOT / 'automation/daily/local-runtime/connection-hold.json').read_text()) if (ROOT / 'automation/daily/local-runtime/connection-hold.json').exists() else {},
        'queue': queue_rows,
        'slots': sp.available_slots(settings, today),
        'slot_windows': {s: sp.window_for_slot(settings, today, s) for s in sp.available_slots(settings, today)},
        'slot_formats': {s: sp.slot_format(settings, today, s) for s in sp.available_slots(settings, today)},
    }

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, body, status=200, ctype='text/html; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}'):
            self.respond(b'Invalid host', 403)
            return
        if self.path == '/health':
            self.respond(json.dumps({'service':'cipher-approvals','ready':True,'build':BUILD}).encode(), ctype='application/json')
            return
        if self.path == '/api/status':
            self.respond(json.dumps(snapshot()).encode(), ctype='application/json')
            return
        if self.path != '/':
            self.respond(b'Not found', 404)
            return

        data = snapshot()
        esc = html.escape
        now = datetime.now(IST)
        reserved = {r['slot'] for r in data['runs']}
        reserved |= {d.get('target_slot') for d in data['proposals'] if d.get('approved') and d.get('target_date') == data['date']}
        available = [slot for slot in data['slots'] if slot not in reserved and now.time() < datetime.strptime(data['slot_windows'][slot]['end'], '%H:%M').time() and data['slot_formats'][slot]=='short']
        default_slot = available[0] if available else (data['slots'][0] if data['slots'] else '01')
        default_date = data['date'] if available else (now.date() + timedelta(days=1)).isoformat()
        settings=json.loads((ROOT/'automation/daily/settings.json').read_text())
        target_reserved={p.parent.name for p in (ROOT/'automation/daily/runs'/default_date).glob('0[1-4]/run.json')}
        target_reserved|={d.get('target_slot') for d in data['proposals'] if d.get('approved') and d.get('target_date')==default_date}
        data['slots']=[slot for slot in sp.available_slots(settings,default_date) if sp.slot_format(settings,default_date,slot)=='short' and slot not in target_reserved and (default_date!=data['date'] or now.time()<datetime.strptime(sp.window_for_slot(settings,default_date,slot)['end'],'%H:%M').time())]
        data['slot_windows']={slot:sp.window_for_slot(settings,default_date,slot) for slot in data['slots']}
        data['slot_formats']={slot:sp.slot_format(settings,default_date,slot) for slot in data['slots']}
        default_slot=(data['slots'][0] if data['slots'] else '') if default_slot not in data['slots'] else default_slot

        body = '<h1>CipherStudio approvals</h1><p>Approve a topic and its exact script. Generation stays held until approval; upload still requires review and the scheduled safety checks.</p>'

        # Today's runs
        body += '<article><h2>Today</h2>'
        labels = {
            'prepared': 'Waiting to generate',
            'rendering': 'Generating',
            'rendered': 'Checking finished video',
            'reviewed_ready': 'Ready for the upload window',
            'upload_launched': 'Uploading / confirming publication',
            'published': 'Published on verified destination(s)',
            'held': 'Held for review'
        }
        for r in data['runs']:
            body += f'<p>{esc(str(r["topic"]))} · slot {esc(r["slot"])} · <b>{esc(labels.get(r["state"], r["state"]))}</b></p>'
        body += '<p class="muted">Local model: ' + esc(str(data['model'].get('state'))) + '. INR 0; no paid or agent fallback.</p></article>'

        # Connection hold
        if data['connection'].get('state') == 'blocked':
            body += '<article><h2>Publishing needs attention</h2>'
            body += '<p>Instagram returned API access blocked. The finished video is retained; neither destination will be started while this connection is held.</p>'
            body += '<p>Check required actions in your existing Meta app or business account using the ClipFlow profile. The exact cause has not been verified.</p>'
            body += '<p class="muted">YouTube proceeds independently if Meta remains blocked (dispatcher handles per-platform).</p>'
            body += '<form method="post" action="/connection"><input type="hidden" name="token" value="' + TOKEN + '"><button>Check publishing connection again</button></form></article>'

        # Approved scripts
        accepted = [d for d in data['proposals'] if d.get('approved')]
        if accepted:
            body += '<article><h2>Approved scripts</h2>'
            for d in accepted:
                label = 'Scheduled' if d.get('state') == 'scheduled_after_owner_approval' else 'Approved; visual setup checks pending'
                body += '<p>' + esc(d['question']) + ' · ' + esc(label) + '</p>'
            body += '</article>'

        # Pending approval
        pending = [d for d in data['proposals'] if d.get('state') == 'awaiting_owner_approval']
        if not pending:
            body += '<article><h2>No script waiting</h2><p>A new source-backed proposal appears when local drafting is ready. An unavailable model, unsupported scene or uncertain review holds work safely.</p></article>'
        for d in pending:
            text = '\n\n'.join(x['text'] for x in d['beats'])
            facts = ''.join('<li>' + esc(x) + '</li>' for x in d['facts'])
            bounds = ''.join('<li>' + esc(x) + '</li>' for x in d['bounds'])
            body += '<article><h2>' + esc(d['question']) + '</h2><p><a target="_blank" rel="noreferrer" href="' + esc(d['source'], quote=True) + '">Factual source</a></p><details><summary>Facts and limits</summary><ul>' + facts + bounds + '</ul></details>'
            body += writing_checks(d['beats'])
            body += '<form method="post" action="/decision"><input type="hidden" name="token" value="' + TOKEN + '"><input type="hidden" name="id" value="' + d['id'] + '"><input type="hidden" name="hash" value="' + d['content_sha256'] + '"><label>Script — edit if needed, retaining eight short paragraphs</label><textarea name="script">' + esc(text) + '</textarea>'
            body += '<label>Publication date (IST)</label><input type="date" name="date" required min="' + data['date'] + '" value="' + default_date + '">'
            body += '<label>Slot</label><select name="slot">'
            for slot in data['slots']:
                if slot in target_reserved:
                    continue
                window = data['slot_windows'].get(slot, {})
                fmt = data['slot_formats'].get(slot, '')
                label = f'{slot} · {window.get("start", "")}–{window.get("end", "")} · {fmt.capitalize()}'
                body += f'<option value="{slot}"{" selected" if slot == default_slot else ""}>{esc(label)}</option>'
            body += '</select>'
            body += '<button name="decision" value="review" formnovalidate>Save & check script</button><button name="decision" value="approve">Approve topic + script</button><button name="decision" value="reject">Reject</button></form></article>'

        # Next 10 intake queue
        body += cq.render_queue_html(data['queue'])
        body += cq.render_queue_form(data['queue']).replace('{TOKEN}', TOKEN)

        body += '<small>This page is local to this laptop. New source-backed topics and scene types must be supported; the program does not invent facts, run model-generated code or silently publish uncertain output.</small>'
        self.respond(page(body))

    def do_POST(self):
        with DECISION_LOCK:
            self.decide()

    def decide(self):
        try:
            if self.path not in ('/decision', '/connection', '/queue'):
                raise ValueError('Unknown action')
            if self.headers.get('Host') not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}'):
                raise ValueError('Invalid host')
            origin = self.headers.get('Origin')
            if origin not in (None, f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}'):
                raise ValueError('Invalid origin')
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= (262144 if self.path == '/queue' else 32768):
                raise ValueError('Invalid request size')
            data = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(size).decode(), keep_blank_values=True).items()}
            if not hmac.compare_digest(data.get('token', ''), TOKEN):
                raise ValueError('Approval token changed; reload page')

            if self.path == '/connection':
                from jobs import launch
                launch('connection', str(time.time_ns()))
                self.send_response(303)
                self.send_header('Location', '/')
                self.end_headers()
                return

            if self.path == '/queue':
                # Parse nested form data for queue
                if any(int(m.group(1))>=10 for key in data if (m:=re.match(r'rows\[(\d+)\]',key))):raise ValueError('Maximum10 intake rows')
                parsed = {k:[v] for k,v in data.items()}
                rows = []
                for i in range(10):
                    fmt = parsed.get(f'rows[{i}][format]', [''])[0]
                    if not fmt:
                        break
                    topic = parsed.get(f'rows[{i}][topic]', [''])[0]
                    script = parsed.get(f'rows[{i}][script]', [''])[0]
                    draft = f'rows[{i}][request_local_draft]' in parsed
                    state = 'awaiting_approval' if (topic.strip() and script.strip()) else 'awaiting_script' if topic.strip() else 'awaiting_topic'
                    rows.append({
                        'format': fmt,
                        'topic': topic,
                        'script': script,
                        'request_local_draft': draft,
                        'state': state,
                        'approved': False
                    })
                cq.submit_queue({'rows': rows})
                self.send_response(303)
                self.send_header('Location', '/')
                self.end_headers()
                return

            identity = data.get('id', '')
            if not re.fullmatch('[0-9a-f]{32}', identity):
                raise ValueError('Invalid proposal')
            path = DATA / (identity + '.json')
            d = json.loads(path.read_text())
            if d.get('state') != 'awaiting_owner_approval' or d['content_sha256'] != data.get('hash'):
                raise ValueError('Proposal changed; reload page')

            if data.get('decision') == 'reject':
                d.update(state='rejected', approved=False)
                save(path, d)
            elif data.get('decision') == 'review':
                beats = validate([{'text': s.strip()} for s in re.split(r'\n\s*\n', data['script'].strip())])
                d.update(beats=beats, state='awaiting_owner_approval', approved=False)
                d['content_sha256'] = digest(d)
                save(path, d)
            elif data.get('decision') == 'approve':
                beats = validate([{'text': s.strip()} for s in re.split(r'\n\s*\n', data['script'].strip())])
                chosen = datetime.strptime(data['date'], '%Y-%m-%d').date()
                now = datetime.now(IST)
                if not now.date() <= chosen <= now.date() + timedelta(days=14):
                    raise ValueError('Choose a current/future date within 14 days')
                slot = data.get('slot')
                settings = json.loads((ROOT / 'automation/daily/settings.json').read_text())
                available = sp.available_slots(settings, chosen.isoformat())
                if slot not in available:
                    raise ValueError('Invalid slot for chosen date')
                if sp.slot_format(settings,chosen.isoformat(),slot)!='short':raise ValueError('This scene supports Shorts only; long-form remains held')
                window=sp.window_for_slot(settings,chosen.isoformat(),slot)
                if chosen==now.date() and now.time()>=datetime.strptime(window['end'],'%H:%M').time():raise ValueError('Missed window; no backfill')
                run = ROOT / 'automation/daily/runs' / chosen.isoformat() / slot / 'run.json'
                if run.exists() or any(p.get('approved') and p.get('id') != identity and p.get('target_date') == chosen.isoformat() and p.get('target_slot') == slot for p in proposals()):
                    raise ValueError('That slot is already reserved; select another')
                d.update(beats=beats, state='owner_approved_pending_scene_validation', approved=True,
                         target_date=chosen.isoformat(), target_slot=slot,
                         approved_at_utc=datetime.now(timezone.utc).isoformat(), approval_origin='human_local_form')
                d['content_sha256'] = digest(d)
                save(path, d)
            else:
                raise ValueError('Choose review, approve or reject')
            self.send_response(303)
            self.send_header('Location', '/')
            self.end_headers()
        except (ValueError, KeyError, FileNotFoundError) as exc:
            self.respond(page('<h1>Not changed</h1><p>' + html.escape(str(exc)) + '</p><a href="/">Back</a>'), 400)

if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
