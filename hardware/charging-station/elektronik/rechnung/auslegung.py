"""Auslegung der Elektronik: Erkennung, Abschaltung bei 42,6 V, Relais, Verluste, Ladeende. Nur gerechnet.

    python3 auslegung.py

Kennwerte aus den Datenblättern (Quellen in ../README.md), Toleranzen gleichverteilt, 200 000 Exemplare.
"""
import numpy as np

rng = np.random.default_rng(1)
N = 200_000
tol = lambda wert, prozent: wert * (1 + rng.uniform(-prozent, prozent, N) / 100)


def ntc(t, r25=4700.0, b=3977.0):
    return r25 * np.exp(b * (1 / (t + 273.15) - 1 / 298.15))


def erkennung():
    print('== Erkennung ==')
    v, ref = tol(3.3, 2), tol(1.235, 1.2)                                   # Pico 3V3, LM385B-1.2
    r_stark, r_schwach, r_schutz = tol(4700, 1), tol(82_000, 1), tol(2200, 1)
    r25, b = tol(4700, 5), tol(3977, 0.75)
    quelle = r_stark * r_schwach / (r_stark + r_schwach)
    ra, rb, rc = tol(3300, 1), tol(8200, 1), tol(22_000, 1)
    oben, unten = v * (rb + rc) / (ra + rb + rc), v * rc / (ra + rb + rc)
    versatz = rng.uniform(-0.012, 0.012, (2, N))                            # LM393 mit 47 kOhm am Eingang
    print(f'Fenster am Messpunkt: {unten.mean():.3f} V ({unten.min():.3f} bis {unten.max():.3f}), {oben.mean():.3f} V ({oben.min():.3f} bis {oben.max():.3f})')
    punkt = lambda r, q: ref + (v - ref) * (r + r_schutz) / (r + r_schutz + q)
    print('  Grad   stark [V]              schwach [V]            Hardware gibt frei')
    for t in (-15, -5, 0, 25, 45, 50, 60):
        r = ntc(t, r25, b)
        s, w = punkt(r, quelle), punkt(r, r_schwach)
        frei = (s > unten + versatz[0]) & (s < oben + versatz[1])
        print(f'  {t:4d}   {s.mean():.3f} ({s.min():.3f} bis {s.max():.3f})  {w.mean():.3f} ({w.min():.3f} bis {w.max():.3f})  {100 * frei.mean():5.1f} %')
    # Fremder Widerstand, der gerade noch durch das Fenster passt: was zeigt er bei schwacher Speisung?
    grenze = oben + 0.012
    rx = grenze * quelle / (v - grenze)                                     # samt Schutzwiderstand
    print(f'Fremder Widerstand an der oberen Fenstergrenze: {np.median(rx - r_schutz) / 1000:.0f} kOhm, schwach höchstens {(v * rx / (rx + r_schwach)).max():.3f} V; '
          f'der Roboter mindestens {punkt(ntc(50, r25, b), r_schwach).min():.3f} V. Schwelle im Programm 1,20 V')
    print(f'HomeMY schließt die Erkennung kurz (0,2 V am Optokoppler): {(0.2 + (v - 0.2) * r_schutz / (r_schutz + quelle)).max():.2f} V, also unter dem Fenster')
    print(f'Akku-Plus berührt die Erkennung: {(42 - 5.1) ** 2 / 2200:.2f} W im Schutzwiderstand')


def abschaltung():
    print('\n== Zweite Abschaltung am Akku (TPS3701) ==')
    r1, r2, r3 = tol(1e6, 0.1), tol(9530, 0.1), tol(1.8e6, 1)
    u = rng.uniform(0.397, 0.403, N)
    unten = r2 * r3 / (r2 + r3)
    s = u * (r1 + unten) / unten
    hys = rng.uniform(0.002, 0.012, N) * (r1 + unten) / unten
    print(f'aus bei {s.mean():.2f} V ({s.min():.2f} bis {s.max():.2f}), wieder ein {hys.mean():.2f} V tiefer; Dauerstrom aus dem Akku {42 / 1.0095e6 * 1e6:.0f} uA')


