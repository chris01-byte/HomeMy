#!/usr/bin/python3.12
"""LA1: Ergänzung zur Motion-Rampe: ein Transistor allein ohne Abbruch, Restfehler des Nullabgleichs, kleinerer C251"""
from LA1_soa import *
aus=open(R+'LA1_soa4.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
for Tm in (60.,97.):
    for nm,kw in (('ein Transistor allein, ohne Abbruch',dict(abbr=False,dvth=(0,2.))),('Paar, 15 A, Nullfehler −2 A, 0,2 ms',dict(nul=-2.)),('einer allein, 15 A, Nullfehler −2 A, 0,2 ms',dict(nul=-2.,dvth=(0,2.))),('einer allein, 15 A, 0,2 ms, C251 33 nF',dict(dvth=(0,2.),tau=(67e-6,.22e-3))),('einer allein, 15 A, −2 A, C251 33 nF',dict(nul=-2.,dvth=(0,2.),tau=(67e-6,.22e-3)))):
        z=[]
        for Rk in (.005,.1,.3): r=motion(Rk,Tmb=Tm,**kw); z.append('%g Ohm: %.0f A, %.0f °C, SOA %.2f %s'%(Rk,r['I'],r['Tj'],r['nutz'],r['grund']))
        p('Tmb %2.0f %-45s '%(Tm,nm)+' | '.join(z))
