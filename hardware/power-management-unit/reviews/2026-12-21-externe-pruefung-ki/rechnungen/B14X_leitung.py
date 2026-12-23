#!/usr/bin/env python3.12
"""B14X (Gegenprüfung): Erwärmung der Abgangsleitungen bei Fehlerströmen ohne Abschaltung.
Freie Konvektion am waagrechten Zylinder (Churchill/Chu) plus Strahlung (Epsilon 0,9), temperaturabhängig;
dazu 'eng verlegt': halbe Abgabe (zwei Adern Seite an Seite, Luft im Gehäuse).
Leiter: Cu 1,7241e-8 Ohm·m (20 °C), feindrähtig nach IEC 60228 Kl. 5: 1,0 mm² 19,5; 1,5 mm² 13,3; 4 mm² 4,95; 6 mm² 3,30 mOhm/m.
Außendurchmesser: H05V-K 1,0: 2,6 mm; H07V-K 1,5: 3,0 mm; H07V-K 4: 4,3 mm; Silikon 6 mm²: 5,0 mm."""
import math
def hges(d, Ts, Ta, eps=0.9):
    dT = max(Ts - Ta, 0.5); Tm = (Ts + Ta) / 2 + 273.15
    nu = 1.5e-5 * (Tm / 288) ** 1.75; k = 0.0253 * (Tm / 288) ** 0.85; a = nu / 0.71
    Ra = 9.81 / Tm * dT * d ** 3 / (nu * a)
    Nu = (0.60 + 0.387 * Ra ** (1 / 6) / (1 + (0.559 / 0.71) ** (9 / 16)) ** (8 / 27)) ** 2
    hr = eps * 5.67e-8 * ((Ts + 273.15) ** 4 - (Ta + 273.15) ** 4) / dT
    return Nu * k / d + hr
L = {'J8 1,0 mm² PVC': (1.0, 2.6e-3, 19.5e-3), 'J7/J12 1,5 mm² PVC': (1.5, 3.0e-3, 13.3e-3), 'Arme 4 mm² PVC': (4.0, 4.3e-3, 4.95e-3), 'Akku 6 mm² Silikon': (6.0, 5.0e-3, 3.30e-3)}
def lauf(q, d, r20, I, f, Ta=40., T0=50., tmax=1800., grenzen=(105, 160, 300)):
    c = 3.45e6 * q * 1e-6 + 1.4e6 * 1.4 * (math.pi * d * d / 4 - q * 1.35e-6)        # Cu + Isolierung (PVC 1,4 g/cm³, 1,4 J/gK)
    T, t, dt, z = T0, 0., .1, {}
    while t < tmax:
        p = I * I * r20 * (1 + .00393 * (T - 20)); w = f * hges(d, T, Ta) * math.pi * d * (T - Ta)
        dT = (p - w) / c * dt; T += dT; t += dt
        for g in grenzen:
            if T >= g and g not in z: z[g] = t
        if T > 500: return T, z, t
    return T, z, t
def dauer(q, d, r20, Tmax, f, Ta=40.):
    return math.sqrt(f * hges(d, Tmax, Ta) * math.pi * d * (Tmax - Ta) / (r20 * (1 + .00393 * (Tmax - 20))))
for n, (q, d, r) in L.items():
    print('%-20s Dauerstrom bei 70 °C Leiter, 40 °C Luft: frei %.0f A, eng %.0f A; 105 °C: %.0f / %.0f A' % (n, dauer(q, d, r, 70, 1), dauer(q, d, r, 70, .5), dauer(q, d, r, 105, 1), dauer(q, d, r, 105, .5)))
    for I in ((19, 25, 35, 45) if q < 2 else (25, 35, 50, 64)):
        for f, na in ((1, 'frei'), (.5, 'eng ')):
            T, z, t = lauf(q, d, r, I, f)
            print('    %3d A %s: Ende %s; bis 105/160/300 °C: %s s' % (I, na, ('%.0f °C' % T) if T < 500 else '>500 °C', ' / '.join('%.0f' % z[g] if g in z else '–' for g in (105, 160, 300))))
print('Kontrolle: 1,0 mm² bei 30 °C Luft, 70 °C Leiter, frei: %.1f A (Tabellenwert VDE 0298-4 frei in Luft: 19 A)' % dauer(1.0, 2.6e-3, 19.5e-3, 70, 1, 30))
