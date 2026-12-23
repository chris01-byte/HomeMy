import json,sys
E=json.load(open('A/stand/eintraege.json')); M={e['id']:e for e in E}
ids="T04-01 T04-02 N31-01 N31-02 N31-03 N31-04 N31-05 U01-01 U01-02 U01-03 U02-01 U02-02 U02-03 U02-04 B03A-01 B04-02 B04-03 B04-08 B16-10 B05-01 B06-01 B05-06 B16-01 B16-06 B03X-01 B05X-04 B05X-05 B09-01 B16-02 B03X-42 B16X-02 B03C-05 L01-01 L02-01 S06-01 S06-03 S06-04 N21-01 B14X-01 T01-03 N39-01 W05-01".split()
z=[]
for i in ids:
    e=M[i]
    for k,v in e.items():
        if 'einw' in k.lower() and v:
            for w in (v if isinstance(v,list) else [v]): z.append((i,w.get('von','?') if isinstance(w,dict) else '?',w.get('grund',json.dumps(w,ensure_ascii=False)) if isinstance(w,dict) else str(w)))
if sys.argv[1]=='liste':
    for i,v,g in z: print(i,v,len(g))
else:
    a,b=int(sys.argv[1]),int(sys.argv[2])
    for i,v,g in z[a:b]: print('## %s | %s | %s\n'%(i,v,g))
