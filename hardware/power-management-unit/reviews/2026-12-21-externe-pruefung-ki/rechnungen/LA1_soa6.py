#!/usr/bin/python3.12
"""LA1: Q1 bis Q3 als PSMN1R4-100ASE (lieferbar, schon an Q7 bis Q10) im Vergleich mit PSMN1R0-100ASF (heute) und PSMN1R0-100ASE: Einschalten auf Kurzschluss am Systembus und auf den Pufferkondensator"""
from LA1_soa import *
aus=open(R+'LA1_soa6.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
C={'ASF':(24.0e-9,33.6e-9,.123e-9),'ASE1R0':(26.0e-9,36.5e-9,.137e-9),'ASE':(18.6e-9,26.0e-9,.115e-9)}   # Ciss typ/max, Crss typ (Datenblätter)
NM={'ASF':'PSMN1R0-100ASF','ASE1R0':'PSMN1R0-100ASE','ASE':'PSMN1R4-100ASE'}
p('Hauptschalter auf Kurzschluss 5 mOhm am Systembus, Kurzschlussstufe 120 A typ./134 A max., Ciss je Typ aus dem Datenblatt')
for T0 in (60.,90.):
    for typ in ('ASF','ASE1R0','ASE'):
        z=[]
        for n,k in (('gleich',dict(Ciss=(C[typ][0],C[typ][2]))),('0,25 V Unterschied',dict(Ciss=(C[typ][0],C[typ][2]),dvth=(0,.25,.25))),('langsam, 0,25 V',dict(Ig=39e-6,Ciss=(C[typ][1],C[typ][2]),Iscp=134.,RQ=23.9e-3,dvth=(0,.25,.25))),('einer allein',dict(Ciss=(C[typ][0],C[typ][2]),dvth=(0,2,2))),('einer allein, langsam',dict(Ig=39e-6,Ciss=(C[typ][1],C[typ][2]),Iscp=134.,RQ=23.9e-3,dvth=(0,2,2)))):
            r=haupt(typ,Rs=5e-3,T0=T0,C=1e-6,**k); z.append('%s: %.0f A, %.2f J, %.2f ms, SOA %.2f, %.0f °C'%(n,r['Ifet'],r['E'],r['te']*1e3,r['nutz'],r['Tj']))
        p('  %-15s %2.0f °C | '%(NM[typ],T0)+' | '.join(z))
p('Hauptschalter lädt den Pufferzweig (264 uF, 0,17 Ohm), einer trägt alles, 60 °C')
for typ in ('ASF','ASE1R0','ASE'):
    r=haupt(typ,C=265e-6,RC=.17,T0=60.,dvth=(0,2,2),Ig=80e-6,Ciss=(C[typ][0]*.7,C[typ][2])); p('  %-15s Strom %.0f A, %.2f J, SOA %.2f, %.0f °C'%(NM[typ],r['I'],r['E'],r['nutz'],r['Tj']))
p('Durchlassverluste bei 50 A, drei parallel, 100 °C (max.): 1R0-ASF/ASE 1,7 mOhm -> %.1f W zusammen; 1R4-ASE 2,2 mOhm -> %.1f W zusammen'%(50**2*1.7e-3/3,50**2*2.2e-3/3))
