#!/usr/bin/env python3
"""B09: Schwellen, Strombegrenzung, Rampe und Verluste von U3/U4 (TPS26631RGER) als min/typ/max.

Eingangswerte
  TPS2663 SLVSE94G (Juni 2024): S. 5 Grenzwerte, S. 6-9 Kennwerte (-40...125 Grad C), S. 16 Bild 8-1 (SHDN: 1 MOhm nach 2,7 V,
  Vergleicher 0,8 V), S. 18 Gl. 1/2 (dV/dt), S. 22 Gl. 5 (ILIM), S. 28 Tab. 8-1.
  Widerstände laut Netzliste/Stückliste: RT0805BRD07... 0,1 % 25 ppm/K; RC0805FR 1 % 100 ppm/K. Temperaturhub 65 K (25 -> 90 Grad C).
  C20/C25 22 nF C0G 5 %.
"""
from itertools import product

TR = 0.001 + 25e-6 * 65       # RT 0,1 %
TC = 0.01 + 100e-6 * 65       # RC 1 %


def teiler(v_min, v_typ, v_max, ro, ru, tol, leck):
    """Busspannung, bei der der Pin v erreicht; leck = Betrag des Pinstroms (beide Richtungen)."""
    typ = v_typ * (ro + ru) / ru
    alle = []
    for v, a, b, i in product((v_min, v_max), (1 - tol, 1 + tol), (1 - tol, 1 + tol), (-leck, leck)):
        r1, r2 = ro * a, ru * b
        alle.append(v + (v / r2 + i) * r1)
    return min(alle), typ, max(alle)


z = lambda n, t, e='V': print('%-58s min %8.3f   typ %8.3f   max %8.3f  %s' % ((n,) + t + (e,)))
print('--- Spannungsschwellen am SYS_BUS_P (bzw. am Ausgang für PGTH), U3 und U4 gleich')
uvr = teiler(1.176, 1.2, 1.224, 191e3, 10e3, TR, 150e-9); z('UVLO ein (steigend), 191k/10k', uvr)
uvf = teiler(1.09, 1.122, 1.15, 191e3, 10e3, TR, 150e-9); z('UVLO aus (fallend)', uvf)
ovr = teiler(1.176, 1.2, 1.224, 402e3, 10e3, TR, 150e-9); z('OVP aus (steigend), 402k/10k', ovr)
ovf = teiler(1.09, 1.122, 1.15, 402e3, 10e3, TR, 150e-9); z('OVP wieder ein (fallend)', ovf)
ovr_alt = teiler(1.176, 1.2, 1.224, 374e3, 10e3, TR, 150e-9); z('  zum Vergleich A2: OVP 374k/10k (Text im lesb. Plan)', ovr_alt)
pgr = teiler(1.176, 1.2, 1.224, 191e3, 10e3, TR, 150e-9); z('PGTH steigend (Ausgang gültig, 2x-Puls erlaubt)', pgr)
pgf = teiler(1.09, 1.123, 1.15, 191e3, 10e3, TR, 150e-9); z('PGTH fallend (Schnellstart nach Störung nur darüber)', pgf)

print('\n--- SHDN: 1 MOhm von SYS_BUS_P, 82 kOhm nach BATT_N; innen Quelle V_oc über R_i (Bild 8-1: 2,7 V / 1 MOhm)')


def shdn_bus(v_pin, ro, ru, voc, ri):
    return ro * (v_pin / ru + (v_pin - voc) / ri) + v_pin


def shdn_pin(v_bus, ro, ru, voc, ri):
    g = 1 / ro + 1 / ru + 1 / ri
    return (v_bus / ro + voc / ri) / g


# Leckstrom -10 uA bei 0 V ist die Obergrenze (S. 7): R_i mindestens V_oc/10 uA
faelle = [(ro, ru, voc, ri) for ro in (1e6 * (1 - TC), 1e6 * (1 + TC)) for ru in (82e3 * (1 - TC), 82e3 * (1 + TC))
          for voc, ri in ((2.48, 1e9), (2.48, 1e6), (2.7, 1e6), (3.3, 0.33e6))]
for v, n in ((2.0, 'sicher eingeschaltet (V_SHUTR max 2 V)'), (0.8, 'sicher aus / Latch gelöscht (V_SHUTF min 0,8 V)')):
    werte = [shdn_bus(v, *f) for f in faelle]
    z('Busspannung, ' + n, (min(werte), shdn_bus(v, 1e6, 82e3, 2.7, 1e6), max(werte)))
print('   ohne inneren Strom (Rechnung des Entwurfs): 82k -> %.1f V, 68k (A2) -> %.1f V' % (2 * 1082 / 82, 2 * 1068 / 68))
for vb in (28, 36, 42, 46, 50.6, 56, 60, 67):
    w = [shdn_pin(vb, *f) for f in faelle]
    print('   SHDN-Pin bei Bus %5.1f V: %.2f ... %.2f V (Grenzwert 5,5 V, empfohlen <= 5 V)' % (vb, min(w), max(w)))

