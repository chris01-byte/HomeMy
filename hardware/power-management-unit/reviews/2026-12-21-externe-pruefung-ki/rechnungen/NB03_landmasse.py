#!/usr/bin/env python3
"""NB03: Lötflächen der Murata-Bauteile gegen die Tabelle 'Reflow' im Blatt der jeweiligen Nummer (Maßklasse nach der Bauteiltoleranz)."""
import re,json,math,subprocess
from NB03_dokumente import D
from NB03_zuordnung import teile
B='A/datenblaetter/'
P=json.load(open('A/modell/platine_bauteile.json'))
def seiten(f): return subprocess.run(['pdftotext','-layout',B+f,'-'],capture_output=True,text=True).stdout.split('\f')
def z(s): 
    x=[float(q) for q in re.findall(r'\d+\.\d+',s)]; return (min(x),max(x))
for pn,t in teile.items():
    if not pn.startswith(('GCM','GRM')) or 'GRM31A5' in pn: continue
    k=re.sub(r'[LD]$','',pn); d=D[k]['datei']; s=seiten(d)
    chip='1.6×0.8' if '18' in pn[3:5] else '2.0×1.25'
    zeilen=[]
    for i,p in enumerate(s,1):
        m=re.search(r'Reflow Soldering',p)
        if not m or 'Flow Soldering' not in p and 'Land' not in p: continue
        for l in p[m.start():].split('\n'):
            if chip in l.replace('x','×') : zeilen.append((i,re.sub(r'\s{2,}',' | ',l).strip()))
    tol=[re.sub(r'\s+',' ',l).strip() for p in s[:3] for l in p.split('\n') if re.search(r'(2\.0\s*(\+/-|±)|1\.6\s*(\+/-|±))',l)][:1]
    r=(t['refs'])[0]; f=P[r]; q=[x for x in f['pads'] if x['nr']]; a=math.hypot(q[0]['x']-q[1]['x'],q[0]['y']-q[1]['y'])-min(q[0]['dx'],q[0]['dy'])
    print(pn,len(t['refs']),'St.',d.split('/')[-1],'| Maß',tol,'| Pad',q[0]['dx'],'x',q[0]['dy'],'=',round(q[0]['dx']*q[0]['dy'],3),'mm², Spalt',round(a,2))
    for i,l in zeilen: print('     S.',i,l[:150])
