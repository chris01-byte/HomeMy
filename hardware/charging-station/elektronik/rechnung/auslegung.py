"""Auslegung der Elektronik: Erkennung, Temperatur, Abschaltung bei 42,6 V, Relais, Verluste, Ladeende. Nur gerechnet.

    python3 auslegung.py

Kennwerte aus den Datenblättern (Quellen in ../README.md), Toleranzen gleichverteilt, 200 000 Exemplare.
"""
import os
import sys

import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HIER, '..', '..', 'firmware', 'station'), os.path.join(HIER, '..')]
from ablauf import Werte, kennung  # noqa: E402
from schaltung import PLATINEN  # noqa: E402

rng = np.random.default_rng(1)
N = 200_000
tol = lambda wert, prozent: wert * (1 + rng.uniform(-prozent, prozent, N) / 100)
plus = lambda wert, breite: wert + rng.uniform(-breite, breite, N)
# Vishay 29094, NTCALUG02A472FA: Widerstand zu 4700 Ohm, mit Toleranz aus R25 (1 %) und B (0,5 %)
GRAD, TEIL = (-15, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70), (7.276, 5.522, 4.227, 3.262, 2.538, 1.990, 1.571, 1.249, 1, .8056, .6530, .5324, .4365, .3599, .2982, .2484, .2079, .1748)


def ntc(t):
    return tol(4700, 1) * np.exp(np.interp(t, GRAD, np.log(TEIL))) * np.exp(plus(0, 0.005) * 3984 * (1 / (t + 273.15) - 1 / 298.15))


def erkennung():
    print('== Erkennung ==')
    v, ref = tol(3.3, 2), plus(1.235, 0.025)                                # Pico 3V3, LM385B-1.2 über Temperatur
    r_stark, r_schwach, r_schutz = tol(4700, 1) + rng.uniform(15, 45, N), tol(82_000, 1), tol(2200, 1)      # dazu der Ausgang des Pico
    quelle = r_stark * r_schwach / (r_stark + r_schwach)
    ra, rb, rc = tol(2400, 1), tol(12_000, 1), tol(22_000, 1)
    oben, unten = v * (rb + rc) / (ra + rb + rc), v * rc / (ra + rb + rc)
    versatz = rng.uniform(-0.013, 0.013, (2, N))                            # LM393: 9 mV, dazu 400 nA an 10 kOhm
    print(f'Fenster der Hardware am Messpunkt: {unten.mean():.3f} V ({unten.min():.3f} bis {unten.max():.3f}), {oben.mean():.3f} V ({oben.min():.3f} bis {oben.max():.3f}); im Programm enger: {Werte.unten} bis {Werte.oben} V')
    # hoch: so weit hebt der Strom im Minus den Roboter über die Station
    punkt = lambda r, q, hoch=0.0: ref + hoch + (v - ref - hoch) * (r + r_schutz) / (r + r_schutz + q)
    grad = lambda ohm, schutz=Werte.schutz, b=Werte.b: 1 / (1 / 298.15 + np.log(np.maximum(ohm - schutz, 1) / 4700) / b) - 273.15
    print('  Grad   stark [V]              schwach [V]            Hardware gibt frei   Kennspannung, wie das Programm sie sieht')
    adc = lambda u: (u + plus(0, 0.0032)) / (v - plus(0.030, 0.010)) * (3.3 - 0.030)        # 4 Stufen Fehler; die Referenz liegt 20 bis 40 mV unter 3V3
    for t in (-15, -5, 0, 25, 45, 50, 60):
        r = ntc(t)
        s, w = punkt(r, quelle), punkt(r, r_schwach)
        frei = (s > unten + versatz[0]) & (s < oben + versatz[1])
        k = kennung(adc(s), adc(w))[0]
        print(f'  {t:4d}   {s.mean():.3f} ({s.min():.3f} bis {s.max():.3f})  {w.mean():.3f} ({w.min():.3f} bis {w.max():.3f})  {100 * frei.mean():5.1f} %              {k.min():.3f} bis {k.max():.3f} V (erlaubt {Werte.kennung - Werte.kenn_ab:.3f} bis {Werte.kennung + Werte.kenn_ab:.3f})')
    w = np.array([punkt(ntc(t), r_schwach).max() for t in (-10, 0)])
    print(f'Bei schwacher Speisung höchstens {w[0]:.2f} V (-10 Grad): Die Hardware sperrt dann sicher. Jeder Widerstand ohne Kennspannung: 0 V, auch zwei nasse Finger')
    print(f'HomeMY schließt die Erkennung kurz (0,2 V am Optokoppler): {(0.2 + (v - 0.2) * r_schutz / (r_schutz + quelle)).max():.2f} V, also unter dem Fenster')
    print(f'Akku-Plus berührt die Erkennung: {(42 - 5.1) ** 2 / 2200:.2f} W im Schutzwiderstand (verträgt 2 W)')
    print('\n== Temperatur am Akku ==')
    print('Gemessen wird der Unterschied zwischen starker und schwacher Speisung. Was der Strom im Minus an Spannung abfallen lässt, hebt sich dabei auf.')
    for hoch in (0.0, 0.130, 0.250):
        for t in (0, 45):
            r = ntc(t)
            stark = adc(punkt(r, quelle, hoch))
            g = grad(kennung(stark, adc(punkt(r, r_schwach, hoch)))[1])
            x = (stark - 1.235) / (3.3 - 1.235)
            print(f'  Minus hebt um {1000 * hoch:3.0f} mV, wirklich {t:2d} Grad: angezeigt {g.mean():5.1f} ({g.min():.1f} bis {g.max():.1f}, 95 % über {np.quantile(g, 0.05):.1f}); '
                  f'mit starker Speisung allein (erste Fassung): {np.median(grad(4445 * x / (1 - x), 2200, 3977)):.1f}')
    print(f'Die Station lädt von {Werte.kalt:.0f} bis {Werte.warm:.0f} Grad Anzeige')


