"""Losfahren neben Möbeln: Hält /table_leave etwas für einen Tisch, das keiner ist, und kommt der Roboter trotzdem weiter?

Vor jedem Auftrag fährt HomeMY zuerst vom Tisch weg, falls er an einem steht. Kennt er keinen, sieht er nach. In zwei fremden Wohnungen
hielt er so etwas neben sich für einen Tisch, wartete dreimal eine Minute, und der Auftrag war gescheitert (Gegenprobe, 29.12.2026).

Filter, Riegel, Kantenmessung und Tischprogramm sind der echte Code aus src/homemy_l2, Sensor und Antrieb nachgebildet wie in testfahrten.py.
Die Wohnungen sind die 24 aus tools/fahrsimulation/gegenprobe/satz_a, gerechnet wird mit dem, was im Umkreis von 1 m steht.

Aufruf: python wegfahren.py stellen <arm.urdf>, die beiden Orte aus der Gegenprobe
        python wegfahren.py zufall <arm.urdf> [--fahrten 60] [--ab 0], irgendwo dicht vor oder neben Möbeln in Tischhöhe
        python wegfahren.py neustart <arm.urdf> [--fahrten 36], am Standplatz: Merkt er nach einem Neustart, dass er dort steht?
"""
import argparse
import json
import math
import time
from multiprocessing import Pool

import numpy as np

import testfahrten as T
import tischanfahrt as A
from homemy_l2.approach import FURTHER_OUT, OUTWARD, ROOM, SHOULDER, TableApproach
from homemy_l2.drive import Drivetrain, VirtualRobot
from homemy_l2.edge import EdgeFinder
from homemy_l2.scene import Boxes
from homemy_l2.zones import AXLE

SATZ = T.REPO / 'tools' / 'fahrsimulation' / 'gegenprobe' / 'satz_a'
GEDULD = 30.0               # s, dann gilt er als hängen geblieben. Das alte Programm wartete dreimal 60 s
# Wohnung, (x, y, Grad) am Ende seines Rückwegs und dort, wo er den Auftrag bekam, und in welche Richtung er sich davor auf der Stelle drehte
STELLEN = {'neben dem Küchentisch': ('w5_4', (3.95, 2.30, 180.0), (3.397, 2.331, -123.8), 1),
           'neben den Windelkartons': ('w2_4', (4.85, 5.78, -175.9), (4.352, 5.761, 16.2), -1)}


def waende(wohnung):
    """Um jeden Raum eine Wand, ohne die Türen"""
    dick, hoch = wohnung['walls']['thickness'], wohnung['walls']['height']
    for raum in wohnung['rooms'].values():
        x0, x1, y0, y1 = raum['box']
        for laengs, (a0, a1, von, bis) in ((1, (x0 - dick, x0, y0 - dick, y1 + dick)), (1, (x1, x1 + dick, y0 - dick, y1 + dick)),
                                           (0, (y0 - dick, y0, x0, x1)), (0, (y1, y1 + dick, x0, x1))):
            tueren = sorted((t['box'][2 * laengs], t['box'][2 * laengs + 1], t['height']) for t in wohnung['doors']
                            if t['box'][2 - 2 * laengs] < a1 - 1e-6 and t['box'][3 - 2 * laengs] > a0 + 1e-6)
            for start, ende, oben in tueren + [(bis, bis, 0.0)]:
                for p, q, unten in ((von, min(start, bis), 0.0), (max(start, von), min(ende, bis), oben)):
                    if q - p > 1e-3 and unten < hoch and q > von:
                        yield ((a0, p, unten), (a1, q, hoch)) if laengs else ((p, a0, unten), (q, a1, hoch))
                von = max(von, ende)


def wohnung(name):
    return json.loads((SATZ / f'{name}.json').read_text())['jetzt']


def dinge(name, x, y):
    """Alles, was im Umkreis von 1 m steht, als Kästen (untere, obere Ecke)"""
    w = wohnung(name)
    alle = [((a, c, e), (b, d, f)) for ding in w['bodies'] for a, b, c, d, e, f in ding['boxes']] + list(waende(w))
    return [k for k in alle if k[0][0] - 1 < x < k[1][0] + 1 and k[0][1] - 1 < y < k[1][1] + 1]


