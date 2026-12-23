#!/usr/bin/python3.12
"""LA1: Rückspeisung: U1 trennt den Akku bei anliegendem Rückstrom (Regelung schließt Q4..Q6 langsam, dann Rückstromvergleicher). Tiefste Spannung am Akkueingang."""
import sys,time; sys.dont_write_bytecode=True
from LA1_mc import *
def mod(I):
    def f(p): p=dict(p); p['VREV']=min(p['VREV'],.8*(I-1.2)*.55e-3*p['kRac']); return p
    return f
V={'heute':{},'C1 1u':dict(C1=(1e-6,'CX7S',0.)),'C1 1u+0,33':dict(C1=(1e-6,'CX7S',.33)),'CIN 1u+0,33':dict(CIN=(1e-6,'CX7S',.33,2e-9)),'CIN 2,2u+0,33':dict(CIN=(2.2e-6,'CX7S',.33,2e-9)),'CIN 4,7u+0,33':dict(CIN=(4.7e-6,'CX7S',.33,2e-9)),'CIN 4,7u+0,15':dict(CIN=(4.7e-6,'CX7S',.15,2e-9)),'B220':dict(BULK=(220e-6,.15,15e-9))}
if __name__=='__main__':
    aus=open('LA1_mc_rueck.txt','w')
    for I in (8.6,15.):
        for n in V:
            t0=time.time(); P,E=mc(60,dict(I0=0.,IRUECK=I,tend=16e-6,**V[n]),U=(27.5,37.,42.),seed=5,mod=mod(I)); s=text(E,'Rückspeisung %4.1f A %-14s'%(I,n))+' (%.0f s)'%(time.time()-t0); print(s,flush=True); print(s,file=aus)
