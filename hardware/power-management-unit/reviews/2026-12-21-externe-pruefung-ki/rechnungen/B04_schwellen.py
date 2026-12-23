#!/usr/bin/env python3
"""B04.4, B04.5, B04.6, B04.9: Schwellen, Zeiten und Gate-Ansteuerung des Hauptschalters als min/typ/max.

Quellen: LM74930-Q1 SNOSDF6 (Oktober 2023): S. 6-7 UVLO 0,585/0,6/0,63 V steigend, 0,533/0,55/0,573 V fallend, Leckstrom 50 typ/200 max nA; OV wie UVLO;
  S. 7 V(OFFSET) ±2,1 mV, V(GE_SET) 82/90/97, OCP-Komparator 1,08/1,22/1,32 V, V(HV_SCP) 17,4/20/22 mV, ISCP 9,5/11/12 uA,
  TMR 65/85/97 uA (OCP), V(TMR_OC) 1,1/1,2/1,4 V, V(TMR_FLT) 1,04/1,1/1,2 V, TMR 1,94/2,97/3,5 uA (Wiederholzähler), Ladepumpe 1,3 min/2,7 typ mA, VCAP-VS 11...14,1 V,
  CAP-UVLO 5,4/6,6/7,9 V steigend; S. 8 V(AC_REV) -16/-10,5/-5 mV, Regelsenke DGATE 5 min/13,5 typ uA, HGATE 39/55/75 uA; S. 17 Gl. 3 und 4.
  Widerstände RT0805BRD07 0,1 % 25 ppm/K (Netzliste), hier ±0,1 % ±25 ppm/K x 60 K = ±0,25 % je Widerstand.
  RSH1 CSS4J-4026R-L500F ±1 %, ±100 ppm/K x 85 K = ±0,85 % (Bourns REV. 01/26 S. 1).
  C3 B32524R0336K 33 uF ±10 %; C6 C2012X5R0J476M125AC 47 uF ±20 %, X5R ±15 %, Isolationswiderstand mindestens 2 MOhm (TDK-Angabe laut Websuche, Kopie bei Arrow, nicht selbst eingesehen).
Annahmen: Isolationswiderstand von C6 fällt bis 85 °C auf 1/10 (keine Herstellerangabe im Paket), Kondensator C3 zusätzlich -2 % über Temperatur.
"""
import math
RT = 0.0025
print('1) Unterspannung MAIN_UVLO: R25 523k, R26 10k1')
def teiler(vth, ro, ru, tol, ileck=0.0, rp=None):
    ro, ru = ro * (1 + tol), ru * (1 - tol)
    if rp: ru = ru * rp / (ru + rp)
    return vth * (ro + ru) / ru + ileck * ro
U = {}
for n, w in (('Abschalten (fallend)', (0.533, 0.55, 0.573)), ('Einschalten (steigend)', (0.585, 0.6, 0.63))):
    lo, ty, hi = teiler(w[0], 523e3, 10.1e3, -RT), teiler(w[1], 523e3, 10.1e3, 0, 50e-9), teiler(w[2], 523e3, 10.1e3, RT, 200e-9)
    U[n] = (lo, ty, hi)
    print('   %-24s min %.2f  typ %.2f  max %.2f V (ohne C6)' % (n, lo, ty, hi))
    for rl, t in ((2e6, '2 MOhm (Datenblattgrenze 25 °C)'), (0.5e6, '0,5 MOhm'), (0.2e6, '0,2 MOhm (Annahme 85 °C)')):
        print('      mit Isolationswiderstand C6 %-32s typ %.2f  max %.2f V' % (t, teiler(w[1], 523e3, 10.1e3, 0, 50e-9, rl), teiler(w[2], 523e3, 10.1e3, RT, 200e-9, rl)))
print('   Verzögerung: tau = (R25||R26) x C6')
rp = 523e3 * 10.1e3 / 533.1e3
for n, c in (('min', 47e-6 * 0.8 * 0.85), ('typ', 47e-6), ('max', 47e-6 * 1.2 * 1.15)):
    tau = rp * c; o = []
    for v0, v1 in ((33.0, 28.0), (36.0, 27.0), (36.0, 20.0), (42.0, 10.0)):
        a, b, th = v0 / 52.78, v1 / 52.78, 0.55
        o.append('%.0f->%.0f V: %s' % (v0, v1, '%.2f s' % (tau * math.log((a - b) / (th - b))) if b < th else 'nie'))
    print('      %s: tau %.2f s; ' % (n, tau) + ', '.join(o))