def einschwingen():
    """Das ganze Netz am Messpunkt aus schaltung.py: Wie weit ist der Pico 0,2 und 0,3 ms nach dem Umschalten noch vom Endwert weg?"""
    print('\n== Nach dem Umschalten auf schwache Speisung ==')
    knoten, faktor = ('R_N', 'R', 'R_F', 'A_R'), {'': 1.0, 'k': 1e3, 'p': 1e-12, 'n': 1e-9}
    zahl = lambda w: float(w.split()[0].replace(',', '.')) * faktor[(w.split() + [''])[1]]
    teile = [(ref[0], *t['pins'].values(), zahl(t['wert'])) for ref, t in PLATINEN['S'].items() if ref[0] in 'RC' and set(t['pins'].values()) & set(knoten)]
    nr, z = {k: i for i, k in enumerate(knoten)}, lambda p: 1 + rng.uniform(-p, p) / 100

    def netz(stark, teile, hinten):
        g, q, c = np.zeros((4, 4)), np.zeros(4), np.zeros(4)
        g[1, 1] += 1 / hinten
        for art, a, b, w in teile:
            if 'STARK' in (a, b):
                if not stark:
                    continue
                w += 30
            if art == 'C':
                c[nr[a]] += w
                continue
            for x, y in ((a, b), (b, a)):
                if x in nr:
                    g[nr[x], nr[x]] += 1 / w
                    if y in nr:
                        g[nr[x], nr[y]] -= 1 / w
                    else:
                        q[nr[x]] += 1 / w                                   # 3V3 und STARK sind 1, die Kennspannung ist 0
        return g, q, c
    for t in (-10, 0, 25, 45, 60):
        frueh, grade = [], []
        for _ in range(400):
            echt = [(a, x, y, w * z(1 if a == 'R' else 10)) for a, x, y, w in teile]
            hinten = ntc(t)[0]
            (gs, qs, _), (gw, qw, c) = netz(True, echt, hinten), netz(False, echt, hinten)
            c[nr['R']] += rng.uniform(0.4e-9, 1.5e-9) + rng.uniform(0, 1e-9)                # D9 bei 0 bis 3 V (Vishay 88369, Bild 4) und die Leitung
            c[nr['R_N']] += 0.3e-9
            xs, xw, ref = np.linalg.solve(gs, qs), np.linalg.solve(gw, qw), 1.235 + rng.uniform(-0.025, 0.025)
            werte, vektoren = np.linalg.eig(-gw / c[:, None])
            zur = lambda us: (xw + (vektoren @ (np.exp(werte * us * 1e-6) * np.linalg.solve(vektoren, xs - xw))).real)[3]
            volt = lambda anteil: ref + (3.3 - ref) * anteil
            frueh.append(1000 * (volt(zur(300)) - volt(xw[3])))
            fuehler = kennung(volt(xs[3]), volt(zur(200)))[1] - Werte.schutz
            genau = kennung(volt(xs[3]), volt(xw[3]))[1] - Werte.schutz
            g = lambda o: 1 / (1 / 298.15 + np.log(o / Werte.r25) / Werte.b) - 273.15
            grade.append(g(fuehler) - g(genau))
        print(f'{t:4d} Grad: nach 0,3 ms noch {max(frueh):4.1f} mV über dem Endwert (erlaubt {1000 * Werte.drift:.0f}); Temperatur nach 0,2 ms um höchstens {max(grade):.2f} Grad zu warm')


