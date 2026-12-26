#!/usr/bin/python3.12
"""LA3: Ereignistabelle heute gegen Satz (a) aus beiden Modellen -> LA3_work/tabelle.json, tabelle.md"""
import json,glob
R='A/rechnungen/'
D1={}
for f in ('LA1_tabR.jsonl','LA3_tab1.jsonl'):
    for l in open(R+f): x=json.loads(l); D1[(x['ev'],x['ec'],x['satz'])]=x['r']
H={}
for f in glob.glob(R+'LA2_work/voll_A3_*.json'): H.update(json.load(open(f))['erg'])
M={'heute':H,'A':json.load(open(R+'LA3_work/m2_A.json')),'S1':json.load(open(R+'LA3_work/m2_S1.json'))}
de=lambda v,n: ('%.*f'%(n,v)).replace('.',',').replace('-','−')
def eins(ev,sz,fn,lo,n):
    a=[fn(D1[(ev,e,sz)]) for e in ('typ','hart','weich') if (ev,e,sz) in D1]
    return '–' if not a else de(a[0],n)+' / '+de((min if lo else max)(a),n)
def zwei(ev,sz,fn,lo,n):
    d=M[sz].get(ev)
    if not d: return '–'
    t=[fn(w) for a,w in zip(d['T'],d['W']) if a=='typ']; z=[fn(w) for a,w in zip(d['T'],d['W']) if a[0]=='z']; c=[fn(w) for a,w in zip(d['T'],d['W']) if a[0]!='z' and a!='typ']; m=min if lo else max
    return ' / '.join(de(x,n) for x in (t[0],m(z),m(c)))
VS=('VS von U1, kleinster Wert','−1 V',lambda r:r['VS1min'],lambda w:w['U1.VS|min'],1,0); VX=('VS von U1, größter Wert','70 V',lambda r:r['VS1max'],lambda w:w['U1.VS|max'],0,0)
CS=('CS− von U1, kleinster Wert','−1 V',lambda r:r['CS1min'],lambda w:w['U1.CS-|min'],1,1); CD=('CS+ gegen CS− von U1','0,3 V',lambda r:max(r['CD1max'],-r['CD1min']),lambda w:w['U1.CSD|max'],0,2)
SR=('SRC von U2','−30 V',lambda r:r['SRCmin'],lambda w:w['U2.SRC|min'],1,0); FL=('Flanke an CS− von U2 (33 ns)','60 V/µs',lambda r:r['SR33'],lambda w:w['U2.CS-|s33|max'],0,0)
IN=('IN von U3/U4, größter Wert','67 V',lambda r:max(r['IN3max'],r['IN4max']),lambda w:max(w['U3.IN|max'],w['U4.IN|max']),0,1); IM=('IN von U3/U4, kleinster Wert','−0,3 V',lambda r:min(r['IN3min'],r['IN4min']),lambda w:min(w['U3.IN|min'],w['U4.IN|min']),1,1)
PD=('PD gegen SRC von U2','16 V',lambda r:r['PDmax'],lambda w:w['U2.PD-SRC|max'],0,1); VD=('V(DS) Q7 bis Q10','100 V',lambda r:r['VDS7'],lambda w:w['VDS Q7-10|max'],0,0)
Z=[('Stopp aus 45 A','Stopp 45 A','Stopp 45 A',(VS,IN)),('Stopp aus 80 A','Stopp 80 A','Stopp 80 A',(VS,IN)),('Stopp aus 110 A','Stopp 110 A','Stopp 110 A',(VS,IN,SR,FL)),('Kurzschluss J3, Klemme','J3 Klemme','Kurzschluss J3 aus 45 A',(SR,FL,IN,PD,VD,VX,CD)),('Kurzschluss J3, 1 m Kabel','J3 1 m','Kurzschluss Armkabel 1 m',(SR,FL,IN)),('Kurzschluss J9','J9 Klemme','Kurzschluss J9',(IN,)),('Freigabe auf Kurzschluss, 1 m','Freigabe Kurzschluss 1 m','Freigabe auf Kurzschluss, Trennen durch U2',(SR,IN)),('Überstromabschaltung U1','U1 trennt 110 A','Überstrom U1 90 A',(VX,CD)),('Kurzschluss Systembus, Motion aus','SYS Motion aus','Kurzschluss Systembus, Motion aus',(VS,VX,CS,IM)),('Rückspeisung 15 A','–','Rückspeisung 15 A',(VS,)),('Wackelkontakt','–','Wackelkontakt, Bus 8 V tiefer',(VS,)),('Kurzschluss der Akkuleitung','Zuleitung','Kurzschluss Akkuzuleitung',(CS,))]
o=[]
for n,e1,e2,G in Z:
    for g in G:
        q=[n,g[0],g[1]]+[f for s in ('heute','A') for f in (eins(e1,s,g[2],g[4],g[5]),zwei(e2,s,g[3],g[4],g[5]))]; q+=[eins(e1,'S1',g[2],g[4],g[5]),zwei(e2,'S1',g[3],g[4],g[5])]; o.append(q); print(' | '.join(q))
json.dump(o,open(R+'LA3_work/tabelle.json','w'),ensure_ascii=False)
for s in ('heute','A','S1'):
    d=M[s].get('Kurzschluss J3 aus 45 A'); z=[w for a,w in zip(d['T'],d['W']) if a[0]=='z']; print(s,'J3: Anteil IN>67 %.0f %%, SRC<-30 %.0f %%, Flanke>60 %.0f %%'%tuple(100*sum(f(w) for w in z)/len(z) for f in (lambda w:max(w['U3.IN|max'],w['U4.IN|max'])>67,lambda w:w['U2.SRC|min']<-30,lambda w:w['U2.CS-|s33|max']>60)))