print('   Freigabe nach dem Anstecken (C6 leer): bei 42 V %.2f s, bei 33 V %.2f s (typ)' % tuple(rp * 47e-6 * -math.log(1 - 0.6 / (v / 52.78)) for v in (42.0, 33.0)))
print('\n2) Überspannung MAIN_OV: R27 732k, R28 10k0 (Messpunkt BATT_SENSED_P, also Akkuseite)')
for n, w in (('Abschalten (steigend)', (0.585, 0.6, 0.63)), ('Rückkehr (fallend)', (0.533, 0.55, 0.573))):
    print('   %-24s min %.2f  typ %.2f  max %.2f V' % (n, teiler(w[0], 732e3, 10e3, -RT), teiler(w[1], 732e3, 10e3, 0, 50e-9), teiler(w[2], 732e3, 10e3, RT, 200e-9)))
print('   Kriechstrompfad R parallel zu R27: ' + ', '.join('%g MOhm -> %.2f V' % (r / 1e6, 0.6 * (1 / (1 / 732e3 + 1 / r) + 10e3) / 10e3) for r in (100e6, 30e6, 10e6)) + '; Filter R27||R28 x C7 = %.2f ms' % (9.865e3 * 100e-9 * 1e3))
print('\n3) Überstrom: R21 49,9, R22+R64 = 15,001 kOhm, RSH1 0,5 mOhm')
RS, RL = 49.9, 15001.0
kt = 1.22 / 12.0      # aus Gl. 3 (RILIM = 12 RSET/(ILIM RSENSE)) und typischer Komparatorschwelle 1,22 V
print('   Gleichung 3 des Datenblatts: %.1f A' % (12 * RS / (RL * 0.5e-3)))
def ocp(vth, ge, off, rsh, tol):
    return (vth * RS * (1 + tol) / (RL * (1 - tol) * kt * ge / 90.0) + off) / rsh
a = ocp(1.08, 97, -2.1e-3, 0.5e-3 * 1.0185, -RT); m = ocp(1.22, 90, 0, 0.5e-3, 0); z = ocp(1.32, 82, 2.1e-3, 0.5e-3 * 0.9815, RT)
print('   linear ungünstigst: min %.1f  typ %.1f  max %.1f A (Verstärkungsfehler wie V(GE_SET) angenommen; ILIM-Zweig selbst nicht spezifiziert)' % (a, m, z))
q = math.sqrt((0.14 / 1.22) ** 2 + (7.0 / 90) ** 2 + (2.1 / 40) ** 2 + 0.0185 ** 2 + 0.005 ** 2); q2 = math.sqrt((0.10 / 1.22) ** 2 + (8.0 / 90) ** 2 + (2.1 / 40) ** 2 + 0.0185 ** 2 + 0.005 ** 2)
print('   quadratisch: %.1f ... %.1f A' % (m * (1 - q), m * (1 + q2)))
def tcap(c, r, i, v): return -r * c * math.log(1 - v / (r * i))
R24 = 100e3
print('   Zeit bis FLT (externes Latch trennt):  min %.3f  typ %.3f  max %.3f s' % (tcap(33e-6 * 0.9 * 0.98, R24, 97e-6, 1.04), tcap(33e-6, R24, 85e-6, 1.1), tcap(33e-6 * 1.1 * 1.02, R24, 65e-6, 1.2)))
print('   Zeit bis HGATE aus (U1 allein):        min %.3f  typ %.3f  max %.3f s' % (tcap(33e-6 * 0.9 * 0.98, R24, 97e-6, 1.1), tcap(33e-6, R24, 85e-6, 1.2), tcap(33e-6 * 1.1 * 1.02, R24, 65e-6, 1.4)))
print('   Latch durch R24: höchste Spannung im Wiederholbetrieb %.3f V (3,5 uA x 100 kOhm) < V(TMR_FLT) min 1,04 V -> kein Wiederversuch' % (3.5e-6 * R24))
print('   Rest an C3 nach einer Überstromzeit von 0,3 s und Pause t (nur R24 und 2,7 uA Senke): ' + ', '.join('%.1f s: %.2f V' % (t, max(0.0, (0.75 + 0.27) * math.exp(-t / 3.3) - 0.27)) for t in (0.5, 1, 2, 4)))
print('\n4) Kurzschluss HV_SCP: R23 3,65 kOhm')
for n, v, i, rs in (('min', 17.4e-3, 9.5e-6, 0.5e-3 * 1.0185), ('typ', 20e-3, 11e-6, 0.5e-3), ('max', 22e-3, 12e-6, 0.5e-3 * 0.9815)):
    print('   %s: %.2f mV -> %.1f A' % (n, (v + 3650 * i) * 1e3, (v + 3650 * i) / rs))
