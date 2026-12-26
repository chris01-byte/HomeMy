#!/usr/bin/python3.12
"""LA2: Vergleich mit der Schiedsrechnung ZT1 ohne Wandler (glatter Vorgang, keine eFuse-Einflüsse), gleiche Eingangswerte, beide Löser"""
import sys; sys.dont_write_bytecode=True
from LA2_pmu import *
import ZT1s_modell as ZM
F=ZM.feld(datei=R+'ZT1s/matrix_best.pkl')
Z=dict(Lq=.9e-6,Rq=.050,wandler=0,kMLCC=.95,Vbr1=51.3,Vbr2=51.,trev=.52e-6,T1=1.25,RD2=0.,LD2=0.)
print('Strom Akku | LA2: U1 sperrt nach, Strom min, VS min, Bus max | ZT1s: dieselben Größen')
for I,U in ((20,38),(30,38),(45,38),(60,38),(80,38),(30,34),(45,34)):
    n=pmu(**Z,U0=U,IA3=I/2,IA5=I/2,toff2=1e-6); e=n.lauf(26e-6)
    O=ZM.lauf([dict(E_=U,I0=I,WANDLER=0.,IPC=0.,I5=0.)],F)[0]; q=dict(zip(ZM.AUS,O))
    print('%3d A %d V | %5.2f µs %6.1f A %6.1f V %5.1f V | %5.2f µs %6.1f A %6.1f V %5.1f V'%(I,U,(e['U1']['trev']-1e-6)*1e6,e['U1']['Imin'],e['U1.VS']['min'],e['SYS']['max'],q['t_trip']*1e6 if q['t_trip']<1 else q['t_trip'],q['i_min'],q['vs_min'],q['bus_max']))
