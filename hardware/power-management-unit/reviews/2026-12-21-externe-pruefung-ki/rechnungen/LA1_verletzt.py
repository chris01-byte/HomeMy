#!/usr/bin/python3.12
"""LA1: alle Grenzwertverletzungen und knappen Werte je Satz über alle Ecken, mit und ohne Wandler und Antriebe"""
import json,sys; from LA1_kenn import GR,verletzt,reserve10
D={}
for l in open('LA1_tab.jsonl'):
    x=json.loads(l); D[(x['ev'],x['ec'],x['satz'])]=x['r']
Z=('',' o.Wandler',' o.Antriebe',' o.beides',' 1 nH',' 5 nH',' 30 nH')
for s in (sys.argv[1:] or ['heute','K4','OE47','Kern']):
    print('=====',s); W={}
    for (ev,ec,sa),r in D.items():
        if 'FEHLER' in r or sa not in [s+z for z in Z]: continue
        for k in GR:
            if k in r:
                w=r[k]; ri=GR[k][2]; a=W.setdefault((k,ev),[None,None,0]); 
                if a[0] is None or (w>a[0] if ri>0 else w<a[0]): a[0]=w; a[1]=ec+sa[len(s):]
                a[2]+=1
    for k in GR:
        v=[(ev,a) for (kk,ev),a in W.items() if kk==k and verletzt(k,a[0])]; e=[(ev,a) for (kk,ev),a in W.items() if kk==k and not verletzt(k,a[0]) and not reserve10(k,a[0])]
        if v: print('  VERLETZT %-8s (%g) '%(k,GR[k][1])+'; '.join('%s %.2f [%s]'%(ev,a[0],a[1]) for ev,a in v))
        if e and s!='heute': print('  knapp    %-8s (%g) '%(k,GR[k][1])+'; '.join('%s %.2f [%s]'%(ev,a[0],a[1]) for ev,a in e))
print('Läufe:',len(D))
