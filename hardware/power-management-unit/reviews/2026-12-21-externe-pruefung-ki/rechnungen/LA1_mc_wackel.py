#!/usr/bin/python3.12
"""LA1: Wackelkontakt: Nach einer Unterbrechung ist der Systembus um dU gegen den Akku abgesunken, dann schließt der Kontakt wieder (Antriebe gesperrt, PC und 5 V laufen)."""
import sys,time; sys.dont_write_bytecode=True
from LA1_mc_rueck2 import *
SW={'heute':{},'O':dict(C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.)),'W':dict(D2='breit',C1=(1e-6,'CX7S',0.),BULK=(220e-6,.15,15e-9)),'R0':dict(D2='breit',CIN=(4.7e-6,'CX7S',.33,2e-9))}
if __name__=='__main__':
    aus=open('LA1_mc_wackel.txt','w')
    for dU in (5.,10.,20.):
        for n in SW:
            P,E=mc(40,dict(I0=0.,USTUFE=dU,tend=40e-6,**SW[n]),U=(27.5,37.,42.),seed=9); g=[e for e in E if e]; f=lambda k:np.array([e[k] for e in g]); s='dU %4.1f V '%dU+t2(E,n)+' | IN3 max %.1f | OVP %.0f %%'%(f('IN3').max(),100*f('ovp').mean()); print(s,flush=True); print(s,file=aus)
