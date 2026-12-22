"""Zweiter Prüflauf der Mitschriften: Aufrufe ohne ausdrücklichen Ort (dann gilt das Startverzeichnis = gesperrtes Repo)."""
import json,sys,re,glob,os
base='~/.claude/projects/-home-user-HomeMy/1139ac23-fc0a-56ae-ad83-fad61495a933/subagents/workflows/'
runs=sys.argv[1:] or sorted(os.listdir(base))
abs_ok=re.compile(r'/tmp/claude-0|\$A\b|\$\{A\}|\$P\b|\$S\b|\$R\b|\$Q\b|\$D\b|\$W\b|\$T\b')
harm=re.compile(r'^\s*(date|sleep|uptime|nproc|free|df|which|echo|python3 -c|pip|true|ps|pgrep|kill|pkill|curl|wait|until|while|for i in|timeout \d+ curl|export|ulimit|top|command -v|jobs|cat /proc|lscpu|env|printenv|pdftotext -v|ngspice -v|kicad-cli version)')
tot=0
for r in runs:
    for f in sorted(glob.glob(base+r+'/*.jsonl')):
        if f.endswith('journal.jsonl'): continue
        lab=None; use={}; hits=[]
        for i,l in enumerate(open(f)):
            try: d=json.loads(l)
            except Exception: continue
            m=d.get('message') or {}
            c=m.get('content')
            if lab is None:
                s=c if isinstance(c,str) else json.dumps(c or '')
                k=re.search(r'(zusatz_[A-Z]\d\d|bereich_[A-Za-z0-9]+|NEU\d|Z[PT]\d+[abc]?)',s)
                if k: lab=k.group(1)
            if isinstance(c,list):
                for x in c:
                    if x.get('type')=='tool_use':
                        inp=x.get('input') or {}
                        n=x.get('name')
                        if n in('Grep','Glob') and not inp.get('path'):
                            use[x['id']]=(i,n,json.dumps(inp,ensure_ascii=False)[:200])
                        if n=='Bash':
                            cmd=inp.get('command','')
                            if not abs_ok.search(cmd) and not harm.match(cmd) and re.search(r'\b(grep|find|ls|cat|head|tail|sed|awk|python3|git|rg|wc|cd)\b',cmd):
                                use[x['id']]=(i,n,cmd[:220].replace('\n','⏎'))
                    if x.get('type')=='tool_result' and x.get('tool_use_id') in use:
                        t=x.get('content'); t=t if isinstance(t,str) else ' '.join(y.get('text','') for y in (t or []) if isinstance(y,dict))
                        hits.append(use[x['tool_use_id']]+(len(t),t[:160].replace('\n','⏎')))
        for h in hits:
            tot+=1
            print(r[-7:],lab,h[0],h[1],'|',h[2],'| ->',h[3],'Zeichen |',h[4])
print('Treffer',tot)
