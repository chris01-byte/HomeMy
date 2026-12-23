#!/usr/bin/python3.12
"""LA1: Fälle ganz ohne Wandler und Antriebe (Inbetriebnahme): Klemmenkurzschluss J3, J8 und Kurzschluss am Systembus"""
from LA1_tab16 import *
O2=dict(wandler=False,antriebe=False); S17={}
for n,f in (('heute',lambda e:{}),('K4',K4),('OE47',OE47),('Kern',KERN)): S17[n+' o.beides']=(lambda e,f=f: dict(f(e),**O2))
if __name__=='__main__': rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),{k:S17[k] for k in (sys.argv[3].split(',') if len(sys.argv)>3 else S17)},nproc=2,maxz=500)