def freigabe():
    """FREI - R9 - F_X mit C11 - R37 - Basis von Q5: hält während der 0,5 ms, schaltet danach ab."""
    print('\n== Freigabe durch die Hardware (R10, R9, C11, R37, Q5) ==')
    def lauf(c, tief, hfe, ube, dauer, impuls=None, dt=5e-6):
        x, t, kleinster = ube + (5 - ube) * 820 / 3700, 0.0, 9.9
        while t < dauer:
            zu = (tief - x) / 680 if impuls is None or t < impuls else (5 - x) / 2880
            basis = max(0.0, (x - ube) / 820)
            x, t, kleinster = x + (zu - basis) * dt / c, t + dt, min(kleinster, basis)
            if impuls is None and basis * hfe < 0.035:
                return t
        return kleinster * hfe / 0.035
    aus = [1000 * lauf(22e-6 * k, tief, hfe, ube, 0.1) for k in (0.8, 1.2) for tief in (0.1, 0.4) for hfe in (120, 450) for ube in (0.6, 0.75)]
    print(f'Meldet der Vergleicher „nicht erkannt“, sperrt Q5 nach {min(aus):.0f} bis {max(aus):.0f} ms')
    for k, name in ((0.8, 'neuer C11'), (0.3, 'C11 auf 30 % gealtert')):
        print(f'{name}: während 0,6 ms schwacher Speisung fließt noch mindestens das {min(lauf(22e-6 * k, 0.05, 120, ube, 0.003, 0.0006) for ube in (0.6, 0.75)):.1f}-Fache des nötigen Basisstroms')


def abschaltung():
    print('\n== Zweite Abschaltung am Akku (TPS3701) ==')
    warm = tol(1, 0.0875)                                                   # 25 ppm/K bei 35 K
    r3, r5, r4 = tol(1e6, 0.1) * warm, tol(6200, 1), tol(9530, 0.1) * tol(1, 0.0875)           # R5 und R12 parallel
    strom = rng.uniform(-25e-9, 25e-9, (2, N))                              # in die beiden Eingänge
    summe = (r3 + r5 + r4)
    s = rng.uniform(0.397, 0.403, N) * summe / r4 + strom.sum(axis=0) * r3
    tief = rng.uniform(0.397, 0.403, N) * summe / (r4 + r5) + strom.sum(axis=0) * r3        # Eingang INA, fallend
    einer = 0.4 * (1e6 + 12400 + 9530) / 9530
    hys = rng.uniform(0.002, 0.012, N) * summe / r4
    print(f'aus über {s.mean():.2f} V ({s.min():.2f} bis {s.max():.2f}), wieder ein {hys.mean():.2f} V tiefer; aus unter {tief.mean():.1f} V ({tief.min():.1f} bis {tief.max():.1f}) und wenn R3 bricht; bricht R5 oder R12: aus über {einer:.1f} V; '
          f'Dauerstrom aus dem Akku {42 / 1.0157e6 * 1e6:.0f} uA')


def relais():
    print('\n== Relais Finder 40.52.9.024 ==')
    for t in (20, 60):
        r = 900 * (1 + 0.0039 * (t - 20))
        anzug = 17.5 * (1 + 0.0039 * (t - 20))
        print(f'{t} Grad: zieht sicher ab {anzug:.1f} V an, an der Spule liegen mindestens {24 * 0.96 - 0.4 - 0.2:.1f} V; Strom {1000 * 23 / r:.0f} mA')
    print(f'Ladebaustein, Basisstrom Q1: {(12 - 0.7) / 22e3 * 1000:.2f} mA für 27 mA, also nur {27 / ((12 - 0.7) / 22e3 * 1000):.0f}-fach verstärkt (BC546B: mindestens 200-fach)')
    q5, q6 = (4.75 - 0.75) / 3700 * 1000, (3.2 - 0.75 - 0.15) / 2200 * 1000
    print(f'Station, Basisstrom Q6: {q6:.2f} mA für 27 mA ({27 / q6:.0f}-fach), Q5: {q5:.2f} mA für 34 mA ({34 / q5:.0f}-fach); LM393 zieht {5.25 / 2200 * 1000:.1f} mA, dazu kurz {1.7 / 680 * 1000:.1f} mA aus C11 (erlaubt 6 mA)')
    print(f'FREI hoch: {0.75 + q5 * 1.5:.2f} V am Pico (sicher erkannt ab 2,0 V)')
    print(f'Schwächster Optokoppler (Rang C, 200 %, halb gealtert, 60 Grad): HOLD {4.1 * 2 * 0.5 * 0.82:.1f} mA, nötig {12.4 / 21.8:.2f} mA')


