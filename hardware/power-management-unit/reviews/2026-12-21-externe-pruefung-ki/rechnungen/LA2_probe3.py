#!/usr/bin/python3.12
"""LA2: Vergleich des eigenen Modells mit bekannten Ergebnissen anderer Rechnungen am selben Fall
 (a) Stopp des Motion-Gates: Schiedsrechnung ZT1 (eigenes Verfahren und ngspice, ZT1s/spice_gegenprobe.txt)
 (b) Kurzschluss an J3, am Systembus und an J9 mit typischen Werten: W03 (W03_c, W03_neu)"""
import sys; from LA2_pmu import *
Z=dict(Lq=.9e-6,Rq=.050,C_PC=300e-6,ESR_PC=.06,LkPC=.45e-6,RkPC=.03,C_5V=100e-6,ESR_5V=.1,Lk5=.3e-6,L_5V=.2e-6,Rk5=.03,kMLCC=.95,Vbr1=51.3,Vbr2=51.,trev=.52e-6,T1=1.25,P3=45.,P4=15.,RD2=0.,LD2=0.)
for I,U,z in ((30,38,'10,70 µs, VS 8,95 V, Strom -10,5 A, Bus 43,6 V'),(45,38,'9,46 µs, VS 4,6 V, -12,1 A, 46,6 V'),(45,34,'9,58 µs, VS 0,9 V, -12,1 A, 42,2 V'),(60,35,'6,91 µs, VS 18,0 V, -6,1 A, 48,2 V')):
    n=pmu(**Z,U0=U,IA3=I/2,IA5=I/2,toff2=1e-6); e=n.lauf(30e-6)
    print('(a) Stopp %d A, %d V: U1 sperrt nach %.2f µs, VS min %.1f V, Strom min %.1f A, Bus max %.1f V | ZT1s: %s'%(I,U,(e['U1']['trev']-1e-6)*1e6,e['U1.VS']['min'],e['U1']['Imin'],e['SYS']['max'],z))
W=dict(U0=42.)
def zeile(nm,e,z=''):
    print('%-34s SRC %.1f V | CS- %.0f/%.0f V/µs (33/100 ns) | U2 trennt %.0f A nach %.1f µs | U1 %s | Rückstrom U3/U4 %.0f/%.0f A | VS %.1f..%.1f V | IN3 %.1f..%.1f IN4 %.1f V | SYS %.1f..%.1f | VDS Q7 %.0f Q9 %.0f Q13 %.0f | C-A %.0f OUT-VS %.1f | EN %.2f | %d Schritte F%d %s'%(nm,e['U2.SRC']['min'],e['U2.CS-']['s33'],e['U2.CS-']['s100'],e['U2']['Ioff'],(e['U2']['toff'])*1e6-1,'%.0f A nach %.1f µs'%(e['U1']['Ioff'],e['U1']['toff']*1e6-1) if e['U1']['toff']>0 else '-',-e['E_E3']['Imin'],-e['E_E4']['Imin'],e['U1.VS']['min'],e['U1.VS']['max'],e['U3.IN']['min'],e['U3.IN']['max'],e['U4.IN']['max'],e['SYS']['min'],e['SYS']['max'],e['F_Q7']['vds'],e['F_Q9']['vds'],e['F_Q13']['vds'],e['U1.C-A']['max'],e['U1.OUT-VS']['min'],e['U1.EN']['min'],e['schritte'],e['fehler'],z))
print('(b) W03 typisch, Klemme J3: SRC -63,2 V, 110 V/µs (33 ns), 271 A, Rückstrom U3 133 A, VS 8,7..58,2 V, IN3 64,4 V'); zeile('J3/J4 Klemme',pmu(**W,fehler='J3',LF=30e-9,RF=2e-3).lauf(40e-6))
print('    W03 typisch, Armkabel 1 m: SRC -24,3 V, 46,8 V/µs, 148 A, 58,5 A, VS bis 54,5, IN3 56,5 V'); zeile('Armkabel 1 m',pmu(**W,fehler='J3',LF=.75e-6+5e-9,RF=14.9e-3).lauf(60e-6))
print('    W03 Median Systembus 15 nH, Gate leitet: VS -3,6..62,2, Rückstrom 179 A; gesperrt: VS -10,4..65,6 V, 230 A'); zeile('Systembus 15 nH, Motion ein',pmu(**W,fehler='SYS',LF=15e-9,RF=3e-3).lauf(40e-6)); zeile('Systembus 15 nH, Motion aus',pmu(**W,fehler='SYS',LF=15e-9,RF=3e-3,motion=0).lauf(40e-6))
print('    W03 J9 am Stecker typisch 68 V (Kern) und 75 bis 90 V (ngspice)'); zeile('J9 am Stecker',pmu(**W,fehler='J9',LF=30e-9,RF=5e-3).lauf(20e-6)); zeile('J9 0,3 m',pmu(**W,fehler='J9',LF=255e-9,RF=21e-3).lauf(20e-6)); zeile('J9 1 m',pmu(**W,fehler='J9',LF=780e-9,RF=57e-3).lauf(20e-6)); zeile('J10 am Stecker',pmu(**W,fehler='J10',LF=30e-9,RF=5e-3).lauf(20e-6))
print('Laufzeiten: '); import time; t=time.time(); pmu(**W,fehler='J3',LF=30e-9,RF=2e-3).lauf(40e-6); print('  ein Fall %.2f s'%(time.time()-t))
