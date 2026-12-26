#!/usr/bin/python3.12
"""LA1: Rückspeisung und Stopp: tiefste Spannung am Pin VS und am Messwiderstand RSH1 (CS-, CS+, ISCP, INA228) getrennt."""
import sys,time; sys.dont_write_bytecode=True
from LA1_mc_rueck import *
V2={'heute':{},'C1 470n':dict(C1=(.47e-6,'CX7R',0.)),'C1 1u':dict(C1=(1e-6,'CX7S',0.)),'C1 1u + Puffer':dict(C1=(1e-6,'CX7S',0.),BULK=(220e-6,.15,15e-9)),'CIN 2,2u+0,33':dict(CIN=(2.2e-6,'CX7S',.33,2e-9)),'CIN 4,7u+0,33':dict(CIN=(4.7e-6,'CX7S',.33,2e-9))}
def t2(E,n):
    g=[e for e in E if e]; f=lambda k:np.array([e[k] for e in g]); q=lambda k,ps:'/'.join('%.1f'%x for x in np.percentile(f(k),ps))
    return '%-26s n %d | U1 sperrt %3.0f %% bei %s A | VS min 0/5/50 %%: %s | RSH1 min 0/5/50 %%: %s | unter -1 V: VS %2.0f %%, RSH1 %2.0f %% | SYS max 100 %%: %.1f'%(n,len(g),100*(f('t_rcb')>=0).mean(),q('I_rcb',(5,50)),q('VSmin',(0,5,50)),q('BSmin',(0,5,50)),100*(f('VSmin')<-1).mean(),100*(f('BSmin')<-1).mean(),f('SYSmax').max())
if __name__=='__main__':
    aus=open('LA1_mc_rueck2.txt','w')
    for I in (8.6,15.,20.):
        for n in V2:
            P,E=mc(60,dict(I0=0.,IRUECK=I,tend=16e-6,**V2[n]),U=(27.5,37.,42.),seed=5,mod=mod(I)); s='Rück %4.1f A '%I+t2(E,n); print(s,flush=True); print(s,file=aus)
