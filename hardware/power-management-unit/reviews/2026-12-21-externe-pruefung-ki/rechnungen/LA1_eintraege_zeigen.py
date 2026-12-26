import json,sys
A='A'
d=json.load(open(A+'/stand/eintraege.json'))
ix={x['id']:x for x in d}
def show(i,f=None):
    x=ix.get(i)
    if x is None:
        print('FEHLT',i,file=f); return
    print('='*100,file=f)
    print(i,x.get('schwere'),x.get('sicherheit'),x.get('art'),'|',x.get('titel'),file=f)
    print('ORT:',json.dumps(x.get('ort'),ensure_ascii=False),file=f)
    for k in ('beschreibung','nachweis','empfehlung','auswirkung','klaerung'):
        if x.get(k): print('--',k.upper()+':',x[k],file=f)
    print('-- QUELLEN:',x.get('quellen'),file=f)
    for u in x.get('urteile',[]) or []:
        print('  >> URTEIL',json.dumps(u,ensure_ascii=False),file=f)
    for u in x.get('einwaende',[]) or []:
        print('  ** EINWAND',json.dumps(u,ensure_ascii=False),file=f)
    rest={k:v for k,v in x.items() if k not in ('id','bereich','pruefpunkt','schwere','art','sicherheit','titel','ort','beschreibung','nachweis','empfehlung','auswirkung','klaerung','quellen','urteile','einwaende','fundstelle')}
    if rest: print('  -- REST',json.dumps(rest,ensure_ascii=False),file=f)
if __name__=='__main__':
    for i in sys.argv[1:]: show(i)