print('   LV_SCP (nur bei V(CS-) < 3 V) 16,5/20/24 mV -> %.0f/%.0f/%.0f A: hier unwirksam, weil CS- vor dem Schalter liegt' % (16.5 / 0.509, 40, 24 / 0.491))
print('\n5) Rückstromsperre: V(A)-V(C) aus B04_stromaufteilung.py: 0,303 mOhm (25 °C typ), 0,451 (100 °C typ), 0,584 (100 °C max)')
for n, v, r in (('min', 5e-3, 0.584e-3), ('typ 25 °C', 10.5e-3, 0.303e-3), ('typ 100 °C', 10.5e-3, 0.451e-3), ('max', 16e-3, 0.25e-3)):
    print('   schnelle Sperre %-10s ab %.0f A Rückstrom' % (n, v / r))
print('   Darunter sperrt nur die lineare Regelung: Gate-Ladung 3 FETs von VGS bis 3,7 V über Senke')
for n, cg, v0, i in (('Volllast vorher, typ', 31.4e-9, 11.5, 13.5e-6), ('Volllast vorher, max', 31.4e-9 * 539 / 359, 14.0, 5e-6), ('Teillast vorher (VGS rund 5 V), typ', 31.4e-9, 5.0, 13.5e-6)):
    t = 3 * cg * (v0 - 3.7) / i
    print('      %-38s %.0f ms; Ladung bei 10 A Rückstrom %.2f C' % (n, t * 1e3, 10 * t))
print('   Rückspeisung 8,6 A (CHOP-002): V(A)-V(C) = -%.1f mV typ -> unter der schnellen Schwelle (5...16 mV)' % (8.6 * 0.303))
print('\n6) Gate-Ansteuerung')
print('   Ladepumpe: C2 1 uF nominal, bei 12,7 V rund -9 %% und -10 %% Toleranz = 0,82 uF; Empfehlung SNOSDF6 S. 25: >= 10 x (Ciss Q1 + Ciss Q2) = 10 x 6 x 24,0 nF = %.2f uF typ, %.2f uF max' % (10 * 6 * 24.017e-3, 10 * 6 * 33.624e-3))
print('   Einbruch von VCAP beim schnellen Laden von DGATE: 3 x 359/539 nC / 0,82 uF = %.2f/%.2f V, Rest > CAP-UVLO fallend max 6,6 V bei 11 V Start: %s' % (3 * 0.359 / 0.82, 3 * 0.539 / 0.82, 11 - 3 * 0.539 / 0.82 > 6.6))
for n, c, i, v in (('typ', 1.0e-6, 2.7e-3, 6.6), ('max', 1.1e-6, 1.3e-3, 7.9)):
    print('   Startverzögerung Ladepumpe %s: %.1f ms' % (n, (175e-6 + c * v / i) * 1e3))
leck = 3 * 11.0 / 10e6 + 3 * 100e-9
for n, i, qth, qges in (('typ', 55e-6, 69.5e-9, 390e-9), ('langsam', 39e-6, 97e-9, 539e-9 * 1.09), ('schnell', 75e-6, 41e-9, 196e-9)):
    print('   HGATE %s: bis zur Schwelle %.1f ms, bis 11 V %.1f ms (Leckstrom R11-R13 und IGSS %.1f uA berücksichtigt)' % (n, 3 * qth / (i - leck) * 1e3, 3 * qges / (i - leck) * 1e3, leck * 1e6))
print('   Zulässiger Kriechwiderstand HGATE gegen OUT, damit VGS >= 10 V bleibt: %.0f kOhm (39 uA) / %.0f kOhm (55 uA)' % (10 / (39e-6 - leck) / 1e3, 10 / (55e-6 - leck) / 1e3))
print('   VGS: HGATE 10...14,5 V, DGATE 9,2...14 V gegen ±20 V Grenzwert der FETs')
