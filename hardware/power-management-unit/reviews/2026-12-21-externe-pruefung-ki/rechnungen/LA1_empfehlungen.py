import json,sys
A='A'
d={x['id']:x for x in json.load(open(A+'/stand/eintraege.json'))}
n=int(sys.argv[1])
for i in sys.argv[2:]:
    x=d[i]; print('='*60); print(i,x['schwere'],'|',x['titel']); print('EMPF:',x.get('empfehlung'))
    for u in x.get('urteile',[]) or []:
        if isinstance(u,dict):
            for k,v in u.items():
                if 'empf' in k.lower() or 'abhilfe' in k.lower() or 'korrektur' in k.lower(): print('  URT %s:'%k,str(v)[:n])
    for u in x.get('einwaende',[]) or []: print('  EINW:',json.dumps(u,ensure_ascii=False)[:n])
