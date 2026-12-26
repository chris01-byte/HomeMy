#!/usr/bin/python3.12
"""LA1: Einschalten in Kurzschluss und Teilkurzschluss: Hauptschalter (heute ASF, Vorschlag 1R0-ASE), Motion-Gate mit und ohne Abbruch der Firmware."""
from LA1_soa import *
aus=open(R+'LA1_soa3.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
p('\n3) Motion-Gate auf Widerstand (Tmb 60 und 97 °C). a) ohne Abbruch; b) Abbruch 15 A alle 0,2 ms; dVth ±0,125 V bzw. einer trägt alles; Nullfehler +2 A')
for Tm in (60.,97.):
    for nm,kw in (('ohne Abbruch',dict(abbr=False)),('15 A/0,2 ms',dict()),('15 A/0,2 ms, einer allein',dict(dvth=(0,2.))),('17 A/0,5 ms, einer allein',dict(dvth=(0,2.),Is=17.,Ts=.5e-3)),('15 A/0,2 ms, C400/R34 = 220n/39k',dict(dvth=(0,2.),C400=220e-9,Rpu=39e3))):
        z=[]
        for Rk in (.005,.1,.3,.5,1.,2.,2.7,4.,8.):
            r=motion(Rk,Tmb=Tm,**kw); z.append('%g Ohm: %.0f A %.0f °C %.2f %s'%(Rk,r['I'],r['Tj'],r['nutz'],{'Firmware':'F','U2':'U','eingeschaltet':'E','Ende':'-'}[r['grund']]))
        p('  Tmb %2.0f %-34s '%(Tm,nm)+' | '.join(z))

p('\n4) Normaler Hochlauf auf entladene Antriebe (4,3 mF) mit Dauerlast 0/5 A, Abbruch 15 A/0,2 ms, Nullfehler +2 A')
for il in (0.,5.):
    for cb in (.94e-3,4.3e-3,7.7e-3):
        r=motion(1e5,Cbus=cb,Ilast=il,nul=2.0); p('  C %.1f mF, Last %.0f A: Strom max %.1f A, Tj %.0f °C, SOA %.2f, %s nach %.0f ms'%(cb*1e3,il,r['I'],r['Tj'],r['nutz'],r['grund'],r['t']*1e3))
