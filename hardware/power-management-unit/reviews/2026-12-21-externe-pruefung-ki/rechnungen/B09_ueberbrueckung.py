#!/usr/bin/env python3
"""B09: Spannungseinbruch am SYS_BUS_P: ab wann trennen U3/U4 und wie lange überbrücken die Wandler?

UVLO fallend 21,8/22,55/23,3 V, Ansprechen 9...16 us ohne Filter (SLVSE94G S. 6, 8); PGTH fallend praktisch gleich (21,8/22,57/23,3 V).
Wiederkehr: PGTH über der Schwelle -> 70...251 us, sonst dVdT-Betrieb: 742 us + 49,5 us/nF x 22 nF und Rampe ab 0 V mit 2273 V/s.
DDR-30L-5: arbeitet bis 17 V (UVLO aus), Eingangskapazität rund 623 uF (aus 18 ms Haltezeit bei 48 V geschätzt).
Hauptschalter: Unterspannung 29,0 V erst nach rund 0,5 s (C6); Motion-Überstrom 57...64 A nach 0,12...0,23 s, Kurzschluss 85...115 A
(Angaben des Entwurfs, POWER_STAGE.md; hier nur als Randbedingung). Quellwiderstand 60...100 mOhm (ENTSCHEIDUNGEN.md, E2d).
"""
SR = 2273.0
C = 623e-6
print('Strom, bei dem der Bus unter die UVLO-Schwelle von U3/U4 fällt (Ruhespannung minus I x R)')
print('   Ruhespannung   R = 60 mOhm: 23,3 V / 22,55 V      R = 100 mOhm: 23,3 V / 22,55 V      17,0 V (Wandler) bei 100 mOhm')
for v in (29.0, 30.0, 31.5, 33.0, 36.0):
    print('   %5.1f V        %6.0f A / %4.0f A                    %6.0f A / %4.0f A                    %6.0f A' %
          (v, (v - 23.3) / .06, (v - 22.55) / .06, (v - 23.3) / .1, (v - 22.55) / .1, (v - 17) / .1))
print('\nÜberbrückung des 5-V-Wandlers ab 22,55 V bis 17 V (Energie %.0f mJ)' % (0.5 * C * (22.55 ** 2 - 17 ** 2) * 1e3))
for p in (3, 5, 10, 20, 35):
    t = 0.5 * C * (22.55 ** 2 - 17 ** 2) / p * 1e3
    print('   Eingangsleistung %4.0f W: %5.1f ms' % (p, t))
print('\nWiederkehr nach dem Einbruch')
for v in (22.0, 20.0, 18.0):
    print('   Ausgang noch %.0f V: PGTH unterschritten -> %.1f ms bis die Rampe den Ausgang erreicht (Schnellstart wäre 0,07...0,25 ms)' % (v, 0.742 + 0.0495 * 22 + v / SR * 1e3))
print('\nMit herabgesetzten Teilern (Beispiel: R51 = R57 = 137 kOhm: UVLO 17,6 V ein / 16,5 V aus, PGTH 16,5 V) trennt U4 erst, wenn der Wandler selbst aufhört.')
for r in (137e3, 191e3):
    print('   R = %.0f k: ein %.2f V, aus %.2f V' % (r / 1e3, 1.2 * (r + 1e4) / 1e4, 1.122 * (r + 1e4) / 1e4))
print('Beispiel für den PC-Wandler (Eingang ab 8 V): 97,6 kOhm -> ein %.1f V, aus %.1f V' % (1.2 * 10.76, 1.122 * 10.76))
