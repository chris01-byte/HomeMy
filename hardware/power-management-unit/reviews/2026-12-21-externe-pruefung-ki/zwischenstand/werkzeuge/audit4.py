"""Dritter Prüflauf: Kommen in den Ausgaben Zeilen vor, die mit einem relativen Repo-Pfad beginnen, der nicht im Prüfpaket liegt?"""
import json,re,glob,os,subprocess
base='~/.claude/projects/-home-user-HomeMy/1139ac23-fc0a-56ae-ad83-fad61495a933/subagents/workflows/'
P='P/'
repo=set(subprocess.run(['git','-C','REPO','ls-files'],capture_output=True,text=True).stdout.split('\n'))
paket=set()
for d,_,fs in os.walk(P):
    for f in fs: paket.add(os.path.relpath(os.path.join(d,f),P))
nur=set(x for x in repo if x and x not in paket)
print('Repo',len(repo),'Paket',len(paket),'nur im Repo',len(nur))
pat=re.compile(r'^(?:\./)?((?:src|docs|contracts|integration|hardware|context|firmware|deployment|tests|tools|reviews)/[^\s:]+?\.[a-z0-9_]+)(?=[:\s]|$)',re.M)
for r in sorted(os.listdir(base)):
    for f in sorted(glob.glob(base+r+'/*.jsonl')):
        if f.endswith('journal.jsonl'): continue
        lab=None; hits={}
        for i,l in enumerate(open(f)):
            try: d=json.loads(l)
            except Exception: continue
            c=(d.get('message') or {}).get('content')
            if lab is None:
                s=c if isinstance(c,str) else json.dumps(c or '')
                k=re.search(r'(zusatz_[A-Z]\d\d|bereich_[A-Za-z0-9]+|NEU\d|Z[PT]\d+[abc]?)',s)
                if k: lab=k.group(1)
            if isinstance(c,list):
                for x in c:
                    if x.get('type')=='tool_result':
                        t=x.get('content'); t=t if isinstance(t,str) else ' '.join(y.get('text','') for y in (t or []) if isinstance(y,dict))
                        for m in pat.finditer(t):
                            if m.group(1) in nur: hits.setdefault(i,set()).add(m.group(1))
        if hits:
            print(r[-7:],lab,os.path.basename(f)[:14],{k:sorted(v)[:4]+['…%d'%len(v)] for k,v in list(hits.items())[:6]})
