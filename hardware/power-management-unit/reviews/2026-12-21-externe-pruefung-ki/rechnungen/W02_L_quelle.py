#!/usr/bin/env python3
"""W02 Teil 1: Induktivität der Akkuschleife aus der Geometrie (Akkupack, mitgelieferte Zuleitung mit Sicherung, 2 x 0,6 m Kabel 6 mm²).
Verfahren: Teilinduktivitäten gerader Stromfäden (Neumann-Integral numerisch, Gauß 24 Punkte je Faden; Eigeninduktivität eines runden
Leiters nach Rosa/Grover: Lp = mu0/2pi * l * (ln(2l/r) - 1 + r/l + d), d = 0 bei Stromverdrängung, 0,25 bei Gleichstrom).
Schleife = Summe über alle Fadenpaare mit Vorzeichen (Stromaufteilung in parallelen Zellen als gleich angenommen).
Zelle: 18 mm Durchmesser, 65 mm lang. Die Wickelinduktivität Lcc (Strom in Umfangsrichtung im Wickel) kommt aus der Messung
Landinger u. a., J. Power Sources 488 (2021) 229463, Tabelle 4 (14,8 bis 226,8 nH; Samsung 25R 38,6; VTC5 27,6) und
Landinger, Diss. TUM 2022 (mediaTUM 1631521), Tabelle Abschnitt 4.2 (Samsung ICR18650-26J: 130 bis 140 nH, dazu 15 bis 22 nH je Zelle für Anschlüsse
und Zellkörper; der Anteil des Zellkörpers steckt hier schon in der Geometrie und wird nicht doppelt gezählt).
Aufruf: python3 W02_L_quelle.py > W02_L_quelle.txt
"""
import numpy as np, json, os
MU = 4e-7 * np.pi
XG, WG = np.polynomial.legendre.leggauss(24); XG = (XG + 1) / 2; WG = WG / 2

def self_l(l, r, d=0.0):
    return MU / (2 * np.pi) * l * (np.log(2 * l / r) - 1 + r / l + d)

def mutual(a0, a1, b0, b1):
    u, v = a1 - a0, b1 - b0
    c = float(u @ v)
    if abs(c) < 1e-15: return 0.0
    pa = a0 + np.outer(XG, u); pb = b0 + np.outer(XG, v)
    R = np.linalg.norm(pa[:, None, :] - pb[None, :, :], axis=2)
    R = np.maximum(R, 1e-5)
    return MU / (4 * np.pi) * c * float(WG @ (1 / R) @ WG)

def schleife(f):
    """f: Liste (p0, p1, Radius, Stromanteil, d); liefert Schleifeninduktivität bezogen auf den Gesamtstrom 1"""
    L = 0.0
    P = [(np.array(p0, float), np.array(p1, float), r, i, d) for p0, p1, r, i, d in f]
    for k, (a0, a1, r, i, d) in enumerate(P):
        L += i * i * self_l(np.linalg.norm(a1 - a0), r, d)
        for (b0, b1, r2, i2, d2) in P[k + 1:]:
            # Berührende Fäden (gemeinsamer Punkt) sind in Neumann unkritisch, weil sie senkrecht oder gestreckt liegen
            L += 2 * i * i2 * mutual(a0, a1, b0, b1)
    return L

def zweidraht(l, D, r, d=0.0):
    return 2 * self_l(l, r, d) - 2 * MU / (2 * np.pi) * l * (np.log(l / D + np.sqrt(1 + (l / D) ** 2)) - np.sqrt(1 + (D / l) ** 2) + D / l)

out = {}
print('1) Kabelpaar 6 mm² (Leiter feindrähtig, Durchmesser rund 3,4 mm, Silikonmantel außen 6,0 bis 7,0 mm), Länge 0,6 m je Ader')
r = 1.7e-3
for name, D in (('eng, Achsabstand 6,5 mm', 6.5e-3), ('locker gebündelt, 10 mm', 10e-3), ('2 cm', 20e-3), ('5 cm', 50e-3), ('10 cm Abstand', 100e-3), ('20 cm Abstand', 200e-3)):
    a = zweidraht(.6, D, r, 0.0); b = zweidraht(.6, D, r, .25)
    # Verbindungsenden der Schleife (zwei Stücke der Länge D)
    e = 2 * self_l(max(D, 2.1 * r), r, 0.0) if D > 4 * r else 0.0
    print('   %-26s L = %.3f µH (schnell) bis %.3f µH (Gleichstrom), mit Stirnseiten %.3f µH; je Meter %.2f µH/m' % (name, a * 1e6, b * 1e6, (a + e) * 1e6, a / .6 * 1e6))
    out[name] = a + e

