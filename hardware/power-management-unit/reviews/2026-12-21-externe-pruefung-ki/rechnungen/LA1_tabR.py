#!/usr/bin/python3.12
"""LA1: Endgültige Ereignistabelle mit berichtigtem Kupferwiderstand: Gegenwiderstände ab 20 % abgebildet (GRM=0,2), 69 % des 2-MHz-Widerstands (Schwingfrequenz der Busschleifen rund 340 kHz). Ergebnisse in LA1_tabR.jsonl.
Aufruf: LA1_tabR.py <Block> [Sekunden]"""
import sys; sys.dont_write_bytecode=True
arg=sys.argv[1:]; sys.argv=sys.argv[:1]
import LA1_tab, LA1_netz
LA1_tab.F=LA1_netz.R+'LA1_tabR.jsonl'; LA1_netz.STD.update(GRM=.2,RSK=.69)
from LA1_tab17 import *
from LA1_tab12 import S12
import LA1_tab13,LA1_tab14,LA1_tab15
LA1_tab.F=LA1_netz.R+'LA1_tabR.jsonl'
_alt=LA1_tab.eins
def eins2(a):
    """wie LA1_tab.eins; prüft den Arbeitspunkt (Systembus vor dem Ereignis nahe der Akkuspannung) und wiederholt sonst mit leicht geänderter Schwelle der Gegenwiderstände"""
    ev,ec,sn,sp,extra=a; x=None
    for g in (None,.19,.21,.17,.23):
        x=_alt((ev,ec,sn,sp,dict(extra) if g is None else dict(extra,GRM=g)))
        if 'FEHLER' not in x['r'] and x['r']['SYSmax']>=37.5: 
            if g is not None: x['grm']=g
            return x
    x['r']=dict(FEHLER='Arbeitspunkt oder Abbruch: '+str(x['r'].get('FEHLER',x['r'].get('SYSmax')))); return x
LA1_tab.eins=eins2
H=lambda e:{}
def var(f,**k): return lambda e: dict(f(e),**k)
M={'heute':H,'K4':K4,'OE47':OE47}
SA=dict(S12); SA.update({k:(v if callable(v) else (lambda e,v=v: v)) for k,v in LA1_tab15.E1.items()} if hasattr(LA1_tab15,'E1') else {}); SA.update(S16); SA.update(M)
for n,f in list(M.items())+[('Kern',KERN)]:
    SA[n+' o.beides']=var(f,wandler=False,antriebe=False); SA[n+' o.Wandler']=var(f,wandler=False); SA[n+' o.Antriebe']=var(f,antriebe=False)
    for l,r in ((1e-9,1e-3),(5e-9,2e-3),(30e-9,3e-3)): SA['%s %g nH'%(n,l*1e9)]=var(f,LF=l,RF=r)
    SA[n+' 50kHz']=var(f,tag='50kHz',RSK=1.0)
for x in (47.,82.,120.): SA['K4 RG%g'%x]=var(K4,RG=x)
SA['heute+Kabeldiode']=lambda e: dict(DKAB=True)
SA['OE47 C1 1u']=var(OE47,C1=(1e-6,'CX7S',0.))
TH='typ,hart'; G3='heute,K4,OE47'
def bei(z,n=G3): return ','.join(a+z for a in n.split(','))
BL={'A1':[('J3 Klemme;J3 1 m;Freigabe Kurzschluss 1 m;Stopp 110 A','typ,hart,weich',G3)],
 'A2':[('J3 0,3 m;J3 3 m;J8 Klemme;J9 Klemme;J10 Klemme;Freigabe Kurzschluss 0,3 m',TH,G3)],
 'A3':[('SYS Motion aus;SYS Motion an;U1 trennt 110 A;Stopp 60 A;Zuleitung',TH,G3)],
 'B':[('J3 Klemme;J8 Klemme;SYS Motion aus;SYS Motion an;J9 Klemme;J10 Klemme;Freigabe Kurzschluss 1 m;J3 1 m',TH,bei(' o.beides')),('J3 Klemme',TH,bei(' o.Wandler')+','+bei(' o.Antriebe'))],
 'C':[('SYS Motion aus;SYS Motion an','typ',bei(' 1 nH')+','+bei(' 5 nH')+','+bei(' 30 nH'))],
 'F':[('J3 Klemme;J3 0,3 m;J3 1 m;J3 3 m;J8 Klemme;J9 Klemme;J10 Klemme;Freigabe Kurzschluss 1 m;Freigabe Kurzschluss 0,3 m;U1 trennt 110 A;Stopp 110 A;SYS Motion aus;SYS Motion an',TH,'Kern'),('J3 Klemme;SYS Motion aus',TH,'Kern o.beides'),('SYS Motion aus','typ,hart','Kern C1 1u')],
 'E':[('J3 Klemme','hart','K4 ohne Elko,K4 ohne C1,K4 ohne KIN,K4 ohne D2 breit,K4 ohne RG,K4 ohne FCS2,K4 ohne VSRC,K4 ohne CEF,K4 ohne C4 C11,K4 ohne R400,K4 SMDJ,K4 RG47,K4 RG82,K4 RG120'),('J9 Klemme;J10 Klemme','hart','K4 ohne CEF,K4 ohne KIN,K4 ohne Elko'),('Freigabe Kurzschluss 1 m','hart','K4 ohne KIN,K4 ohne RG,K4 ohne Elko,K4 RG47,K4 RG82'),('U1 trennt 110 A','hart','K4 ohne C4 C11,K4 ohne VSRC'),('SYS Motion aus',TH,'K4 ohne VSRC'),('Stopp 110 A','hart','K4 ohne Elko,K4 ohne KIN')],
 'I':[('J3 Klemme',TH,'heute 50kHz,K4 50kHz'),('J3 Klemme',TH,'heute+Kabeldiode,K4+Kabeldiode,OE47+Diode'),('Zuleitung',TH,'K4 D1 einseitig,K4 D1 einseitig+Diode,K4 Eingangsdiode'),('SYS Motion aus',TH,'OE47 C1 1u')],
}
if hasattr(LA1_tab15,'E1'):
    nm=','.join(k for k in LA1_tab15.E1 if k!='heute'); BL['D']=[('J3 Klemme',TH,nm),('J9 Klemme;Stopp 110 A','hart',nm),('SYS Motion aus','typ',nm)]
if __name__=='__main__':
    ende=time.time()+float(arg[1] if len(arg)>1 else 540)
    for b in arg[0].split('+'):
        for ev,ec,sn in BL[b]:
            for k in sn.split(','): assert k in SA,k
            rest=ende-time.time()
            if rest<40: print('Zeit um, Block',b,'nicht fertig'); sys.exit()
            rechne_tab(ev.split(';'),ec.split(','),{k:SA[k] for k in sn.split(',')},nproc=3,maxz=rest-45)
    D=alle(); print('fertig',arg[0],'Läufe gesamt',len(D),'Fehler',[k for k,r in D.items() if 'FEHLER' in r])
