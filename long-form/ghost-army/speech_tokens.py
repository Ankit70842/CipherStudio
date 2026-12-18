"""Exact compounds/numeric spelling aliases for this approved historical script.
Only identical numeric values are expanded; raw recognition and timing audit stay.
"""
import re
def critical_numbers_present(words,script):
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    authored=norm(script);heard=norm(' '.join(w['text'] for w in words))
    return {value:phrase in heard for value,phrase in {'1944':'nineteenfortyfour','1945':'nineteenfortyfive','23rd':'twentythird','1100':'elevenhundred'}.items() if phrase in authored}
def join_exact_compounds(words,script):
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    aliases={'1944':['nineteen','forty-four'],'1945':['nineteen','forty-five'],'23rd':['twenty-third'],'1100':['eleven','hundred']}
    expected={norm(w) for w in script.split() if len(norm(w))>=5};expanded=[];audit=[]
    for word in words:
        target=aliases.get(norm(word['text']))
        if target and all(norm(w) in {norm(s) for s in script.split()} for w in target):
            n=len(target);span=word['end']-word['start']
            group=[dict(text=t,start=word['start']+span*i/n,end=word['start']+span*(i+1)/n) for i,t in enumerate(target)]
            expanded+=group;audit.append(dict(original=word,exact_numeric_alias=target,timing_subdivision_estimated=True))
        else:expanded.append(dict(word))
    out=[];i=0
    while i<len(expanded):
        count=1
        for n in (3,2):
            group=expanded[i:i+n]
            if len(group)!=n or any(b['start']-a['end']>.18 for a,b in zip(group,group[1:])):continue
            if ''.join(norm(w['text']) for w in group) in expected:count=n;break
        if count>1:
            group=expanded[i:i+count];merged=dict(group[0],text=''.join(norm(w['text']) for w in group),end=group[-1]['end']);out.append(merged);audit.append(dict(original=group,joined=merged))
        else:out.append(expanded[i])
        i+=count
    return out,audit
