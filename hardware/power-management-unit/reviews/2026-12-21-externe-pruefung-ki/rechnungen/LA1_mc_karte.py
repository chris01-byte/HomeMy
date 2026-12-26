#!/usr/bin/python3.12
"""LA1: Karte Kapazität x Gesamtwiderstand des Pufferzweigs, Stopp aus 110 A (Streuungsrechnung, Akku 27,5/37/42 V, je 40 Ziehungen)."""
import sys,time,json; sys.dont_write_bytecode=True
from LA1_mc import *
if __name__=='__main__':
    aus=open('LA1_mc_karte.txt','a'); N=40; I=110.; t00=time.time()
    for C in [float(x) for x in sys.argv[1].split(',')]:
        for R in [float(x) for x in sys.argv[2].split(',')]:
            if time.time()-t00>560: sys.exit('Zeit')
            P,E=mc(N,dict(I0=I,BULK=(C*1e-6,R,15e-9)),U=(27.5,37.,42.),seed=33); g=[e for e in E if e]; f=lambda k:np.array([e[k] for e in g])
            s='C %3.0f uF R %.2f Ohm | n %d | U1 sperrt %3.0f %% | VS<-1 %3.0f %% | VS min %6.1f | SYS max 50/100 %% %.1f/%.1f | IN3 max 50/100 %% %.1f/%.1f | Strom Puffer max %.0f A, I2t %.4f A2s, E(R) %.1f mJ'%(C,R,len(g),100*(f('t_rcb')>=0).mean(),100*(f('VSmin')<-1).mean(),f('VSmin').min(),np.median(f('SYSmax')),f('SYSmax').max(),np.median(f('IN3')),f('IN3').max(),f('Ib').max(),f('I2tb').max(),1e3*f('Eb').max())
            print(s,flush=True); print(s,file=aus); aus.flush()
