import json,sys,re,glob,os
base='~/.claude/projects/-home-user-HomeMy/1139ac23-fc0a-56ae-ad83-fad61495a933/subagents/workflows/'
runs=sys.argv[1:]
pat=re.compile(r'/home/user(?!/HomeMy/1139)|phase2_gesperrt|/root/\.claude|~/\.claude|\$HOME|CURRENT_STATE|findings\.json|gegenpruefung/(?:README|findings)|2026-11-16')
ok=re.compile(r'/root/\.claude/projects/-home-user-HomeMy/[0-9a-f-]+/tool-results/[A-Za-z0-9_.-]+')
for r in runs:
    print('######## ',r)
    for f in sorted(glob.glob(base+r+'/*.jsonl')):
        if f.endswith('journal.jsonl'): continue
        lab=None
        hits=[]
        cwd=set()
        for i,l in enumerate(open(f)):
            try: d=json.loads(l)
            except Exception: continue
            if d.get('cwd'): cwd.add(d['cwd'])
            m=d.get('message') or {}
            c=m.get('content')
            if lab is None:
                s=c if isinstance(c,str) else json.dumps(c or '')
                k=re.search(r'(ZP\d+|zusatz_[A-Z]\d\d|bereich_[A-Za-z0-9]+|NEU\d|T0\d)',s)
                if k: lab=k.group(1)
            if isinstance(c,list):
                for x in c:
                    if x.get('type')=='tool_use':
                        s=json.dumps(x.get('input'),ensure_ascii=False)
                        s2=ok.sub('<eigene Ausgabe>',s)
                        if pat.search(s2):
                            hits.append((i,x.get('name'),x.get('id'),s2))
        print('##',os.path.basename(f),lab,'Treffer:',len(hits),'cwd:',sorted(cwd)[:3])
        for h in hits:
            t=h[3]
            m=pat.search(t)
            a=max(0,m.start()-200); b=min(len(t),m.end()+250)
            print('   ',h[0],h[1],h[2],'...',t[a:b].replace('\\n','⏎'))
