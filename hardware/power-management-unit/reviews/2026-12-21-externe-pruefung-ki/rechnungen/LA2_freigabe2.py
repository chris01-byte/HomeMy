#!/usr/bin/python3.12
"""LA2: Nachrechnung für die Endfassung: (a) Hauptschalter auf ohmschen Fehler am Systembus 5 mOhm bis 8 Ohm mit und ohne 220 µF, (b) Freigabe des Motion-Gates mit R400 = 10 kOhm, (c) Hochlauf in den Elko mit PSMN1R0-100ASE."""
from LA2_freigabe import *
if __name__ == '__main__':
    print('(a) Hauptschalter auf Fehler am Systembus, Rl 5 mOhm..8 Ohm; Spalten:', R)
    for t in ('ASF10', 'ASE10'):
        for ck in (0., 220e-6):
            for nm, k in (('typisch, 0,3 V', dict(dv2=.3, dv3=.3)), ('ungünstig 39 µA/134 A, 0,5 V', dict(dv2=.5, dv3=.5, Iv=39e-6, Iscp=134., tscp=9.2e-6, kiss=1.3))):
                o = haupt(t, Rl=R, CK=ck, RK=.04, tend=60e-3, dt=1e-6, **k); print(' %s CK %3.0f µF %-32s SOA %s\n%62s T   %s\n%62s aus %s ms' % (t, ck * 1e6, nm, o['soa'], '', o['T'], '', o['taus'] * 1e3))
    print('(b) Freigabe, Abbruch 12 A / 0,2 ms / Nullabgleich, R400 1 k, 4,7 k, 10 k')
    for r4 in (1e3, 4.7e3, 1e4):
        for nm, k in (('typisch 60 °C, 0,4 V', typ), ('97 °C, 0,5 V', w65), ('97 °C, ein FET', ung)): print('  R400 %5.0f %-22s %s' % (r4, nm, schl(beste('ASE14', 12., .2e-3, FI, -1., dict(k, R400=r4)))))
    print('    normaler Hochlauf mit R400 10 k'); C = np.array([2508, 4331, 5500, 6670, 7500]) * 1e-6
    for VB, c4 in ((12., 47e-9), (13., 47e-9 * .95)): o = motion('ASE14', Rl=1e9, Ib=2., Iv=VB, C400=c4, CK=C, Tc=97., dv2=9., R400=1e4); print('  VBST %.0f V: I max' % VB, o['I'], 'SOA', o['soa'], 'T', o['T'])
    print('(c) Einschalten in 0/220/264 µF, 75 µA, 60 °C'); C = np.array([0, 220, 264]) * 1e-6
    for t in ('ASF10', 'ASE10'):
        for nm, k in (('gleich', dict()), ('0,3 V', dict(dv2=.3, dv3=.3)), ('ein FET', dict(dv2=9., dv3=9., kiss=.6, kgd=.35))): o = haupt(t, CK=C, RK=.02, Iv=75e-6, **k); print('  %s %-8s I %s A, E %s J, SOA %s, T %s °C' % (t, nm, o['I'], o['E'], o['soa'], o['T']))