class Stelle:
    """Ein Roboter mit hängenden Armen in einer der Wohnungen."""

    def __init__(self, name, ort, seed=0):
        """ort: (x, y, Grad)"""
        (x, y, _), hoch = ort, wohnung(name)['walls']['height']
        ringsum, decke = dinge(name, x, y), ((x - 6, y - 6, hoch), (x + 6, y + 6, hoch + 0.1))
        self.r = VirtualRobot(T._modell, ringsum, Boxes(ringsum + [decke]), A.winkel(A.RUHE), seed=seed, head_hz=T._kopf, noise=T._rauschen,
                              governor=T._regler, drivetrain=Drivetrain(delay=0.1, braking=0.5))
        self.hin(ort)
        self.lauf, self.finder, self.geglaettet, self.engste = None, EdgeFinder(from_afar=True), (0.0, 0.0), 1.0
        self.r.on_surroundings = self._wolke

    def hin(self, ort):
        r = self.r
        r.x, r.y, r.yaw = ort[0], ort[1], math.radians(ort[2])
        r.believed = r.x, r.y, r.yaw
        r.track = [(r.now, *r.believed)]

    def frei(self, x, y, grad):
        """m bis zum nächsten Ding, wenn er dort stünde"""
        return self.r.gap((x, y, math.radians(grad)), coarse=True)

    def _wolke(self, stamp, points, where):
        """Wie in table_node.py: Beim Zurückfahren zählt nur die Odometrie."""
        if self.lauf and self.lauf.state.startswith('looks'):
            view = self.lauf.view(where)
            self.lauf.on_edge(stamp, view, *self.finder.add(stamp, points, where, view))

    def schritt(self, v, w):
        soll = min(max(v, -A.TEMPO[1]), A.TEMPO[0]), min(max(w, -A.TEMPO[2]), A.TEMPO[2])
        self.geglaettet = tuple(
            ist + min(max(s - ist, -g / 20), g / 20) for s, ist, (an, ab) in zip(soll, self.geglaettet, A.RAMPEN)
            for g in [an if abs(s) >= abs(ist) and s * ist >= 0 else ab])
        for _ in range(10):
            self.r.step(*self.geglaettet)
        if round(20 * self.r.now) % 6 == 0:
            self.engste = min(self.engste, self.r.gap(coarse=True))

    def bogen(self, meter, grad=0.0, frist=20.0):
        """So weit vor, an der Radachse gemessen, und dabei gleichmäßig so weit gedreht. meter 0: auf der Stelle."""
        r, ende, weg, yaw, soll = self.r, self.r.now + frist, 0.0, self.r.believed[2], math.radians(grad)

        def achse():
            return r.believed[0] + AXLE * math.cos(r.believed[2]), r.believed[1] + AXLE * math.sin(r.believed[2])
        hier = achse()
        while r.now < ende and (weg < meter - 0.004 if meter else abs(soll - r.believed[2] + yaw) > 0.02):
            v = max(0.02, min(0.10, 0.8 * (meter - weg))) if meter else 0.0
            fehlt = (soll * weg / meter if meter else soll) - (r.believed[2] - yaw)
            self.schritt(v, v * soll / meter + 1.5 * fehlt if meter else math.copysign(max(0.05, min(0.25, 1.2 * abs(fehlt))), fehlt))
            hier, vorher = achse(), hier
            weg += math.dist(hier, vorher)
        for _ in range(8):
            self.schritt(0.0, 0.0)

    def weg(self):
        """/table_leave an einem Ort, den das Programm nicht kennt"""
        r, von = self.r, self.r.believed
        self.lauf, ab, nachgesehen = TableApproach.at_unknown_place(von), r.now, 1
        self.finder.forget()
        while not self.lauf.done and r.now - ab < GEDULD:
            vorher = self.lauf.state
            self.schritt(*self.lauf.update(r.now, r.believed))
            if self.lauf.state == 'goes back':
                r.latch.on_table_ahead(r.now)
            if self.lauf.state != vorher and self.lauf.state.startswith('looks'):
                self.finder.forget()
                nachgesehen += 1
        history = self.lauf.history
        return dict(ende=self.lauf.state, warum=self.lauf.why, dauer=round(r.now - ab, 1), nachgesehen=nachgesehen,
                    vermutet=any(state == 'goes back' for _, state, _ in history), weit=round(math.dist(von[:2], r.believed[:2]), 2),
                    gedreht=round(math.degrees(r.believed[2] - von[2])), engste=round(100 * self.engste, 1))