print('\n2) Akkupack 10S7P, 290 x 118 x 70 mm, Zellen stehend (65 mm), 14 x 5 Zellen, Raster 20 mm x 20 mm')
def pack(anordnung, rueck):
    """anordnung 'gerade': zehn Gruppen nacheinander über die Länge, 'gefaltet': fünf hin und fünf zurück nebeneinander."""
    h = 0.065; f = []; rz = 9e-3
    if anordnung == 'gerade':
        # Gruppen zu 7 Zellen als 1,4 Spalten zu 5: Zellen spaltenweise durchnummeriert
        z = [(0.01 + 0.02 * (k // 5), 0.009 + 0.02 * (k % 5)) for k in range(70)]
        g = [z[7 * i:7 * i + 7] for i in range(10)]
    else:
        # zwei Reihen zu je 5 Gruppen: Reihe 1 y 0..2.5 Zellen, Reihe 2 zurück (Näherung: 14 x 5 in zwei Hälften mit 35 Zellen)
        z1 = [(0.01 + 0.02 * (k // 2.5 // 1), 0.0) for k in range(0)]
        links = sorted([(0.01 + 0.02 * a, 0.009 + 0.02 * b) for a in range(14) for b in range(5)], key=lambda p: (p[1] > 0.049 or (abs(p[1] - 0.049) < 1e-6 and round(p[0] / 0.02 - .5) % 2 == 1), p[0], p[1]))
        a, b = links[:35], links[35:]
        a.sort(); b.sort(reverse=True)
        g = [a[7 * i:7 * i + 7] for i in range(5)] + [b[7 * i:7 * i + 7] for i in range(5)]
    m = [np.mean(np.array(x), axis=0) for x in g]
    up = True; pos = None
    for i, grp in enumerate(g):
        z0, z1 = (0.0, h) if up else (h, 0.0)
        for (x, y) in grp: f.append(((x, y, z0), (x, y, z1), rz, 1 / 7, 0.0))
        if i < 9:   # Verbindungsblech zwischen den Gruppen: 7 parallele Streifen (vereinfacht 5 Fäden, Radius 2 mm)
            for y in np.linspace(-0.03, 0.03, 5):
                p, q = m[i], m[i + 1]
                f.append(((p[0], p[1] + y, z1), (q[0], q[1] + y, z1), 2e-3, 1 / 5, 0.0))
        up = not up
    start, ende = (m[0][0], m[0][1], 0.0), (m[-1][0], m[-1][1], h if not up else 0.0)
    # Endstück: Strom kommt am Ende heraus; Rückleitung zum Anfang
    zE = h if (len(g) % 2 == 1) else 0.0
    ende = (m[-1][0], m[-1][1], zE)
    # Rückleiter im Abstand rueck über den Zellen bzw. unter dem Boden
    zr = -rueck if zE == 0.0 else h + rueck
    f.append((ende, (ende[0], ende[1], zr), 1.7e-3, 1, 0.0))
    f.append(((ende[0], ende[1], zr), (start[0], start[1], zr), 1.7e-3, 1, 0.0))
    f.append(((start[0], start[1], zr), start, 1.7e-3, 1, 0.0))
    return schleife(f), f
for an in ('gerade', 'gefaltet'):
    for ru in (0.003, 0.010, 0.030, 0.075):
        L, _ = pack(an, ru)
        print('   Anordnung %-9s Rückleiter %4.0f mm neben der Verbinderebene: geometrische Schleife %.3f µH' % (an, ru * 1e3, L * 1e6))
        out['pack %s %g' % (an, ru)] = L
print('   Wickelanteil 10/7 x Lcc: 25R 38,6 nH -> %.0f nH; VTC5 27,6 -> %.0f; NCR18650E 81,5 -> %.0f; 26J 135 -> %.0f; MJ1 226,8 -> %.0f nH' % tuple(10 / 7 * x for x in (38.6, 27.6, 81.5, 135, 226.8)))

print('\n3) Sicherungshalter und Anschlussleitung des Akkus (Schleife öffnet sich um den Halter: rund 100 x 40 mm; Leitung 0 bis 0,3 m eng)')
def rechteck(a, b, r): return MU / np.pi * (a * np.log(2 * a * b / (r * (a + np.hypot(a, b)))) + b * np.log(2 * a * b / (r * (b + np.hypot(a, b)))) + 2 * np.hypot(a, b) - 2 * (a + b))
for a, b in ((.06, .02), (.10, .04), (.15, .06)): print('   Ausbuchtung %3.0f x %2.0f mm: %.3f µH' % (a * 1e3, b * 1e3, rechteck(a, b, r) * 1e6))
print('   Anschlussleitung 0,1 / 0,2 / 0,3 m eng (6,5 mm): %.3f / %.3f / %.3f µH' % tuple(zweidraht(x, 6.5e-3, r) * 1e6 for x in (.1, .2, .3)))

print('\n4) Zusammenstellung (µH)')
G = {'min': (out['pack gefaltet 0.003'], 10 / 7 * 22e-9, out['eng, Achsabstand 6,5 mm'], rechteck(.06, .02, r)),
     'typ': (out['pack gerade 0.01'], 10 / 7 * 81.5e-9, out['locker gebündelt, 10 mm'], rechteck(.10, .04, r) + zweidraht(.1, 6.5e-3, r)),
     'max': (out['pack gerade 0.075'], 10 / 7 * 227e-9, out['10 cm Abstand'], rechteck(.15, .06, r) + zweidraht(.3, 6.5e-3, r))}
for k, v in G.items(): print('   %-4s Pack-Geometrie %.2f + Wickel %.2f + Kabel 0,6 m %.2f + Halter/Anschluss %.2f = %.2f µH' % ((k,) + tuple(x * 1e6 for x in v) + (sum(v) * 1e6,)))
json.dump({k: float(v) for k, v in out.items()} | {'summe_' + k: float(sum(v)) for k, v in G.items()}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'W02_L_quelle.json'), 'w'), ensure_ascii=False, indent=1)
