#!/usr/bin/env python3
"""B09: Einschalten von U3/U4 (TPS26631) in die Eingangskapazität der Wandler, mit Rampe, Strombegrenzung, Wärmeregelung und Wandlerlast.

Modell
  Rampe  V_soll(t) = SR * t (SR aus B09_schwellen: 1806/2273/2768 V/s)            SLVSE94G S. 7, 18
  Strom  höchstens I(OL) (kein 2x-Puls im Anlauf, S. 23)                          S. 7
  Wärme  Sperrschicht wird auf T(J_REG) 136 Grad C (min) geregelt; Zeitgrenze 2,3 s (min) ab Eingriff, dann verriegelt (MODE offen), S. 8, 9, 18
  Zth    aus Bild 6-18 (S. 12, EVM, TSD 165 Grad C), zuzüglich des Mehrwerts dieser Platine (nur ein Via im Pad) aus B09_zth_platine.txt
  Last   Wandler nimmt ab V_ein konstante Leistung P auf (ungünstig: ohne eigenen Sanftanlauf), unter V_aus gar keine; Neustartpause 50 ms
Annahmen: DDR-30L-5 Eingangskapazität aus Haltezeit 18 ms bei 48 V, 30 W/86 %, Ausschalten bei 17 V: C = 2 P t/(48^2-17^2).
PC-Wandler ohne Daten: 470, 1000, 2200, 4700 uF; Beginn der Leistungsaufnahme bei 8 V (requirements PC-001: Eingang 8...55 V).
"""
import math
import numpy as np
from scipy.optimize import nnls

# (P in W, t in s) aus Bild 6-18 für 25 und 85 Grad C abgelesen
B25 = [(360, .6e-3), (200, 1.2e-3), (120, 2.3e-3), (90, 3.5e-3), (60, 7e-3), (45, 12e-3), (30, 28e-3), (20, 57e-3), (12.5, .13), (10, .45), (6, 1.9)]
B85 = [(360, .33e-3), (200, .7e-3), (120, 1.4e-3), (90, 2e-3), (60, 2.9e-3), (30, 9e-3), (20, 22e-3), (10, .095), (6, .45), (3, 2.7)]
pt = sorted([(t, 140 / p) for p, t in B25] + [(t, 80 / p) for p, t in B85])
# Mehrwert der Platine gegenüber einem Pad mit 9 Vias (B09_zth_platine.txt)
D = [(.001, .01), (.01, .38), (.02, .77), (.05, 1.75), (.1, 2.93), (.2, 4.38), (.5, 5.76), (1, 6.42), (2.5, 7.17), (5, 7.63)]
dz = lambda t: float(np.interp(math.log(t), [math.log(a) for a, _ in D], [b for _, b in D])) if t > .001 else 0.0
TAU = np.array([2e-4, 6e-4, 2e-3, 6e-3, 2e-2, 6e-2, .2, .6, 2, 6])


def foster(mehr):
    A = np.array([[1 - math.exp(-t / x) for x in TAU] for t, _ in pt])
    b = np.array([z + (dz(t) if mehr else 0) for t, z in pt])
    w = 1 / b
    r, _ = nnls(A * w[:, None], b * w)
    return r


R_EVM, R_PLAT = foster(False), foster(True)
zth = lambda r, t: float((r * (1 - np.exp(-t / TAU))).sum())
print('Zth (K/W)      ' + ' '.join('%8s' % ('%g s' % t) for t in (.001, .01, .03, .1, .3, 1, 2.5)))
print('EVM (Bild 6-18)' + ' '.join('%8.2f' % zth(R_EVM, t) for t in (.001, .01, .03, .1, .3, 1, 2.5)))
print('diese Platine  ' + ' '.join('%8.2f' % zth(R_PLAT, t) for t in (.001, .01, .03, .1, .3, 1, 2.5)))


