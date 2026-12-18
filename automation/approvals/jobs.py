"""Finite local background jobs, no agent loop or executable model output."""
from pathlib import Path
import json,os,subprocess,sys,time,traceback
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent
PY=ROOT.parent/'clipflow/.venv/Scripts/python.exe';FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
STATE=ROOT/'automation/daily/local-runtime'
def save(p,d):
    temp=p.with_suffix('.tmp');temp.write_text(json.dumps(d,indent=2));temp.replace(p)
def launch(kind,target=''):
    if kind not in ('draft','review','approved_review','connection'):raise ValueError('Unsupported job')
    import hashlib
    key=hashlib.sha256((kind+target).encode()).hexdigest()[:20]
    record=STATE/('job-'+key+'.json')
    if record.exists():return False
    queue=STATE/'queued-helper.json'
    if queue.exists():
        previous=json.loads(queue.read_text());old=Path(previous['record'])
        if old.exists() and json.loads(old.read_text()).get('state') in ('launch_requested','running'):return False
    save(record,{'kind':kind,'target':target,'state':'launch_requested','time':time.time()})
    save(queue,{'kind':kind,'target':target,'record':str(record)})
    subprocess.run(['powershell.exe','-NoProfile','-WindowStyle','Hidden','-Command',"Start-ScheduledTask -TaskName 'CipherStudio Local Helper'"],check=True,timeout=15,creationflags=FLAGS,capture_output=True)
    return True
if __name__=='__main__':
    if sys.argv[1:]==['--queued']:
        queued=json.loads((STATE/'queued-helper.json').read_text());mode='--supervise';kind=queued['kind'];target=queued['target'];record=Path(queued['record'])
    else:mode,kind,target,record=sys.argv[1:];record=Path(record)
    if mode=='--supervise':
        save(record,{'state':'running','kind':kind,'time':time.time()})
        log=record.with_suffix('.log').open('ab')
        process=subprocess.Popen([str(PY),'-B',__file__,'--work',kind,target,str(record)],creationflags=FLAGS,stdout=log,stderr=log)
        try:process.wait(timeout=650)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,creationflags=FLAGS,timeout=15)
            save(record,{'state':'held','reason':'Bounded local job exceeded650s','kind':kind})
    else:
        try:
            if kind=='draft':
                from proposals import draft
                result=draft()
            elif kind=='review':
                from reviewer import review
                result=review(Path(target))
            elif kind=='approved_review':
                import importlib.util
                sys.path.insert(0,str(ROOT/'automation/approved-topics'))
                spec=importlib.util.spec_from_file_location('finite_topic_reviewer',ROOT/'automation/approved-topics/reviewer.py')
                mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
                result=mod.review(Path(target))
            elif kind=='connection':
                import importlib.util
                spec=importlib.util.spec_from_file_location('connection_uploader',ROOT/'automation/uploader/upload.py');up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
                cfg,token=up.youtube_token()
                if up.youtube_identity(token)['id']!=cfg['id']:raise ValueError('YouTube destination changed')
                up.instagram_identity(up.credential('instagram'))
                result={'state':'healthy','checked_at':time.time(),'youtube_matches':True,'instagram_matches':True}
                save(STATE/'connection-hold.json',result)
            else:raise ValueError('Unknown job')
            save(record,{'state':'complete','result':result,'kind':kind,'time':time.time()})
        except Exception as exc:
            save(record,{'state':'held','error':str(exc),'kind':kind,'time':time.time()});traceback.print_exc();sys.exit(1)
