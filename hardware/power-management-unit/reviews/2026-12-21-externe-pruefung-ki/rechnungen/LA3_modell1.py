#!/usr/bin/python3.12
"""LA3: Satz (a) und Stufe 1 im ersten Modell (LA1_netz, ngspice, berichtigter Kupferwiderstand GRM=0,2/RSK=0,69). Ergebnisse LA3_tab1.jsonl. Aufruf: LA3_modell1.py Sekunden"""
import sys; sys.dont_write_bytecode=True
arg=sys.argv[1:]; sys.argv=sys.argv[:1]
import LA1_tabR as T, LA1_tab
from LA1_tab12 import K4
LA1_tab.F=LA1_tab.F.replace('LA1_tabR','LA3_tab1')
for I in (45,80): LA1_tab.EV['Stopp %d A'%I]=(lambda e,I=I:dict(I3=.41*I,I5=.41*I,I8=.18*I,toff2=1e-6),'2n 45u 0 30n')
def A(e):      # Satz (a): Stufe 1 + Stufe 2
    q=dict(K4(e)); [q.pop(k) for k in ('CS1F','CSR','u11')]; q.update(C4=22e-9); return q
def S1(e):     # nur Stufe 1
    q=K4(e); return {k:q[k] for k in ('BULK','RG','R400','CEF','D2')}
def v(f,**k): return lambda e: dict(f(e),**k)
def ohne(f,*k): return lambda e:{a:b for a,b in f(e).items() if a not in k}
CCS=['LCCS Q123S ccs1 4n','XCCS ccs1 U1GND CX7R CN=1u KC=1']
S={'A':A,'S1':S1,'S1 D2 schmal':ohne(S1,'D2'),'A D2 schmal':ohne(A,'D2'),'A Filter X7R 67n':v(A,FCS2=(4.7,67e-9)),'A R400 10k':v(A,R400=10e3),'A CCS statt C1':v(A,C1=(100e-9,'CX7R',0.),extra=CCS),'A C1 100n':v(A,C1=(100e-9,'CX7R',0.)),'heute CCS':lambda e:dict(extra=CCS),'S1 CCS':v(S1,extra=CCS),'A Eingangsdiode':v(A,DKL=(.45,6e-3,3e-9,51.5),INRC=(4.7e-6,'CX7S',.33,2e-9))}
P=[('J3 Klemme;SYS Motion aus','typ,hart','A,S1'),('J3 Klemme','typ,hart','S1 D2 schmal,A D2 schmal,A Filter X7R 67n,A R400 10k,A CCS statt C1'),('Stopp 110 A;J9 Klemme;Freigabe Kurzschluss 1 m','typ,hart','A,S1'),('SYS Motion aus;U1 trennt 110 A','typ,hart','A CCS statt C1,heute CCS'),
 ('J3 1 m;SYS Motion an;U1 trennt 110 A;Stopp 45 A;Stopp 80 A','typ,hart','A'),('J8 Klemme','hart','A,A R400 10k'),('J3 Klemme;Stopp 110 A;Freigabe Kurzschluss 1 m;SYS Motion aus','weich','A'),('Zuleitung','typ,hart','A,A Eingangsdiode'),('Stopp 45 A;Stopp 80 A','hart','heute'),('J10 Klemme','hart','A,S1')]
S['heute']=lambda e:{}
import time
ende=time.time()+float(arg[0])
for ev,ec,sn in P:
    if ende-time.time()<60: print('Zeit um'); break
    LA1_tab.rechne_tab(ev.split(';'),ec.split(','),{k:S[k] for k in sn.split(',')},nproc=3,maxz=ende-time.time()-45)
print('Ende',len(LA1_tab.alle()))