def anlauf(vb, c, iol, ta, p_last=0.0, v_ein=8.0, v_aus=7.0, verz=0.0, sr=2273.0, treg=136.0, grenze=2.3, r=R_PLAT, t_max=4.0, sanft=0.0):
    # Rückgabe: hochgelaufen, wenn der Ausgang den Bus erreicht und die Last läuft; sonst nach 'grenze' in der Wärmeregelung verriegelt
    v = t = 0.0
    T = np.zeros(len(TAU))
    ein = None
    pause = 0.0
    tj_max, e, t_reg0, i_max = ta, 0.0, None, 0.0
    neustarts = 0
    dt = 2e-5
    ex, gz = np.exp(-dt / TAU), r * (1 - np.exp(-dt / TAU))
    s = gz.sum()
    while t < t_max:
        i_l = 0.0
        if v >= v_ein and ein is None and t >= pause:
            ein = t
        if ein is not None and v < v_aus:
            ein, pause, neustarts = None, t + .05, neustarts + 1
        if ein is not None and t - ein >= verz:
            f = min(1.0, (t - ein - verz) / sanft) if sanft > 0 else 1.0
            i_l = f * p_last / max(v, 1.0)
        v_ziel = min(sr * t, vb)
        i = max(0.0, c * (v_ziel - v) / dt + i_l)
        i = min(i, iol)
        T0 = T * ex
        p_grenz = max(0.0, (treg - ta - T0.sum()) / s)
        if (vb - v) * i > p_grenz and vb - v > .05:
            i = p_grenz / (vb - v)
            if t_reg0 is None:
                t_reg0 = t
        p = max(0.0, (vb - v) * i)
        T = T0 + p * gz
        tj_max = max(tj_max, ta + T.sum())
        e += p * dt
        i_max = max(i_max, i)
        v = max(0.0, v + (i - i_l) / c * dt)
        t += dt
        if v >= vb - .15 and t > vb / sr and (p_last == 0 or (ein is not None and t - ein >= verz + sanft)):
            return dict(ok=True, t=t, tj=tj_max, e=e, i=i_max, reg=t_reg0 is not None, neu=neustarts, v=v)
        if t_reg0 is not None and t - t_reg0 > grenze:
            return dict(ok=False, t=t, tj=tj_max, e=e, i=i_max, reg=True, neu=neustarts, v=v)
    return dict(ok=False, t=t, tj=tj_max, e=e, i=i_max, reg=t_reg0 is not None, neu=neustarts, v=v)


def zeile(txt, r):
    print('   %-66s %-11s t=%6.0f ms  Tj,max=%4.0f  E=%5.2f J  Ispitze=%.2f A  Wärmeregelung %-4s Einbrüche %d  V=%.1f' %
          (txt, 'hochgelaufen' if r['ok'] else 'VERRIEGELT', r['t'] * 1e3, r['tj'], r['e'], r['i'], 'ja' if r['reg'] else 'nein', r['neu'], r['v']))


c_ddr = 2 * 30 / .86 * .018 / (48 ** 2 - 17 ** 2)
print('\nDDR-30L-5: aus der Haltezeit geschätzte Eingangskapazität %.0f uF' % (c_ddr * 1e6))
print('\nU4 -> DDR-30L-5 (Start ab 18 V, 120 ms Verzug, 85 ms Anstieg auf volle Last 34,9 W), I(OL) min 1,82 A')
for vb in (28.0, 36.0, 42.0):
    for c in (c_ddr, 1.5e-3):
        for ta in (25.0, 70.0):
            zeile('Bus %.0f V, C %.0f uF, Platine %.0f Grad C, 30 W Last' % (vb, c * 1e6, ta), anlauf(vb, c, 1.817, ta, 34.9, 18.0, 17.0, .12, sanft=.085))
