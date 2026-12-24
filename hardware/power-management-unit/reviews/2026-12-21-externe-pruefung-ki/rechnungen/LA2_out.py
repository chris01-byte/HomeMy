#!/usr/bin/python3.12
"""LA2: OUT von U3/U4 beim Kurzschluss an J9/J10: größere Schottkydiode, Widerstand vor C22/C27"""
from LA2_voll import *; from LA2_saetze import *
V={'K':K,'Diode V15P10':dict(K,DOut=(.45,.010,3e-9)),'V15P10 + 0,47 Ohm vor C22/C27':dict(K,DOut=(.45,.010,3e-9),RC22=.47),'V15P10 + 1 Ohm':dict(K,DOut=(.45,.010,3e-9),RC22=1.),'nur 0,47 Ohm':dict(K,RC22=.47)}
print('U3/U4.OUT kleinster Wert (typ / ungünstigste von 24 Ziehungen / Ecke), IN größter Wert, Dauer unter -0,3 V nicht ausgewertet')
for k,s in V.items():
    Z=[]
    for ev,q in (('Kurzschluss J9','U3'),('Kurzschluss J10','U4')):
        T,W=reihe2(ev,(s,PK),24,seed=5); o=[w[q+'.OUT|min'] for w in W]; i=[w[q+'.IN|max'] for w in W]; z=[a for a,t in zip(o,T) if t[0]=='z']; e=[a for a,t in zip(o,T) if t[0]!='z' and t!='typ']
        Z.append('%s OUT %.1f / %.1f / %.1f V, IN max %.1f / %.1f V'%(ev[12:],o[0],min(z),min(e),i[0],max(i)))
    print('  %-32s %s'%(k,' | '.join(Z)),flush=True)
