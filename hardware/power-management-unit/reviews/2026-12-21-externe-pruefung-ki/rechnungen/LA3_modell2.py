#!/usr/bin/python3.12
"""LA3: Satz (a) und Stufe 1 im zweiten Modell (LA2, eigener Löser). Aufruf: LA3_modell2.py Satz N"""
import sys; sys.dont_write_bytecode=True
import LA2_pmu, LA2_ereignisse as E
_p=LA2_pmu.pmu
def pmu(**k):
    if k.get('EK') and len(k['EK'])==5:   # (C, ESR, L, Ort, fester Widerstand): nur der ESR streut
        C,esr,L,o,rf=k['EK']; k['EK']=(C,rf+esr*k.get('EKkR',1.),L,o); k['EKkR']=1.
    return _p(**k)
E.pmu=pmu
import LA2_voll as V; from LA2_saetze import *
EL=(220e-6,.040,14e-9,'EKA',.15)
S1=dict(R710=100.,Rc400=4700.,EK=EL,Cin3='X7R105',D2breit=1)
A=dict(S1,C29=1e-9,C1typ='X7R105',C1n=1,TVSin3=(51.5,5.5e-3,8e-9),tau2=3.2e-6)
PA=dict(U1_VS,C4=22e-9,Rn2=4.7,Cn2=100e-9,Rk2=4.7,Ck2=100e-9,Rs2=4.7,Cs2=100e-9,C11=10e-9,Rt2=.3,R30U=47.,C300=2.5e-6)
P67=dict(PA,Cn2=67e-9,Ck2=67e-9,Cs2=67e-9)
SZ={'A':(A,PA),'S1':(S1,{}),'S1s':(dict(S1,D2breit=0),{}),'A10k':(dict(A,Rc400=1e4),PA),'A67':(A,P67),'AoTVS':(dict(A,TVSin3=None),PA),'A3':({},{})}
alle=['Stopp 45 A','Stopp 80 A','Stopp 110 A','Überstrom U1 90 A','Kurzschluss J3/J4 Klemme','Kurzschluss J3 aus 45 A','Kurzschluss Armkabel 1 m','Kurzschluss J9','Kurzschluss J10','Freigabe auf Kurzschluss, Trennen durch U2','Kurzschluss Systembus, Motion ein','Kurzschluss Systembus, Motion aus','Rückspeisung 15 A','Wackelkontakt, Bus 8 V tiefer','Kurzschluss Akkuzuleitung']
teil={'A':alle,'S1':['Stopp 110 A','Stopp 45 A ohne Wandler','Kurzschluss J3 aus 45 A','Kurzschluss J9','Freigabe auf Kurzschluss, Trennen durch U2','Kurzschluss Systembus, Motion aus','Rückspeisung 15 A'],'S1s':['Stopp 110 A','Kurzschluss J3 aus 45 A'],'A10k':['Kurzschluss J3 aus 45 A','Kurzschluss J8'],'A67':['Kurzschluss J3 aus 45 A'],'AoTVS':['Kurzschluss J3 aus 45 A','Kurzschluss J9']}
if __name__=='__main__':
    import json
    for n in sys.argv[1].split(','):
        D={}
        for e in teil[n]: T,W=V.reihe2(e,SZ[n],int(sys.argv[2]),seed=31); D[e]=dict(T=T,W=W)
        json.dump(D,open(V.WK.replace('LA2_work','LA3_work')+'m2_%s.json'%n,'w')); print(n,'fertig',flush=True)