def relais():
    print('\n== Relais Finder 40.52.9.024 ==')
    for t in (20, 50):
        r = 900 * (1 + 0.0039 * (t - 20))
        anzug = 17.5 * (1 + 0.0039 * (t - 20))
        print(f'{t} Grad: zieht sicher ab {anzug:.1f} V an, an der Spule liegen mindestens {24 * 0.96 - 0.4 - 0.2:.1f} V; Strom {1000 * 23 / r:.0f} mA')
    print(f'Ladebaustein, Basisstrom Q1: {(12 - 0.7) / 22e3 * 1000:.2f} mA für 27 mA, also nur {27 / ((12 - 0.7) / 22e3 * 1000):.0f}-fach verstärkt (BC546B: mindestens 200-fach)')
    q5, q6 = (4.75 - 0.75) / 3200 * 1000, (3.2 - 0.75 - 0.15) / 2200 * 1000
    print(f'Station, Basisstrom Q6: {q6:.2f} mA für 27 mA ({27 / q6:.0f}-fach), Q5: {q5:.2f} mA für 31 mA ({31 / q5:.0f}-fach); LM393 zieht {5.25 / 2200 * 1000:.1f} mA (erlaubt 6 mA)')


def weiche():
    print('\n== Weiche: der Fernschalter des 24/48 an J9 ==')
    zener, r, led, paar = tol(20, 6), tol(1800, 1), rng.uniform(1.0, 1.4, N), lambda u, z, r, l: np.maximum(0, (u - z - l) / r) * 1000
    for u in (33, 38, 42):
        i = paar(u, zener, r, led)
        print(f'J9 mit {u} V: {i.min():.1f} bis {i.max():.1f} mA durch die Leuchtdiode (an ab höchstens 3,0 mA, empfohlen 5 bis 10 mA), Widerstand höchstens {(i.max() / 1000) ** 2 * 1800:.2f} W')
    aus = (zener + led).min()
    print(f'sicher aus unter {aus:.1f} V. Ist J9 abgeschaltet, heben die Dioden ihn nur auf {45e-6 * 147e3:.1f} V (Sperrstrom typisch 45 uA bei 100 Grad, Teiler der PMU 147 kOhm)')


def verluste():
    print('\n== Verluste und Erwärmung ==')
    diode = lambda i: 0.55 * i + 0.009 * i * i                              # ST, Obergrenze, heiß
    for name, p, rth in (
            ('Station, Schalter Netz, 5,1 A, IRF4905', 5.1 ** 2 * 0.020 * 1.5, 20),
            ('Station, Schalter Akku, 2 A, IRF5210', 2 ** 2 * 0.060 * 1.5, 62),
            ('Station, Schalter Akku, 5 A, IRF5210', 5 ** 2 * 0.060 * 1.5, 20),
            ('Ladebaustein, Diode, 2 A', diode(2), 20 + 3),                 # samt 3,2 K/W in der isolierten Diode
            ('Ladebaustein, Diode, 5 A', diode(5), 20 + 3),
            ('Weiche, 12-V-Wandler unterwegs, 2 A (60 W)', diode(2), 10 + 3),
            ('Weiche, 12-V-Wandler unterwegs, 5,2 A (voll)', diode(5.2), 10 + 3),
            ('Weiche, 5-V-Wandler, 0,3 A', diode(0.3), 62)):
        print(f'{name:48s} {p:5.2f} W, mit {rth:2d} K/W {p * rth:4.0f} K wärmer')


def ladeende():
    print('\n== Kommt der Akku auf 95 %? ==')
    # Spannungsabfälle bei Strom i: Leitung und Kontakte, Schalter, Messwiderstand, Relais, Diode
    def abfall(i):
        return i * (0.08 + 0.02 + 0.06 + 0.015 + 0.04) + 0.40 + 0.055 * np.log(max(i, 1e-3) / 2 * 10) / np.log(10) + 0.02 * i
    for lader in (41.8, 42.0, 42.2):
        for i in (2.0, 1.5, 1.0, 0.7, 0.5):
            akku = lader - abfall(i)
            if akku >= 41.1 + 0.1 * i:
                print(f'Ladegerät {lader:.1f} V: bei 95 % (41,1 V Ruhespannung) fließen noch {i:.1f} A, am Akku stehen {akku:.2f} V')
                break
        else:
            print(f'Ladegerät {lader:.1f} V: 95 % werden nicht erreicht')


if __name__ == '__main__':
    erkennung(), abschaltung(), relais(), weiche(), verluste(), ladeende()
