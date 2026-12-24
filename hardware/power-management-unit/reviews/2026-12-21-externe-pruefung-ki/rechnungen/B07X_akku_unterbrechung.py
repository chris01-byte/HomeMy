#!/usr/bin/env python3
"""B07X: Zerfall von BATT_SENSED_P, AON_LDO_IN und AON_3V3 nach dem Abreissen des Akkus (eigene Rechnung, Euler 5 us).

Kapazitaeten (Netzliste): AON_3V3 = C201 1 uF + 20 x 100 nF (C210-C220, C227, C229-C233, C255-C257) = 3,0 uF nominal;
AON_LDO_IN = C200 100 nF/100 V; BATT_SENSED_P = C1 100 nF/100 V, C242 10 nF ueber R225, D1 (TVS), Coss der gesperrten DGATE-FETs.
C2 (1 uF) liegt zwischen CAP und VS und traegt nicht bei, weil CAP nur ueber die Ladungspumpe gespeist wird.
Lasten: LM74930 I(Q) 665/780 uA (SNOSDF6 S. 6) bis VS-POR 2,1..2,7 V; Teiler R25+R26 533,1k, R27+R28 742k; INA228 VBUS 0,8..1 MOhm.
AON_3V3 im Ein-Zustand: R216 10k an AON_WAKE_EN, R417+R29 200k, R213+R214 110k an KILL, R202+R203 274k, R209+R210 1,887M,
  R206+R207 1,047M, R215 47k ueber U60 auf R259 330k (3,3 V vorhanden), LTC6993 55..100 uA, LTC2954 6..12 uA, Logik 0..100 uA.
LT3014B: Abfallspannung 0,12..0,36 V (3014bfb S. 4), Rueckstrom Ausgang 2..4 uA.
Schwellen: U17 K33 VIT- 2,857/2,93/2,974 V (SBVS193D S. 7), LTC2954 UVL 2,2/2,3/2,5 V (2954fb S. 3).
"""
import itertools


def lauf(u0, aon0, cb, c_aon, c_in, iq, i_ltc6993, i_ltc2954, i_logik, r_div_ina, v17, vuvl, drop, wake_nach=True):
    dt = 5e-6
    vb, vi = u0, u0 - 0.5e-3 * 9980
    va = aon0
    t = 0.0
    t17 = tuvl = tvs = None
    on = True
    while t < 0.2 and tuvl is None:
        i_res = va / 274e3 + va / 1.887e6 + va / 1.047e6 + va / 110e3 + va / (47e3 + 330e3)
        i_wake = va / 10e3 + va / 200e3 if on else 0.0
        ia = i_res + i_wake + i_ltc6993 * va / 3.34 + i_ltc2954 + i_logik
        # LDO: Regelbetrieb, sonst Abfallspannung mit rund 100 Ohm Kanalwiderstand
        soll = aon0
        i_ldo = 0.0
        if vi - drop > va and va < soll:
            i_ldo = min((vi - drop - va) / 50.0, 25e-3)
            if vi > soll + drop: i_ldo = min(i_ldo, ia + (soll - va) * 0.5)
        elif vi > soll + drop:
            i_ldo = ia
        i_f = (vb - vi) / 9980.0
        u1 = iq if vb > 2.5 else 0.05e-3
        ib = u1 + vb / 533.1e3 + vb / 742e3 + vb / r_div_ina + i_f
        vb += -ib / cb * dt
        vi += (i_f - i_ldo - 12e-6) / c_in * dt
        va += (i_ldo - ia) / c_aon * dt
        va = min(va, soll)
        vb = max(vb, 0.0)
        t += dt
        if tvs is None and vb < 2.5: tvs = t
        if t17 is None and va < v17: t17 = t; on = False
        if tuvl is None and va < vuvl: tuvl = t
    return tvs, t17, tuvl


print(__doc__)
print('Zeiten ab Sperren der Rueckstromsperre (Knoten BATT_SENSED_P vom Bus getrennt), ms')
print('%-46s %8s %8s %8s %9s' % ('Fall', 'VS<2,5V', 'U17 low', 'LTC2954', 'Fenster'))
for u0 in (42.0, 36.0, 30.0):
    r = lauf(u0, 3.343, 120e-9, 3.0e-6, 75e-9, 0.70e-3, 85e-6, 6e-6, 5e-6, 0.8e6, 2.93, 2.3, 0.20)
    print('%-46s %8.2f %8.2f %8.2f %9.2f' % ('typisch, %.0f V' % u0, *(x * 1e3 for x in r), (r[2] - r[1]) * 1e3))
ecken = []
for u0, aon0, cb, ca, ltc, lg, v17, vuvl, drop in itertools.product((30.0, 42.0), (3.193, 3.499), (90e-9, 170e-9), (2.55e-6, 3.3e-6),
                                                                (60e-6, 100e-6), (0.0, 60e-6), (2.857, 2.974), (2.2, 2.5), (0.12, 0.36)):
    r = lauf(u0, aon0, cb, ca, 75e-9, 0.72e-3, ltc, 9e-6, lg, 0.8e6, v17, vuvl, drop)
    ecken.append((r[2] - r[1], r[1], r[2], (u0, aon0, cb, ca, ltc, lg, v17, vuvl, drop)))
f = min(ecken); g = max(ecken)
print('kleinstes Fenster: U17 %.2f ms, LTC2954 %.2f ms, Fenster %.2f ms  %s' % (f[1] * 1e3, f[2] * 1e3, f[0] * 1e3, f[3]))
print('groesstes Fenster: U17 %.2f ms, LTC2954 %.2f ms, Fenster %.2f ms  %s' % (g[1] * 1e3, g[2] * 1e3, g[0] * 1e3, g[3]))
print('frueheste U17-Abschaltung %.2f ms, spaeteste LTC2954-Ruecksetzung %.2f ms' % (min(e[1] for e in ecken) * 1e3, max(e[2] for e in ecken) * 1e3))
print()
print('Spannungsluecke zwischen U17 und LTC2954: %.2f / %.2f / %.2f V' % (2.857 - 2.5, 2.93 - 2.3, 2.974 - 2.2))
# Rueckspeisung bis zur Sperre: DGATE im Regelbereich, Senkenstrom 5..13,5 uA, Ladung bis zur Sperre
print()
print('Zeit bis zur Rueckstromsperre im Regelbetrieb (kleiner Laststrom):')
for ciss, dv, i in ((3 * 17e-9, 0.35, 13.5e-6), (3 * 20e-9, 0.55, 10e-6), (3 * 24e-9, 0.75, 5e-6)):
    print('  3 x Ciss = %.0f nF, dVgs = %.2f V, I = %.1f uA -> %.1f ms' % (ciss * 1e9, dv, i * 1e6, ciss * dv / i * 1e3))
