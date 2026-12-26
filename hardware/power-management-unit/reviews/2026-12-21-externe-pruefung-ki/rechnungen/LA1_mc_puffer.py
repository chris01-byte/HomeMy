#!/usr/bin/python3.12
"""LA1: Pufferkondensator am Systembus: Wert und Widerstand beim Stopp (Streuungsrechnung, Akku 27,5/37/42 V)."""
import sys,time; sys.dont_write_bytecode=True
from LA1_mc import *
S1={'heute':{},'220u 50m':dict(BULK=(220e-6,.05,15e-9)),'220u 75m':dict(BULK=(220e-6,.075,15e-9)),'220u 100m':dict(BULK=(220e-6,.1,15e-9)),'220u 150m':dict(BULK=(220e-6,.15,15e-9)),'100u 75m':dict(BULK=(100e-6,.075,15e-9)),'100u 150m':dict(BULK=(100e-6,.15,15e-9)),'100u 300m':dict(BULK=(100e-6,.3,15e-9)),'47u 300m':dict(BULK=(47e-6,.3,15e-9)),'C1 1u':dict(C1=(1e-6,'CX7S',0.)),'C1 1u+0,47':dict(C1=(1e-6,'CX7S',.47)),'5u Keramik':dict(CX=2),'C1 470n':dict(C1=(.47e-6,'CX7R',0.)),'C1 220n':dict(C1=(.22e-6,'CX7R',0.)),'CIN 4.7u+0.33':dict(CIN=(4.7e-6,'CX7S',.33,2e-9)),'C1 1u CE1u':dict(C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.)),'C1 1u B220 150m':dict(C1=(1e-6,'CX7S',0.),BULK=(220e-6,.15,15e-9))}
if __name__=='__main__':
    nam=sys.argv[1].split(',') if len(sys.argv)>1 else list(S1); N=int(sys.argv[2]) if len(sys.argv)>2 else 48; aus=open('LA1_mc_puffer.txt','a')
    for n in nam:
        for I in (45.,80.,110.):
            t0=time.time(); P,E=mc(N,dict(I0=I,**S1[n]),U=(27.5,37.,42.),seed=21); s=text(E,'%-11s %3.0f A'%(n,I))+' (%.0f s)'%(time.time()-t0); print(s,flush=True); print(s,file=aus); aus.flush()
