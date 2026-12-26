#!/usr/bin/python3.12
"""LA1: Kern allein (K1 bis K11 ohne Z1 bis Z4, D2 wie heute angeschlossen, C1 = 0,47 uF): hält er alle geforderten Ereignisse außer dem Kurzschluss am Systembus?"""
from LA1_tab12 import *
def KERN(e):
    q=dict(K4(e)); [q.pop(x) for x in('VSRC','CS1F','CSR','u11','D2')]; return dict(q,C1=(.47e-6,'CX7R',0.))
def KERN1(e): return dict(KERN(e),C1=(1e-6,'CX7S',0.))
S16={'Kern':KERN,'Kern C1 1u':KERN1}
if __name__=='__main__': rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),{k:S16[k] for k in sys.argv[3].split(',')},nproc=2,maxz=int(sys.argv[4]) if len(sys.argv)>4 else 520)
