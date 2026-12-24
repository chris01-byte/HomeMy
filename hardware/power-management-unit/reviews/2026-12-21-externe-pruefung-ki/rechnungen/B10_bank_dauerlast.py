#!/usr/bin/env python3
"""B10: Widerstandsbank 2 x RH100 8,2 Ohm: Impuls, Dauerlast bei ständig leitendem Chopper, Wirkung der NTC-Abschaltung.

Datenblatt Vishay RH/NH, Dok. 30201 (02-Sep-2026): 100 W bei 25 °C auf Aluminiumplatte 12" x 12" x 0,125" (S. 1, 3),
höchste Betriebstemperatur 250 °C (S. 1), Entlastung linear auf 0 bei 250 °C (S. 4, Kurve D), ohne Platte 40 W (S. 3),
Kurzzeitüberlast 5 x Nennleistung für 5 s (S. 5), Masse 353 g (S. 1), TK +-50 ppm/K für 1...9,9 Ohm (S. 1).
Vishay Pulse Handling VMN-PL0396 S. 2: 1...5 s Energie wie 5-s-Überlast, unter 1 s Leistung wie bei 1 s.

Wärmemodell je Widerstand (Annahmen): Element/Kern -> Gehäuse -> Platte -> Luft.
  Gesamt 2,25 K/W ist durch das Datenblatt festgelegt ((250-25)/100). Aufteilung angenommen:
  Platte an Luft 0,6 K/W (0,186 m2, 9 W/m2K), Gehäuse an Platte 0,27 K/W, Element an Gehäuse 1,38 K/W.
  Wärmekapazitäten: Kern 54 J/K, Gehäuse 260 J/K, Platte 723 J/K (0,80 kg).
"""
R_EG, R_GP, R_PL = 1.38, 0.27, 0.60
C_E, C_G, C_P = 54.0, 260.0, 723.0

print('1) Impuls: Bank 500 J = 250 J je Widerstand; belegt sind 5 x 100 W x 5 s = %.0f J je Widerstand (Faktor %.0f),' % (2500, 10))
print('   Leistung je Widerstand bei 43 V: %.0f W (1 s belegt: 2500 W)' % (43**2 / 8.2))
for v in (42.0, 43.0, 46.4):
    for tol in (0.99, 1.0, 1.05):
        r = 4.1 * tol
        if v == 43.0:
            print('   %.1f V, Bank %.2f Ω: %.2f A, %.0f W' % (v, r, v / r, v * v / r))
r_max = 4.1 * 1.01 * (1 + 50e-6 * 225) + 0.05
print('   ungünstig: R +1 %%, heiß (225 K x 50 ppm/K), 50 mΩ Leitung/Stecker/Q40: %.2f Ω; bei EIN min 42,65 V noch %.2f A, bei 5 %%-Widerständen %.2f A (Bremsfall 8,6 A)'
      % (r_max, 42.65 / r_max, 42.65 / (4.1 * 1.05 * 1.011 + 0.05)))


def lauf(p, ta, grenzen, t_ende=3600.0, dt=0.05):
    e = g = pl = ta
    t, erg = 0.0, {}
    t250 = None
    while t < t_ende:
        q1, q2, q3 = (e - g) / R_EG, (g - pl) / R_GP, (pl - ta) / R_PL
        e += (p - q1) / C_E * dt
        g += (q1 - q2) / C_G * dt
        pl += (q2 - q3) / C_P * dt
        t += dt
        if t250 is None and e > 250:
            t250 = t
        for x in grenzen:
            if x not in erg and g >= x:
                erg[x] = (t, e, pl)
    return erg, t250, (e, g, pl)


print('\n2) Chopper leitet dauernd (Q40 durchlegiert, D61 kurzgeschlossen, Treiber oder Komparator hängt), Akku am Bus')
print('   Laststrom der Bank: 42 V %.1f A, 36 V %.1f A, 30 V %.1f A -> unter der Ruhestromschwelle der Firmware (Start 12 A, höchstens 13 A)'
      % (42 / 4.1, 36 / 4.1, 30 / 4.1))
GR = (84.0, 92.0, 100.0, 127.0)
for v in (42.0, 36.0, 30.0):
    p = v * v / 8.2
    for ta in (25.0, 40.0):
        erg, t250, end = lauf(p, ta, GR)
        txt = '; '.join('%.0f °C nach %.0f s, Element dann %.0f °C' % (x, erg[x][0], erg[x][1]) if x in erg else '%.0f °C nie' % x for x in GR)
        print('   %2.0f V, %3.0f W je Widerstand, Umgebung %2.0f °C: Element über 250 °C nach %s; Gehäuse %s; Endwert Element %.0f °C, Gehäuse %.0f °C'
              % (v, p, ta, 'nie' if t250 is None else '%.0f s' % t250, txt, end[0], end[1]))

print('\n3) Empfindlichkeit gegen die Aufteilung der 2,25 K/W (42 V, 25 °C, Auslösung bei 84 °C am Gehäuse)')
for r_eg in (0.7, 1.0, 1.38, 1.6):
    rest = 2.25 - r_eg
    R_EG, R_GP, R_PL = r_eg, 0.31 * rest, 0.69 * rest
    erg, t250, end = lauf(42**2 / 8.2, 25.0, (84.0,))
    a = erg.get(84.0)
    print('   Element-Gehäuse %.2f K/W: 84 °C nach %s, Element dann %s' % (r_eg, '%.0f s' % a[0] if a else 'nie', '%.0f °C' % a[1] if a else '-'))
R_EG = 1.38
print('\n4) Leistung, bei der das Element beim Auslösen (84 °C Gehäuse) höchstens 250 °C hat: %.0f W je Widerstand, das sind %.1f V am Bus'
      % ((250 - 84) / 1.38, ((250 - 84) / 1.38 * 8.2) ** 0.5))
