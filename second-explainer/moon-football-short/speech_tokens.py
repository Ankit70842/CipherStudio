"""Exact ASR compound-word joining, with original timing and audit evidence.
Never supplies absent words or accepts approximate substitutions.
"""
import re
def join_exact_compounds(words,script):
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    expected={norm(w) for w in script.split() if len(norm(w))>=5}
    out=[];audit=[];i=0
    while i<len(words):
        count=1
        for n in (3,2):
            group=words[i:i+n]
            if len(group)!=n:continue
            if any(b['start']-a['end']>.18 for a,b in zip(group,group[1:])):continue
            text=''.join(norm(w['text']) for w in group)
            if text in expected:
                count=n;break
        if count>1:
            group=words[i:i+count];joined=dict(group[0],text=''.join(norm(w['text']) for w in group),end=group[-1]['end'])
            audit.append(dict(original=group,joined=joined));out.append(joined)
        else:out.append(dict(words[i]))
        i+=count
    return out,audit
