#!/usr/bin/python3.12
"""LA3: Kondensator an MAIN_COMMON (C_CS, 1 uF X7R) gegen C1 und Elko: Stopp und Rückspeisung im verkleinerten Modell (LA1_klein), gleiche Ziehungen wie LA1"""
import sys,time; sys.dont_write_bytecode=True
from LA1_mc_rueck2 import *
CS=['LCCS a ccsa 4n','RPCCS a ccsa 30','XCCS ccsa ccsr CX7R CN=1u KC=1','RCCS ccsr 0 10m']
EL=(220e-6,.19,15e-9)
aus=open('LA3_work/mc_ccs.txt','w')
for n,q in (('heute',{}),('C_CS allein',dict(extra=CS)),('Elko allein',dict(BULK=EL,CEF=(1e-6,'CX7S',0.))),('Elko + C_CS',dict(BULK=EL,CEF=(1e-6,'CX7S',0.),extra=CS))):
    for I in (45.,80.,110.):
        P,E=mc(40,dict(I0=I,tf=.15e-6 if 'Elko' not in n else 1e-6,**q),U=(27.5,37.,42.),seed=77); s='Stopp %3.0f A '%I+t2(E,n); print(s,flush=True); print(s,file=aus); aus.flush()
    P,E=mc(40,dict(I0=0.,IRUECK=15.,tend=16e-6,**q),U=(27.5,37.,42.),seed=5,mod=mod(15.)); s='Rück 15 A '+t2(E,n); print(s,flush=True); print(s,file=aus); aus.flush()
