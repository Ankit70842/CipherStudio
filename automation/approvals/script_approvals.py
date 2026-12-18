"""Read-only display of exact human chat approvals; never grants scene/release approval."""
import hashlib,json
from pathlib import Path
REGISTRY=Path(__file__).with_name('approved-script-registry.json')

def approved_record(topic,format,script):
    if not all(isinstance(v,str) for v in (topic,format,script)):return None
    try:
        data=json.loads(REGISTRY.read_text(encoding='utf-8'))
        if data.get('schema')!='cipher-human-script-approvals-1':return None
        digest=hashlib.sha256(script.encode()).hexdigest()
        for record in data.get('scripts',{}).values():
            if (isinstance(record,dict) and record.get('approved') is True
                    and record.get('approval_origin')=='human_chat'
                    and record.get('owner_statement') and record.get('title')==topic
                    and record.get('format')==format and record.get('script_sha256')==digest):return dict(record)
    except (OSError,ValueError,TypeError,AttributeError):pass
    return None