print('\nU3 -> PC-Wandler, ohne Last im Anlauf (I(OL) min 2,75 A)')
for vb in (28.0, 42.0):
    for c in (470e-6, 1e-3, 2.2e-3, 4.7e-3, 1e-2, 2e-2):
        zeile('Bus %.0f V, C %.0f uF, Platine 70 Grad C' % (vb, c * 1e6), anlauf(vb, c, 2.752, 70.0))
print('\nU3 -> PC-Wandler, der ab 8 V sofort konstante Leistung zieht (ungünstigster Fall, ohne Sanftanlauf und Verzug)')
for vb in (28.0, 42.0):
    for c in (470e-6, 1e-3, 2.2e-3):
        for p in (5.0, 10.0, 20.0, 40.0, 65.0):
            zeile('Bus %.0f V, C %.0f uF, Platine 70 Grad C, Last %.0f W ab 8 V' % (vb, c * 1e6, p), anlauf(vb, c, 2.752, 70.0, p, 8.0, 7.0))
print('\nEinschalten auf Kurzschluss (42 V, 70 Grad C): mittlere Verlustleistung in der Wärmeregelung')
r = anlauf(42.0, 1.0, 3.209, 70.0, t_max=3.0)
print('   E = %.1f J in %.2f s = %.1f W, danach verriegelt' % (r['e'], r['t'], r['e'] / r['t']))

print('\nÜbersicht U3 -> PC-Wandler bei 42 V: Zeit bis hochgelaufen in ms, "LATCH" = nach 2,3...2,54 s verriegelt')
print('Wandler nimmt ab 8 V die angegebene Leistung auf (Eigenverbrauch, Laden des Ausgangs, PC im Standby)')
for titel, ta, treg, gr, r_, iol in (('typisch: Platine 40 Grad C, Regelung 145 Grad C, 2,54 s', 40.0, 145.0, 2.54, R_PLAT, 2.98),
                                     ('ungünstig: Platine 70 Grad C, Regelung 136 Grad C, 2,3 s', 70.0, 136.0, 2.3, R_PLAT, 2.752)):
    for cd, sr in ((22, 2273.0), (100, 500.0), (330, 151.5)):
        print('  %s, C(dVdT) %d nF' % (titel, cd))
        print('     Last ab 8 V ->' + ''.join('%8s' % ('%.0f W' % p) for p in (0, 1, 2, 3, 5, 10, 20)))
        for c in (220e-6, 470e-6, 680e-6, 1e-3, 1.5e-3, 2.2e-3):
            z = []
            for p in (0, 1, 2, 3, 5, 10, 20):
                a = anlauf(42.0, c, iol, ta, float(p), 8.0, 7.0, sr=sr, treg=treg, grenze=gr, r=r_)
                z.append('%8.0f' % (a['t'] * 1e3) if a['ok'] else '%8s' % 'LATCH')
            print('     C %5.0f uF     ' % (c * 1e6) + ''.join(z))

print('\nEinfluss der Einschaltschwelle des PC-Wandlers (42 V, C 1000 uF, ungünstig: Platine 70 Grad C, 136 Grad C, 2,3 s, I(OL) 2,75 A, C(dVdT) 22 nF)')
print('     Schwelle ein/aus ->' + ''.join('%9s' % ('%g/%g V' % s) for s in ((8, 7), (14, 12), (20, 18), (26, 24), (32, 30))) + '   |  20/18 V und 120 ms Verzug')
for p in (2, 5, 10, 20, 40, 65):
    z = []
    for ein, aus in ((8, 7), (14, 12), (20, 18), (26, 24), (32, 30)):
        a = anlauf(42.0, 1e-3, 2.752, 70.0, float(p), ein, aus)
        z.append('%9.0f' % (a['t'] * 1e3) if a['ok'] else '%9s' % 'LATCH')
    a = anlauf(42.0, 1e-3, 2.752, 70.0, float(p), 20.0, 18.0, .12)
    print('     Last %3.0f W          ' % p + ''.join(z) + '   |  ' + ('%.0f ms' % (a['t'] * 1e3) if a['ok'] else 'LATCH'))