def an_der_stelle(auftrag):
    was, seed = auftrag
    name, (x0, y0, grad0), (x1, y1, grad1), seite = STELLEN[was]
    a, b = ((x + AXLE * math.cos(math.radians(g)), y + AXLE * math.sin(math.radians(g))) for x, y, g in ((x0, y0, grad0), (x1, y1, grad1)))
    im_bogen = 2 * math.remainder(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - grad0, 360)
    s = Stelle(name, (x1, y1, grad1), seed)
    s.hin((x0, y0, grad0))
    s.r.wait(0.9)
    s.r.latch.release(s.r.now)
    s.bogen(math.dist(a, b), im_bogen)
    s.bogen(0.0, (grad1 - grad0 - im_bogen) % 360 - (360 if seite < 0 else 0))
    return dict(ort=was, seed=seed) | s.weg()


def irgendwo(seed):
    """Er kam geradeaus und drehte sich dort auf der Stelle, mit mindestens 3 cm Luft. Vor ihm, bis 70 Grad daneben, steht etwas in Tischhöhe."""
    z, namen = np.random.default_rng(seed), sorted(p.stem for p in SATZ.glob('*.json'))
    while True:
        name = namen[z.integers(len(namen))]
        w = wohnung(name)
        flaechen = [(ding['name'], k) for ding in w['bodies'] for k in ding['boxes'] if 0.55 < k[5] < 0.94 and min(k[1] - k[0], k[3] - k[2]) > 0.05]
        if not flaechen:
            continue
        was, (a, b, c, d, *_) = flaechen[z.integers(len(flaechen))]
        x, y, gedreht, weit = z.uniform(a - 0.55, b + 0.55), z.uniform(c - 0.55, d + 0.55), z.uniform(-180, 180), z.uniform(0.2, 0.6)
        grad = math.degrees(math.atan2(min(max(y, c), d) - y, min(max(x, a), b) - x)) + z.uniform(-70, 70)
        if a < x < b and c < y < d:
            continue
        g, an = math.radians(grad), math.radians(grad - gedreht)
        ax, ay = x + AXLE * math.cos(g), y + AXLE * math.sin(g)
        ringsum = [k for k in dinge(name, x, y) if k[1][2] > 0.03 and k[0][2] < 1.2]
        if min(math.hypot(max(k[0][0] - p, 0, p - k[1][0]), max(k[0][1] - q, 0, q - k[1][1])) for k in ringsum for p, q in
               ((ax - t * weit * math.cos(an), ay - t * weit * math.sin(an)) for t in (0, 0.5, 1))) < 0.30:
            continue                            # so dicht an der Radachse steht nie etwas
        s = Stelle(name, (x, y, grad), seed)
        if not 0.03 < s.frei(x, y, grad) < 0.20:
            continue
        wege = [(0.0, grad - q * gedreht) for q in np.linspace(0, 1, 2 + int(abs(gedreht) / 10))]
        wege += [(q, grad - gedreht) for q in np.arange(0.05, weit + 0.05, 0.05)]
        if all(s.frei(ax - q * math.cos(an) - AXLE * math.cos(math.radians(h)), ay - q * math.sin(an) - AXLE * math.sin(math.radians(h)), h) > 0.03
               for q, h in wege):
            break
    s.hin((ax - (weit + AXLE) * math.cos(an), ay - (weit + AXLE) * math.sin(an), grad - gedreht))
    s.r.wait(0.9)
    s.r.latch.release(s.r.now)
    s.bogen(weit)
    s.bogen(0.0, gedreht)
    return dict(ort=f'{name}, {was}', seed=seed, da=[round(s.r.x, 2), round(s.r.y, 2), round(math.degrees(s.r.yaw))]) | s.weg()


