"""Materialize only a human-approved script using checked local code templates."""
from pathlib import Path
import hashlib, json, re, shutil, time
from datetime import datetime, timedelta, timezone
from proposals import digest, DATA, save
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'daily'))
import schedule_policy as sp

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SUPPORTED = {'cart-inertia', 'cart-force'}

IST = timezone(timedelta(hours=5, minutes=30))

def _window_end_hour(settings, date_iso, slot):
    """Return the end hour (int) for the given slot's upload window."""
    window = sp.window_for_slot(settings, date_iso, slot)
    if not window:
        return None
    return int(window["end"].split(":")[0])

def _is_short_only_mechanism(mechanism):
    """Return True if mechanism only supports short format."""
    return mechanism in SUPPORTED

def materialize(proposal):
    if proposal.get('approved') is not True or proposal.get('approval_origin') != 'human_local_form':
        raise ValueError('Human topic/script approval required')
    if proposal.get('content_sha256') != digest(proposal):
        raise ValueError('Approved topic/script bytes changed')
    if proposal['mechanism'] not in SUPPORTED:
        raise ValueError('Unsupported mechanism')
    if not re.fullmatch('[a-z0-9-]{1,50}', proposal['topic_id']):
        raise ValueError('Invalid topic identifier')

    status = json.loads((HERE / 'template-status.json').read_text())
    if not status.get(proposal['mechanism'], {}).get('commissioned'):
        raise ValueError('Scene template still needs setup validation')

    date, slot = proposal['target_date'], proposal['target_slot']
    now = datetime.now(IST)
    chosen = datetime.strptime(date, '%Y-%m-%d').date()

    settings = json.loads((ROOT / 'automation/daily/settings.json').read_text())
    available = sp.available_slots(settings, date)
    if slot not in available:
        raise ValueError('Invalid publication slot for this date')

    # Short-only factory must reject longform slots
    fmt = sp.slot_format(settings, date, slot)
    if _is_short_only_mechanism(proposal['mechanism']) and fmt == 'longform':
        raise ValueError('Long-form slot not supported by short-only mechanism')

    if not now.date() <= chosen <= now.date() + timedelta(days=14):
        raise ValueError('Invalid publication date')

    end_time = datetime.strptime(sp.window_for_slot(settings,date,slot)['end'],'%H:%M').time()
    if chosen == now.date() and now.time() >= end_time:
        raise ValueError('Missed window; no backfill')

    run = ROOT / 'automation/daily/runs' / date / slot
    if (run / 'run.json').exists():
        raise ValueError('Publication slot already exists')
    run.mkdir(parents=True, exist_ok=True)

    # Exclusive reservation prevents duplicate materialization from UI/scheduler.
    reservation = run / 'materialization.lock'
    with reservation.open('x') as f:
        f.write(proposal['id'])

    production = ROOT / 'second-explainer' / f"{date}-{slot}-{proposal['topic_id']}"
    production.mkdir(exist_ok=False)
    baseline = ROOT / 'second-explainer/astronaut-ball-recoil'
    for filename in ('helpers.py', 'support.py', 'voice.py'):
        shutil.copy2(baseline / filename, production / filename)
    (production / 'motion.py').write_text((HERE / 'template_motion.py').read_text())
    (production / 'scene.py').write_text((HERE / 'template_scene.py').read_text())
    support = (production / 'support.py').read_text().replace('cipher-astronaut-review-v1.mp4', 'cipher-review-v1.mp4')
    (production / 'support.py').write_text(support)
    worker = (baseline / 'worker.py').read_text().replace(
        "RUN=PROJECT/'automation/daily/runs/2026-11-29/01'",
        "RUN=Path(json.loads((ROOT/'binding.json').read_text())['run_dir'])"
    ).replace("upload-job-astronaut-v1.json", "upload-job.json").replace('cipher-astronaut.mp4', 'cipher-short.mp4')
    worker = worker.replace("'CONTACT REPLAY' if shot['id']!='release' else 'RELEASE DETAIL'", "'DETAIL REPLAY'")
    worker = worker.replace(
        "'limits':['Point-body/massless articulation illustration; relative mass20, arbitrary drawing units','Explicit contact/release replays; force cues only while touching','No direct listening; original source takes/ASR retained']",
        "'limits':json.loads((ROOT/'story.json').read_text())['factual_boundaries']+['Illustrative low-friction diagrams, arbitrary drawing scale','No direct listening; source takes/ASR retained']"
    )
    worker = worker.replace('Astronaut video', 'Cipher video').replace('Astronaut generation', 'Cipher generation')
    (production / 'worker.py').write_text(worker)
    (production / 'binding.json').write_text(json.dumps({'run_dir': str(run)}))
    source = proposal['source']
    question = proposal['question']
    caption = question + '\n\nOriginal illustrative physics animation. AI-assisted animation and synthetic narration.\n\n#Physics #ScienceExplained #Cipher'
    meta = {
        'title': question[:100],
        'caption': caption,
        'instagram_caption': caption,
        'youtube_description': question + '\n\n' + ' '.join(proposal['bounds']) + '\n\nSource: ' + source + '\n\nOriginal illustrative animation; AI-assisted animation and synthetic narration.',
        'platforms': ['youtube', 'instagram'],
        'youtube_visibility': 'public'
    }
    story = {
        'topic_id': proposal['topic_id'],
        'mechanism': proposal['mechanism'],
        'beats': proposal['beats'],
        'narration': '\n\n'.join(b['text'] for b in proposal['beats']),
        'metadata': meta,
        'factual_boundaries': proposal['bounds'],
        'source': source,
        'approved_script_sha256': proposal['content_sha256'],
        'approval': str(DATA / (proposal['id'] + '.json'))
    }
    save(production / 'story.json', story)
    for p in (production / 'work/v1', production / 'outputs/v1/narration-beats', production / 'review/v1'):
        p.mkdir(parents=True, exist_ok=True)
    record = {
        'date': date, 'slot': slot, 'topic_id': proposal['topic_id'], 'format':'short',
        'state': 'prepared', 'script_accepted': True, 'owner_generation_authorized': True,
        'owner_final_review_required': False, 'release_authorized_after_passing_review': True,
        'approved': False, 'story': str(production / 'story.json'),
        'worker': str(production / 'worker.py'), 'worker_status': str(production / 'work/v1/status.json'),
        'review': str(run / 'review.json'), 'script_approval': story['approval'],
        'approved_script_sha256': proposal['content_sha256'], 'mechanism': proposal['mechanism'],
        'updated_at': time.time()
    }
    save(run / 'run.json', record)
    proposal.update(state='scheduled_after_owner_approval', run=str(run / 'run.json'))
    save(DATA / (proposal['id'] + '.json'), proposal)
    return record

def process_approved():
    for path in DATA.glob('*.json'):
        proposal = json.loads(path.read_text())
        if proposal.get('state') == 'owner_approved_pending_scene_validation':
            return materialize(proposal)
    return None