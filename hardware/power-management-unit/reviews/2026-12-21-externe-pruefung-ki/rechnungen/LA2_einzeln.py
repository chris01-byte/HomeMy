#!/usr/bin/python3.12
"""LA2: bisherige Einzelempfehlungen für sich allein auf dem heutigen Stand A3: was sie bewirken und was sie verletzen. Aufruf: LA2_einzeln.py Teil/Teile"""
from LA2_voll import *; from LA2_saetze import *
KD = (.50, .045)
V = {'A3 heute': ({}, {}), 'C1 1 µF ohne R (N31-03)': (dict(C1typ='X7R105', C1n=1), {}), 'C1 1 µF + 0,5 Ohm': (dict(C1typ='X7R105', C1n=1, C1R=.5), {}), 'R7-R10 47 Ohm (U02-01)': (dict(R710=47.), {}), 'R7-R10 100 Ohm': (dict(R710=100.), {}), 'C21/C26 1 µF (U01-01)': (dict(Cin3='X7R105'), {}), 'C21/C26 4,7 µF': (dict(Cin3='X7S475'), {}), '10 nF an R44/R54 (T04-02)': (dict(C44=10e-9), {}), 'VS 100 Ohm + 1 µF ohne Diode (N31-04)': ({}, dict(Rvs=100., Cvs=.45e-6)), 'VS 10 kOhm + 1 µF ohne Diode (S06-03)': ({}, dict(Rvs=1e4, Cvs=.45e-6)), 'VS 100 Ohm + 1 µF + Diode': ({}, dict(Rvs=100., Cvs=.45e-6, Dvs=KD)),
     'nur Klemmdiode 15 A (B03A-01)': (dict(DNin=(.45, .010, 4e-9, 110.), INort='EIN'), {}), 'Elko 75 µF/0,3 Ohm (T04-01)': (dict(EK=(75e-6, .3, 12e-9, 'EKA'), EKkR=1.), {}), 'Elko 220 µF/40 mOhm allein': (dict(EK=(220e-6, .04, 14e-9, 'EKA')), {}), 'Diode auf R415 (B16-01)': (dict(DR415=(.45, .01, 4e-9)), {}), '5 µF nahe RSH2 (B03X-01)': (dict(MK=3), {})}
EVP = ['Stopp 45 A', 'Stopp 60 A', 'Stopp 110 A', 'Kurzschluss J3 aus 45 A', 'Kurzschluss J9', 'Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus', 'Kurzschluss Akkuzuleitung', 'Freigabe auf Kurzschluss, Trennen durch U2', 'Wackelkontakt, Bus 8 V tiefer']
if __name__ == '__main__':
    a, b = map(int, sys.argv[1].split('/')); R = {k: {e: reihe2(e, V[k], 30, seed=53) for e in EVP} for k in list(V)[a::b]}; json.dump(R, open(WK + 'einzeln_%d.json' % a, 'w'))