def neustart(auftrag):
    """Er steht, wo ihn die Anfahrt hinstellt, und weiß es nicht mehr."""
    reihe, seed = auftrag
    anders = getattr(A, reihe)(seed)
    tuer = anders.get('tuer')
    f = A.Fahrt(seed=seed, **{k: v for k, v in anders.items() if k not in ('haengt', 'tuer', 'zurueck')})
    r, regel, z = f.r, A.armregel(), np.random.default_rng(500 + seed)
    tief = min(round(100 * (f.tiefe() if not f.rund else f.rund - math.hypot(f.ding[0] - f.rund, f.ding[1]))), 28)
    weit = next((q for q in (regel(f.hoehe, d / 100) for d in range(tief, 3, -1)) if q), 0.28)
    weiter = min(max(ROOM - OUTWARD - tuer, 0.0), FURTHER_OUT) if tuer else 0.0
    r.x, r.y, r.yaw = -weit, f.ding[1] + f.links * (SHOULDER + OUTWARD + weiter), math.radians(z.uniform(-2, 2))
    r.believed = r.x, r.y, r.yaw
    r.track = [(0.0, *r.believed)]
    r.on_surroundings = None
    r.wait(0.9)
    r.latch.release(r.now)
    lauf, finder, ab = TableApproach.at_unknown_place(r.believed), EdgeFinder(from_afar=True), r.now

    def wolke(stamp, points, where):
        view = lauf.view(where)
        lauf.on_edge(stamp, view, *finder.add(stamp, points, where, view))
    r.on_surroundings = wolke
    while lauf.state.startswith('looks') and r.now - ab < 3.5:
        f.schritt(*lauf.update(r.now, r.believed))
    return dict(reihe=reihe, seed=seed, gemerkt=lauf.state == 'goes back')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('was', choices=['stellen', 'zufall', 'neustart'])
    p.add_argument('urdf')
    p.add_argument('--fahrten', type=int, default=None)
    p.add_argument('--ab', type=int, default=0)
    p.add_argument('--json', help='hier hinein auch jede einzelne Fahrt')
    p.add_argument('--kerne', type=int, default=4)
    args = p.parse_args()
    t0, n = time.time(), args.fahrten or dict(stellen=2, zufall=60, neustart=36)[args.was]
    saaten = range(args.ab, args.ab + n)
    if args.was == 'neustart':
        funktion, auftraege = neustart, [(reihe, s) for reihe in ('zufall', 'hohe_flaeche', 'am_runden', 'im_fach', 'mit_tuer') for s in saaten]
    else:
        funktion, auftraege = (an_der_stelle, [(was, s) for was in STELLEN for s in saaten]) if args.was == 'stellen' else (irgendwo, list(saaten))
    with Pool(args.kerne, initializer=T.vorbereiten, initargs=(args.urdf,)) as pool:
        ergebnisse = []
        for e in pool.imap(funktion, auftraege, chunksize=1):
            ergebnisse.append(e)
            if args.was != 'neustart':
                print(f"{'ok   ' if e['ende'] == 'is away' else 'HÄNGT'} {e['ort']:44.44} {e['seed']:3} {e['dauer']:5.1f} s  {100 * e['weit']:3.0f} cm {e['gedreht']:4}° "
                      f"{e['nachgesehen']}-mal nachgesehen, Abstand {e['engste']:4.1f} cm | {e['warum']}", flush=True)
    if args.was == 'neustart':
        for reihe in dict.fromkeys(e['reihe'] for e in ergebnisse):
            alle = [e['gemerkt'] for e in ergebnisse if e['reihe'] == reihe]
            print(f'{reihe:14} {sum(alle)} von {len(alle)} gemerkt')
    else:
        print(f"{sum(e['ende'] != 'is away' for e in ergebnisse)} von {len(ergebnisse)} hängen geblieben, "
              f"{sum(e['vermutet'] for e in ergebnisse)}-mal einen Tisch vermutet, längstens {max(e['dauer'] for e in ergebnisse):.0f} s")
    print(f'{time.time() - t0:.0f} s')
    if args.json:
        with open(args.json, 'w') as datei:
            json.dump(ergebnisse, datei, ensure_ascii=False)


if __name__ == '__main__':
    main()
