#!/usr/bin/env python3
"""B19.2/B19.3 – Sollströme am Akkueingang für die Stufen B1 (Hauptpfad aus) und B2 (Hauptpfad ein), Einschaltschwelle des
Hauptschalters und Einschaltstrom am strombegrenzten Netzteil. Logik wird am Prüfstand aus J11 versorgt.

Quellen (Seite in der Fassung unter A/datenblaetter):
  LM74930-Q1 SNOSDF6 S. 6-7: I(SHDN) 2,5/5 µA; I(Q) 665/780 µA; V(UVLOR) 0,585/0,6/0,63 V; V(UVLOF) 0,533/0,55/0,573 V; I(UVLO) 50/200 nA
  TPS4811-Q1 SLUSEE5E S. 8: I(Q) 613/700 µA;  TPS2663 S. "IQ(ON)" 1,38/1,7 mA (V(SHDN) = 2 V)
  LT3014B S. 3: GND-Strom 7/20 µA;  LTC2954 S. 3: 6/12 µA;  LTC6993-1 S. 4: Ruhestrom (idle) 165 µA typ, 200 µA max bei RSET 50k -> obere Schranke
  INA228 S. 6: VBUS-Eingang 1 MOhm (0,8..1,2), nur bei versorgtem Baustein
Widerstände aus der Netzliste A3.
"""
import math

V = 36.0


def stufe(name, teile):
    lo = sum(t[1] for t in teile)
    ty = sum(t[2] for t in teile)
    hi = sum(t[3] for t in teile)
    print(name)
    for t in teile:
        print('   %-52s %7.1f %7.1f %7.1f µA' % t)
    print('   %-52s %7.1f %7.1f %7.1f µA' % ('Summe', lo, ty, hi))
    return lo, ty, hi


R = lambda r: V / r * 1e6
aon = 3.343
aus = [('Teiler R25/R26 (533,1k)', R(533.1e3), R(533.1e3), R(533.1e3)), ('Teiler R27/R28 (742k)', R(742e3), R(742e3), R(742e3)),
       ('U1 abgeschaltet', 0, 2.5, 5), ('U11 VBUS (V3V3 aus J11 vorhanden)', V / 1.2, V / 1.0, V / 0.8),
       ('U15 Eigenbedarf', 5, 7, 20), ('R202/R203', aon / 274e3 * 1e6, aon / 274e3 * 1e6, aon / 274e3 * 1e6),
       ('R206 (WAKE_EN_OD low im Aus-Zustand, 47k)', aon / 47e3 * 1e6, aon / 47e3 * 1e6, aon / 47e3 * 1e6),
       ('R215 über R259/U60 (377k)', aon / 377e3 * 1e6, aon / 377e3 * 1e6, aon / 377e3 * 1e6), ('R209/R210', 1.8, 1.8, 1.8),
       ('U16 LTC2954', 3, 6, 12), ('U21 LTC6993 im Ruhezustand', 50, 100, 200), ('U17 und 13 Logikbausteine', 0.2, 3, 131)]
a = stufe('Hauptpfad AUS bei 36 V (Schritt B1)', aus)
ein = [('U1 in Betrieb', 500, 665, 780), ('U2 in Betrieb', 450, 613, 700), ('U3 und U4 (je 1,38/1,7 mA)', 2200, 2760, 3400),
       ('R35/R36 und R62/R63 (je 236k)', 2 * R(236e3), 2 * R(236e3), 2 * R(236e3)), ('R41/R42, R51/R52 (je 201k)', 2 * R(201e3), 2 * R(201e3), 2 * R(201e3)),
       ('R43/R44, R53/R54 (je 412k)', 2 * R(412e3), 2 * R(412e3), 2 * R(412e3)), ('R45, R55 (je rund 1,08M)', 2 * R(1.082e6), 2 * R(1.082e6), 2 * R(1.082e6)),
       ('R47/R48, R57/R58 an den Ausgängen (je 201k)', 2 * R(201e3), 2 * R(201e3), 2 * R(201e3)), ('R250..R253 (209,1k)', R(209.1e3), R(209.1e3), R(209.1e3))]
b = stufe('zusätzlich bei Hauptpfad EIN, Motion aus, J9/J10 leer (Schritt B2)', ein)
print('=> Sollstrom B1: %.2f / %.2f / %.2f mA;  B2: %.1f / %.1f / %.1f mA' % (a[0] / 1e3, a[1] / 1e3, a[2] / 1e3, (a[0] + b[0]) / 1e3, (a[1] + b[1]) / 1e3, (a[2] + b[2]) / 1e3))
print('   Grenze der Anleitung: 1,0 A bei 36 V = 36 W, also rund das %.0f-Fache des Sollstroms im eingeschalteten Zustand' % (1000 / ((a[1] + b[1]) / 1e3)))
k = (523e3 + 10.1e3) / 10.1e3
print('\nEinschaltschwelle Hauptschalter (UVLO steigend): %.2f / %.2f / %.2f V (+%.2f V durch 200 nA Eingangsstrom)' % (0.585 * k * 0.998, 0.6 * k, 0.63 * k * 1.002, 200e-9 * 523e3))
print('Ausschaltschwelle (UVLO fallend):                %.2f / %.2f / %.2f V' % (0.533 * k * 0.998, 0.55 * k, 0.573 * k * 1.002))
for Vb, c in ((36, 1.0), (36, 1.2), (33.5, 1.2), (42, 1.0)):
    tau = 47e-6 * c * (523e3 * 10.1e3 / 533.1e3)
    vinf = Vb / k
    t = [(-math.log(1 - u / vinf) * tau if u < vinf else float('inf')) for u in (0.6, 0.63)]
    print('   Wartezeit nach dem Anlegen von %.1f V bis zur Freigabe durch C6 (%.0f µF): %.2f s bei 0,60 V, %.2f s bei 0,63 V' % (Vb, 47 * c, t[0], t[1]))
print('\nEinschalten der Kapazität am Systembus mit Strombegrenzung I, Netzteil ohne Ausgangskondensator (ungünstig)')
for C, n in ((16.5e-6, 'Systembus mit C408–C410 nominal, C21, C26, C22, C27'), (100e-6, 'Grenze der Stufe T2')):
    for I in (0.1, 1.0):
        print('   %-52s I = %.1f A: %.1f ms bis 36 V, %.0f mJ' % (n, I, C * 36 / I * 1e3, 0.5 * C * 36**2 * 1e3))
print('   Filter der Unterspannung (C6) rund 0,5 s -> beide Fälle starten auch mit 0,1 A')
print('\nLadungsausgleich beim Einschalten: Ausgangskondensator des Netzteils gegen 16,5 µF am Systembus (U1 braucht VS > 2,7 V)')
for Cn in (0, 47e-6, 100e-6, 470e-6):
    v = 36 * Cn / (Cn + 16.5e-6)
    print('   C_Netzteil = %3.0f µF: Spannung fällt kurz auf %.1f V; Erholung bei 0,1 A in %.1f ms, bei 1 A in %.1f ms' % (Cn * 1e6, v, (Cn + 16.5e-6) * (36 - v) / 0.1 * 1e3, (Cn + 16.5e-6) * (36 - v) / 1.0 * 1e3))
print('   Ohne Ausgangskondensator könnte U1 beim Einschalten zurückgesetzt werden und in Schritten nachladen; übliche Labornetzteile haben 100 µF und mehr.')