print('\n--- Strombegrenzung I(OL) = 18/R(ILIM); Toleranz zwischen den Tabellenpunkten 9 kOhm (+-8 %) und 4,02 kOhm (+-7 %) linear')
iol = {}
for n, r in (('U3 PC, 6,04 kOhm', 6.04), ('U4 5 V, 9,09 kOhm', 9.09)):
    t = 0.07 + (0.08 - 0.07) * min(1, (r - 4.02) / (9 - 4.02)) + 0.001 + 25e-6 * 65
    iol[n[:2]] = (18 / r * (1 - t), 18 / r, 18 / r * (1 + t))
    z('%s  1x I(OL) (+-%.1f %%)' % (n, t * 100), iol[n[:2]], 'A')
    z('      2x I(OL), nur nach PGOOD, 20...31 ms', tuple(2 * x for x in iol[n[:2]]), 'A')
    z('      Schnellabschaltung 3x I(OL), 2,2...4,5 us', tuple(3 * x for x in iol[n[:2]]), 'A')
print('   Kurzschluss-Schnellabschaltung I(SCP) typ 45 A, 1 us; danach 1x I(OL) höchstens 129...202 ms, dann verriegelt (MODE offen)')

print('\n--- Nutzbare Leistung vor den Wandlern beim Minimum von I(OL), nach R(ON) max 53 mOhm und Leitung 1,0 mm2 2 x 1 m (35 mOhm)')
print('   Bus V | U3 min A  P_ein W  P am PC (92 %)  Reserve zu 65 W | U4 min A  P_ein W | DDR-30L-5 bei 30 W / 86 %: A   Reserve')
for vb in (27.5, 28.0, 29.0, 30.0, 31.5, 33.0, 36.0, 42.0):
    i3, i4 = iol['U3'][0], iol['U4'][0]
    p3 = (vb - i3 * 0.053) * i3
    v4 = vb
    for _ in range(20):
        i_ddr = 30 / 0.86 / v4
        v4 = vb - i_ddr * (0.053 + 0.035)
    print('   %5.1f |  %5.2f   %6.1f    %6.1f        %5.1f %%       |  %5.2f   %6.1f |            %5.2f      %4.0f %%' %
          (vb, i3, p3, p3 * 0.92, (p3 / 65 - 1) * 100, i4, i4 * vb, i_ddr, (i4 / i_ddr - 1) * 100))
print('   PC-003 nennt 3,0 A bei schwachem Akku: I(OL) min %.2f A, typ %.2f A' % iol['U3'][:2])
print('   DDR-30L-5 Überlast 110...150 %% (45 W / 86 %% = %.1f W): Strom bei 28 V %.2f A gegen I(OL) %.2f...%.2f A' % (45 / .86, 45 / .86 / 28, iol['U4'][0], iol['U4'][2]))

print('\n--- Ausgangsrampe dV/dt: I(dVdT) 1,775/2/2,225 uA, Verstärkung 23,5/25/26, C 22 nF +-5 %')
sr = (1.775e-6 * 23.5 / (22e-9 * 1.05), 2e-6 * 25 / 22e-9, 2.225e-6 * 26 / (22e-9 * 0.95))
z('Steilheit', sr, 'V/s')
for vb in (28.0, 42.0):
    z('Rampenzeit bis %.0f V' % vb, tuple(vb / s * 1e3 for s in reversed(sr)), 'ms')
print('   Einschaltverzug nach UVLO: 742 us + 49,5 us/nF x 22 nF = %.2f ms (typ)' % ((742 + 49.5 * 22) / 1e3))
print('   Ladestrom in die Wandlerkapazität (typ / max Steilheit) und Energie im FET (gleich 1/2 C V^2) bei 42 V')
for c in (100e-6, 220e-6, 470e-6, 623e-6, 1000e-6, 2200e-6, 4700e-6):
    print('      C = %5.0f uF:  %5.2f / %5.2f A   E = %5.2f J   Grenze durch I(OL) min: U3 %s, U4 %s' %
          (c * 1e6, c * sr[1], c * sr[2], 0.5 * c * 42 ** 2, 'ja' if c * sr[2] > iol['U3'][0] else 'nein', 'ja' if c * sr[2] > iol['U4'][0] else 'nein'))

print('\n--- Dauerverlust in U3/U4: I^2 R(ON) (45 mOhm max bei 85 Grad C, 53 mOhm max bei 125 Grad C) + 1,7 mA Eigenstrom')
for n, i, r, vb in (('U3 65 W bei 27,5 V', 65 / 27.5, .045, 27.5), ('U3 25 W bei 36 V', 25 / 36, .045, 36), ('U3 an der Begrenzung max', iol['U3'][2], .053, 42),
                    ('U4 DDR 30 W bei 27,5 V', 30 / .86 / 27.5, .045, 27.5), ('U4 an der Begrenzung max', iol['U4'][2], .053, 42)):
    print('   %-28s I = %.2f A   P = %.3f W' % (n, i, i * i * r + vb * 1.7e-3))
