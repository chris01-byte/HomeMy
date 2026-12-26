#!/usr/bin/env python3
"""B12X: CAN-Fehlerstroeme (D40, R419) und Kurzschluss am LED-Ausgang J18. Eigene Rechnung.
Quellen: ESD2CAN24-Q1 SLVSFW5D S. 4-6 (VBR 25,5..35,5 V, VHold 30 V, RDYN 0,35 Ohm, RthJA 291,5 K/W);
TCAN1042HGV SLLSES9D S. 6 (+-70 V), S. 10 (IOS 100 mA), S. 11 (RIN 15..40 kOhm);
Yageo RC0805: 0,125 W bei 70 °C, Kurzzeitueberlast 2,5 x Nennspannung 5 s; Mean Well DDR-30-SPEC 2026-03-31 (110..150 %, Konstantstrom);
TLV1117LV SBVS160C S. 5; TPS3839 SBVS193D S. 7; Kupfer 70 um aussen (Platinendatei).
"""
import math
print('1) CAN-Ader direkt an 42 V, Strom durch D40 (VHold 30 V + RDYN 0,35 Ohm)')
for u in (36.0, 42.0):
    for r in (0.05, 0.2, 0.5, 1.0):
        i = (u-30)/(r+0.35); v = 30+0.35*i
        print('   %.0f V, Schleife %.2f Ohm: %.1f A, D40 %.0f V -> %.0f W' % (u, r, i, v, i*v))
def onderdonk(b, d, t, dT=1043.0, Ta=40.0):
    cm = b*d/5.067e-4
    return cm*math.sqrt(math.log10(1+dT/(234+Ta))/(33*t))
print('   0,2 mm x 70 um schmilzt bei %.0f A in 10 ms, %.0f A in 0,1 s, %.1f A in 1 s (Onderdonk)' % (onderdonk(.2, .07, .01), onderdonk(.2, .07, .1), onderdonk(.2, .07, 1)))
print('2) Arm-Rueckleiter offen, Gelenkmasse steigt auf den Motion-Bus')
for u in (36.0, 42.0):
    # rezessiv: 6 Gelenke, je Ader RIN 15 kOhm gegen Gelenk-Mitte (u+2,5 V)
    irez = max(0, (u+2.5-30))/(15e3/6)
    print('   %.0f V: rezessiv ueber RIN hoechstens %.1f mA je Ader in D40; dominant strombegrenzt rund 0,1 A je sendendem Gelenk -> %.1f W in D40 (SOT-23, 291 K/W -> thermisch ueberlastet)' % (u, irez*1e3, 0.1*30))
print('3) R419 (100 Ohm, 0805, 0,125 W) wenn CAN_GND am Arm mit dem Motorminus verbunden ist und der Arm-Rueckleiter offen ist')
for u in (27.5, 36.0, 42.0):
    p = u*u/100
    print('   %.1f V: %.2f A, %.1f W = %.0f x Nennleistung' % (u, u/100, p, p/0.125))
print('   Nennspannung sqrt(P*R) = %.1f V, 5-s-Ueberlastgrenze 2,5 x = %.1f V' % (math.sqrt(12.5), 2.5*math.sqrt(12.5)))
m = 2.0*1.25*0.5*3.9e-3   # g Al2O3
for u in (36, 42):
    print('   Aufheizung um 500 K (adiabat, %.1f mg Keramik, 0,9 J/gK): %.0f ms bei %d V' % (m*1e3, m*0.9*500/(u*u/100)*1e3, u))
print('   Normalbetrieb: 25 A Armstrom, 1 m 4 mm2 + Klemmen rund 6 mOhm -> %.0f mV Versatz, %.1f mA, %.0f uW' % (25*6, 25*6e-3/100*1e3, (25*6e-3)**2/100*1e6))
print('4) Kurzschluss am LED-Ausgang J18')
VMIN = 3.08+0.1   # U26 loest bei 3,08 V aus, U12 faellt bei 100..200 mA rund 0,1 V ab
for ilim in (6.6, 9.0):
    print('   Wandlergrenze %.1f A: V5V < %.2f V bei Fehlerwiderstand < %.2f Ohm; darueber bleibt der Fehler unbemerkt, groesste Leistung am Fehlerort %.0f W' % (ilim, VMIN, VMIN/ilim, 5.0*ilim))
for r in (0.05, 0.2):
    tau = (r+0.019)*1000e-6*1e6
    print('   C246 1000 uF: Abfall 5,0 -> %.2f V in %.0f us bei %.2f Ohm Schleife (ESR rund 19 mOhm)' % (VMIN, tau*math.log(5/VMIN), r))
print('   V3V3 unter 3,003..3,126 V -> U26 zieht SW_RESET_N nach typ. 20 us low -> U56/U57/U58/U23 setzen MAIN_FAULT_LATCHED -> Hauptschalter aus')
print('   Zum Vergleich J22 Pin 1: 3,3 V/220 Ohm = %.0f mA; J24: U401 begrenzt auf 40..80 mA' % (3.3/220*1e3))
