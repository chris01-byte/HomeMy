#!/usr/bin/python3.12
"""LA2: Freigabe des Motion-Gates auf Kurzschluss, Widerstand und normale Last; mit und ohne Abbruch durch die Firmware; Einschalten des Hauptschalters auf Buskurzschluss. IMON-Filter der Platine 6,98 kOhm x 110 nF = 0,77 ms."""
from LA2_langsam import *
np.set_printoptions(precision=2, suppress=True, linewidth=230)
R = np.array([.005, .015, .05, .1, .2, .3, .5, .8, 1.2, 2., 2.8, 3.5, 5., 8.])
def schl(o): return 'SOA %.2f bei %5.3g Ohm | T %3.0f °C bei %5.3g Ohm | Abschaltstrom %.0f A | I max %.0f A' % (o['soa'].max(), R[o['soa'].argmax()], o['T'].max(), R[o['T'].argmax()], o['Iaus'].max(), o['I'].max())
typ = dict(Tc=60., dv2=.4); w65 = dict(Tc=97., dv2=.5, U0=42., Iv=13., kiss=.75, CK=6670e-6, Rq=.024); ung = dict(Tc=97., dv2=9., U0=42., Iv=13., kiss=.75, CK=6670e-6, Rq=.024)
FI = 7.7e-4; FI33 = 6.98e3 * 43e-9
def beste(t, Iab, takt, tau, off, k): # ungünstigste Phase aus 8
    o = [motion(t, Rl=R, Iab=Iab, takt=takt, tau_imon=tau, off=off, verzug=1.1e-4, phase=p, **k) for p in np.arange(0, 1, .125)]; return {q: np.max([x[q] for x in o], 0) for q in ('soa', 'T', 'I', 'Iaus')}
if __name__ == '__main__':
    for t in ('ASE14', 'ASE10'):
        print('== Q7/Q8 =', t)
        for nm, k in (('typisch 60 °C, 0,4 V', typ), ('97 °C, 0,5 V', w65), ('97 °C, ein FET', ung)): print('  heute                              %-22s %s' % (nm, schl(motion(t, Rl=R, **k))))
        for Iab in (10., 12., 15.):
            for takt, tau, tn in ((1e-3, FI, '1 ms'), (.5e-3, FI, '0,5 ms'), (.2e-3, FI, '0,2 ms'), (.2e-3, FI33, '0,2 ms, C251 33 nF')):
                for nm, k in (('typisch 60 °C, 0,4 V', typ), ('97 °C, 0,5 V', w65), ('97 °C, ein FET', ung)): print('  %2.0f A, %-20s Fehler -1 A %-22s %s' % (Iab, tn, nm, schl(beste(t, Iab, takt, tau, -1., k))))
    print('Normaler Hochlauf: größter Strom hinter dem Filter, 2 A Grundlast'); C = np.array([2508, 4331, 5500, 6670, 7500]) * 1e-6
    for VB, c4 in ((12., 47e-9), (13., 47e-9 * .95)): o = motion('ASE14', Rl=1e9, Ib=2., Iv=VB, C400=c4, CK=C, Tc=97., dv2=9.); print('  VBST %.0f V, C400 %.1f nF: I max' % (VB, c4 * 1e9), o['I'], 'SOA', o['soa'], 'T', o['T'])
    print('\nHauptschalter auf Buskurzschluss (5 mOhm): gleiche FET / 0,2 / 0,3 / 0,5 V / ein FET'); d = np.array([0, .2, .3, .5, 9.])
    for t in ('ASF10', 'ASE14', 'ASE10'):
        for nm, k in (('typisch 55 µA, 120 A, 60 °C', dict()), ('ungünstig 39 µA, 134 A, 9,2 µs, 60 °C', dict(Iv=39e-6, Iscp=134., tscp=9.2e-6, kiss=1.3)), ('typisch, 25 °C', dict(Tc=25.))): o = haupt(t, Rl=.005, dv2=d, dv3=d, tend=40e-3, dt=1e-6, **k); print('  %s %-40s SOA %s T %s °C, E %s J, Aus nach %s ms' % (t, nm, o['soa'], o['T'], o['E'], o['taus'] * 1e3))