def weiche():
    print('\n== Weiche: der Fernschalter des 24/48 an J9 ==')
    zener, r, led, paar = tol(20, 6), tol(1500, 1), rng.uniform(1.0, 1.4, N), lambda u, z, r, l: np.maximum(0, (u - z - l) / r) * 1000
    for u in (33, 38, 42, 47):
        i = paar(u, zener, r, led)
        print(f'J9 mit {u} V: {i.min():.1f} bis {i.max():.1f} mA durch die Leuchtdiode (an ab höchstens 3,0 mA bei 25 und rund 5,5 mA bei 60 Grad, erlaubt 50 mA), R1 höchstens {(i.max() / 1000) ** 2 * 1500:.2f} W, '
              f'D3 höchstens {i.max() * 21.2 / 1000:.2f} W, {60 + i.max() * 21.2 / 1000 * 110:.0f} Grad')
    aus = (zener + led).min()
    print(f'sicher aus unter {aus:.1f} V. Ist J9 abgeschaltet, heben die Dioden ihn nur auf {45e-6 * 147e3:.1f} V (Sperrstrom typisch 45 uA bei 100 Grad, Teiler der PMU 147 kOhm)')


def verluste():
    print('\n== Verluste und Erwärmung, Luft 60 Grad ==')
    diode = lambda i: 0.55 * i + 0.009 * i * i                              # ST, Obergrenze, heiß
    beide = lambda i: 2 * diode(i / 2)                                      # beide Hälften parallel
    kk, innen = 14, 4                                                       # K/W: SK 104 25,4; isolierte Diode samt Übergang
    for name, p, rth, grenze in (
            ('Station, Q1, 5,5 A', 5.5 ** 2 * 0.020 * 1.6, kk + 2, 175),
            ('Station, Q3, 2 A, ohne Kühlkörper', 2 ** 2 * 0.060 * 1.5, 62, 175),
            ('Station, Q3, 5 A, kleiner Aufsteckkühlkörper', 5 ** 2 * 0.060 * 1.6, 25 + 2, 175),
            ('Ladebaustein, D1, 2 A', beide(2), kk + innen, 175),
            ('Ladebaustein, D1, 5 A', beide(5), kk + innen, 175),
            ('Ladebaustein, D8, 2,9 A (65 W am Rechner)', beide(2.9), kk + innen, 175),
            ('Ladebaustein, D8, 5,5 A (voll)', beide(5.5), kk + innen, 175),
            ('Weiche, D1, 2 A (60 W)', diode(2), kk + innen, 175),
            ('Weiche, D1, 5,2 A (voll)', diode(5.2), kk + innen, 175),
            ('Weiche, D2, 0,3 A, ohne Kühlkörper', diode(0.3), 62, 175)):
        print(f'{name:44s} {p:5.2f} W, mit {rth:2d} K/W {p * rth:4.0f} K wärmer, Kristall {60 + p * rth:4.0f} Grad (erlaubt {grenze})')


def ladeende():
    print('\n== Kommt der Akku auf 95 %? ==')
    # Spannungsabfälle bei Strom i: Leitung und Kontakte, Schalter, Messwiderstand, Relais, Sicherung, Diode
    def abfall(i):
        return i * (0.08 + 0.02 + 0.06 + 0.015 + 0.04 + 0.012) + 0.40 + 0.055 * np.log(max(i, 1e-3) / 2 * 10) / np.log(10) + 0.02 * i
    for lader in (41.8, 42.0, 42.2):
        for i in (2.0, 1.5, 1.0, 0.7, 0.5):
            akku = lader - abfall(i)
            if akku >= 41.1 + 0.1 * i:
                print(f'Ladegerät {lader:.1f} V: bei 95 % (41,1 V Ruhespannung) fließen noch {i:.1f} A, am Akku stehen {akku:.2f} V')
                break
        else:
            print(f'Ladegerät {lader:.1f} V: 95 % werden nicht erreicht')


if __name__ == '__main__':
    erkennung(), einschwingen(), freigabe(), abschaltung(), relais(), weiche(), verluste(), ladeende()
