#!/usr/bin/python3.12
"""LA1: Einschalten in Kurzschluss und Teilkurzschluss: Hauptschalter (heute ASF, Vorschlag 1R0-ASE), Motion-Gate mit und ohne Abbruch der Firmware."""
from LA1_soa import *
aus=open(R+'LA1_soa2.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
p('2) Hauptschalter auf Kurzschluss 5 mOhm am Systembus (Kurzschlussstufe 120 A typ. / 134 A max.)')
for typ in ('ASF','ASE1R0'):
    for T0 in (25.,60.,90.):
        for n,k in (('typ, gleiche Schwellen',dict()),('typ, 0,25 V Unterschied',dict(dvth=(0,.25,.25))),('langsam (39 uA, 134 A), 0,25 V',dict(Ig=39e-6,Ciss=(30e-9,.12e-9),Iscp=134.,RQ=23.9e-3,dvth=(0,.25,.25))),('typ, einer trägt alles',dict(dvth=(0,2,2)))):
            r=haupt(typ,Rs=5e-3,T0=T0,C=1e-6,**k); p('  %-7s Tmb %2.0f  %-34s I %4.0f A | je FET %4.0f A bei %.0f V, E %.2f J, t_eq %.2f ms | SOA-Ausnutzung %.2f | Tj %.0f °C'%(typ,T0,n,r['I'],r['Ifet'],r['ve'],r['E'],r['te']*1e3,r['nutz'],r['Tj']))
p('\n3) Motion-Gate auf Widerstand (Tmb 60 und 97 °C). a) ohne Abbruch; b) Abbruch 15 A alle 0,2 ms; dVth ±0,125 V bzw. einer trägt alles; Nullfehler +2 A')
for Tm in (60.,97.):
    for nm,kw in (('ohne Abbruch',dict(abbr=False)),('15 A/0,2 ms',dict()),('15 A/0,2 ms, einer allein',dict(dvth=(0,2.))),('17 A/0,5 ms, einer allein',dict(dvth=(0,2.),Is=17.,Ts=.5e-3)),('15 A/0,2 ms, C400/R34 = 220n/39k',dict(dvth=(0,2.),C400=220e-9,Rpu=39e3))):
        z=[]
        for Rk in (.005,.1,.3,.5,1.,2.,2.7,4.,8.):
            r=motion(Rk,Tmb=Tm,**kw); z.append('%g Ohm: %.0f A %.0f °C %.2f %s'%(Rk,r['I'],r['Tj'],r['nutz'],{'Firmware':'F','U2':'U','eingeschaltet':'E','Ende':'-'}[r['grund']]))
        p('  Tmb %2.0f %-34s '%(Tm,nm)+' | '.join(z))
