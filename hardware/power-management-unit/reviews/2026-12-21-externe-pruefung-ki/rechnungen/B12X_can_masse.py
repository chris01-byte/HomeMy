#!/usr/bin/env python3
"""B12X: CAN_GND verbindet J16.3 und J17.3 direkt; R419 liegt nur im Abzweig nach LOGIC_GND.
Strompfad bei offenem Arm-Rueckleiter (J4 oder J6 geloest), wenn CAN_GND in jedem Arm am Motorminus liegt.
Knotenrechnung: linker Arm (Strom Ia, Rueckleiter offen) -> CAN-Masseader -> J16.3 -> Bahn -> J17.3 -> CAN-Masseader -> Motorminus rechts -> J6 -> Stern.
Quellen: Netzliste (CAN_GND: J16.3, J17.3, R419.1); Bahn aus B12X_wege.py; JST GH S. 1 (1,0 A, 30 mOhm neu, 50 mOhm nach Pruefung, AWG 30..26);
Leiterwiderstand AWG26 134 mOhm/m, AWG28 213 mOhm/m; Arm-Rueckleiter 4 mm2: 4,4 mOhm/m; externe Stueckliste.
"""
import math, sys
sys.path.insert(0, '.')
import B12X_wege as W
P, G, pads, segs, vi = W.graph('CAN_GND')
d, p = W.weg(P, G, pads['J16.3'][0], set(pads['J17.3'][0]))
lag = {}
for i, j, art in p:
    if isinstance(art, tuple): lag[art[1]] = lag.get(art[1], 0)+math.hypot(P[i][0]-P[j][0], P[i][1]-P[j][1])
bmin = min(a[2] for _, _, a in p if isinstance(a, tuple))
R_b = 1.72e-8*d*1e-3/(bmin*1e-3*70e-6)*(1+0.0039*20)
print('CAN_GND J16.3 -> J17.3: %.1f mm, schmalste Bahn %.2f mm, Lagen %s, R rund %.0f mOhm' % (d, bmin, {k: round(v, 1) for k, v in lag.items()}, R_b*1e3))
def onderdonk(t, b=0.2, h=0.07): return b*h/5.067e-4*math.sqrt(math.log10(1+1043/(234+40))/(33*t))
print('Bahn schmilzt: %.1f A in 1 s, %.1f A in 10 s (Onderdonk, ohne Waermeabgabe, daher eher spaeter)' % (onderdonk(1), onderdonk(10)))
def ipc2221(i, b=0.2, h=0.07): return (i/(0.048*((b*h)/(0.0254**2))**0.725))**(1/0.44)
for i in (1, 2, 3, 4, 5): print('   Bahn 0,2 mm x 70 um aussen bei %d A dauernd: +%.0f K (IPC-2221)' % (i, ipc2221(i)))
print('   Bahn schmilzt bei 10 A nach %.2f s (Onderdonk, ohne Waermeabgabe)' % ((onderdonk(1)/10)**2))
for awg, r in (('AWG26', .134), ('AWG28', .213)):
    for L in (0.5, 1.0):
        R = 2*L*r + R_b + 2*0.05
        print('  %s, je Seite %.1f m: Schleife %.2f Ohm' % (awg, L, R))
        for ia in (2, 5, 10, 25):
            # Parallelzweig ueber R419 (100 Ohm) ist vernachlaessigbar
            u = ia*R; i419 = (ia*(L*r+0.05))/100
            print('     Armstrom %4.1f A: Masseversatz %.1f V, Ader %.1f W/m, Kontakt %.0f mW (Nennstrom 1 A), ueber R419 nur %.1f mA' % (ia, u, ia*ia*r, ia*ia*50e-3*1e3, i419*1e3))
print('Normalbetrieb (beide Rueckleiter fest): Versatz zwischen den Armen')
for dI in (25, 50):
    v = dI*(4.4e-3*1.0+1.0e-3+1.5e-3)
    print('   Stromunterschied %d A x 6,9 mOhm = %.2f V -> %.2f A ueber die CAN-Masse (0,45 Ohm)' % (dI, v, v/0.45))
print('Nur ein Arm hat CAN_GND angeschlossen: Strom fliesst ueber R419: 42 V/100 Ohm = 0,42 A, %.1f W an 0,125-W-Widerstand' % (42*42/100))
print('Motion-Ueberstrom spricht erst ab 57 A an -> Fehler bleibt unerkannt')
