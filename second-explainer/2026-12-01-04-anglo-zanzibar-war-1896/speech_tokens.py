"""Exact compounds/numeric spelling aliases for approved scripts.
Only identical numeric values are expanded; raw recognition and timing audit stay. INR0."""
import re
def critical_numbers_present(words,script):
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    authored=[norm(w) for w in script.split()];heard=[norm(w['text']) for w in words]
    aliases={'1812':'eighteentwelve','1896':'eighteenninetysix','1890':'eighteenninety','27':'twentyseventh','27th':'twentyseventh','38':'thirtyeight','45':'fortyfive','9':'nine'}
    def contains(tokens,phrase):
        # Word boundaries matter: nine is not ninety; 1890 is not 1896.
        for i in range(len(tokens)):
            for n in range(1,4):
                if ''.join(tokens[i:i+n])==phrase:return True
        return False
    return {value:contains(heard,phrase) for value,phrase in aliases.items() if contains(authored,phrase)}
def join_exact_compounds(words,script):
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    aliases={'1812':['eighteen','twelve'],'1896':['eighteen','ninety-six'],'1890':['eighteen','ninety'],'27':['twenty-seventh'],'27th':['twenty-seventh'],'38':['thirty-eight'],'45':['forty-five'],'9':['nine']}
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
