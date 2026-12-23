#!/usr/bin/env python3
"""B09: Folgen von Steckerverwechslung und Verpolung an J7...J12, J14, J15 (alle Phoenix 1776508 mit Gegenstecker 1777989).

Grundlagen: Netzliste (Pin 1 jeweils Plus); DDR-30L-5: 6 A, Überlast 110...150 %, Ausgangskapazität unbekannt (Annahme 1000...3000 uF, 10 V);
U4 I(OL) 1,82...2,14 A; NTCLE100E3103 (Vishay): 10 kOhm, B 3977 K, 8,5 mW/K; Grenzwerte 5-V-Bauteile: U12 6 V, U13 und U14 7 V.
"""
import math

print('1) Stecker J10 und J11 vertauscht: 42 V aus U4 auf den Ausgang des 5-V-Wandlers')
for c in (1e-3, 3e-3):
    print('   Ausgangskapazität %4.0f uF: 10 V nach %.1f ms (Rampe 2273 V/s), Strom %.1f A (begrenzt auf 2,1 A), Energie bis 42 V %.1f J' %
          (c * 1e6, max(10 / 2273, c * 10 / 2.14) * 1e3, min(2.14, c * 2273), .5 * c * 42 ** 2))
print('   V5V bekommt dabei nichts (am J11-Kopf hängt der spannungslose Wandlereingang).')
print('\n2) J11 verpolt: Konstantstrom %.1f...%.1f A rückwärts durch die Substratdioden von U12, U13, U14; Ausgangsspannung rund -1 V.' % (30 * 1.1 / 5, 30 * 1.5 / 5))
print('\n3) NTC-Stecker (J14/J15) an J9 oder J10: höchste thermisch stabile Spannung eines NTC 10 kOhm')
for ta in (25, 40):
    u = max(math.sqrt(8.5e-3 * dt * 1e4 * math.exp(3977 * (1 / (273.15 + ta + dt) - 1 / 298.15))) for dt in [x * .5 for x in range(1, 300)])
    print('   Umgebung %d Grad C: %.1f V -> bei 28...42 V thermisches Durchgehen, begrenzt erst durch U3/U4' % (ta, u))
print('\n4) Stecker eines abgezogenen Verbrauchers mit geladenem Eingangskondensator an J11 (C246 1000 uF, 0 V)')
for n, c in (('Lift-Wandler 410 uF', 410e-6), ('PC-Wandler 1000 uF (Annahme)', 1e-3)):
    for u in (42.0, 20.0):
        print('   %-30s mit %2.0f V Restspannung: V5V steigt auf %.1f V (Grenze U12 6 V)' % (n, u, c * u / (c + 1.01e-3)))
