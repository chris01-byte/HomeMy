"""Wie falsch liegt, was sich der L2 gemerkt hat? Aufgezeichnete Fahrten durch fremde Wohnungen, mit Rädern, Kreisel und kleinem LiDAR.

Der Filter merkt sich, was er gesehen hat, dort, wo die Odometrie den Roboter vermutet. An einer Türschwelle dreht es ihn um bis zu 40 Grad,
und die Räder merken es nicht. homemy_l2/footing.py legt deshalb jedes Bild des kleinen LiDAR auf ein früheres. Hier fährt es die wahren
Spuren und Radwinkel aus der Gegenprobe ab, die Bilder sind aus den Wohnungen gerechnet (tools/fahrsimulation/gegenprobe/satz_a).

Gemessen wird bei jeder Sekunde Fahrt, um wie viel ein Punkt neben einem Arm daneben liegt, den der Roboter vor 5, 15, und 30 s gesehen hat.

Aufnahmen holen: gh api repos/<Besitzer>/<Repository>/actions/jobs/<Nummer>/logs | python3 tools/fahrsimulation/aufnahme.py lesen <Ordner>
Aufruf: python lagefehler.py <Ordner> [--fahrten 12]
"""
import argparse
import base64
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from wegfahren import waende, wohnung
from homemy_l2.drive import BEAMS, SCAN_TIME, SCANNER, Scanner
from homemy_l2.footing import Footing
from homemy_l2.scan import Scan
from homemy_l2.zones import AXLE

RAD, SPUR = 0.0762, 0.3994                      # m, Halbmesser und Abstand der Räder (homemy_drivebase.yaml)
PAUSE = 4                                       # Zeilen der Spur zwischen zwei Bildern: 0,2 s, halb so viele wie am Roboter
NEBEN_DEN_ARMEN = (-0.05, 0.33), (-0.05, -0.33), (0.3, 0.33), (0.3, -0.33)
VORHER = 5, 15, 30                              # s


def spur(datei):
    """Wahre Lage und Radwinkel, 20-mal je Sekunde"""
    aufnahme = json.loads(datei.read_text(encoding='utf-8'))
    s = {name: np.frombuffer(base64.b64decode(aufnahme['spur'][name]), '<f4').astype(float) for name in ('x', 'y', 'yaw', 'radL', 'radR')}
    return s | dict(yaw=np.unwrap(s['yaw']), takt=aufnahme['takt'])


def odometrie(s, kreisel=False):
    """(x, y, Winkel) nach den Rädern, mit kreisel die Drehung wie am Kreisel gemessen"""
    links, rechts = np.diff(s['radL']) * RAD, np.diff(s['radR']) * RAD
    weg, dreht = (links + rechts) / 2, np.diff(s['yaw']) if kreisel else (rechts - links) / SPUR
    winkel = s['yaw'][0] + np.concatenate([[0], np.cumsum(dreht)])
    mitte = winkel[:-1] + dreht / 2
    x, y = (np.concatenate([[0], np.cumsum(weg * f(mitte))]) for f in (np.cos, np.sin))
    return np.array([x - AXLE * np.cos(winkel), y - AXLE * np.sin(winkel), winkel])


def daneben(s, geglaubt, sekunden):
    """m, um die ein Punkt neben einem Arm falsch liegt, für jede Sekunde Fahrt; höchstens 1 m weit gefahren seitdem"""
    vor = round(sekunden / s['takt'])
    jetzt = np.arange(vor, len(s['x']), round(1 / s['takt']))

    def gesehen_von_jetzt(x, y, winkel):
        dx, dy, c, n = x[jetzt - vor] - x[jetzt], y[jetzt - vor] - y[jetzt], np.cos(winkel[jetzt]), np.sin(winkel[jetzt])
        return c * dx + n * dy, c * dy - n * dx, winkel[jetzt - vor] - winkel[jetzt]

    (ax, ay, aw), (bx, by, bw), falsch = gesehen_von_jetzt(s['x'], s['y'], s['yaw']), gesehen_von_jetzt(*geglaubt), np.zeros(len(jetzt))
    for x, y in NEBEN_DEN_ARMEN:
        damals_x, damals_y = np.cos(aw) * (x - ax) + np.sin(aw) * (y - ay), np.cos(aw) * (y - ay) - np.sin(aw) * (x - ax)
        falsch = np.maximum(falsch, np.hypot(bx + np.cos(bw) * damals_x - np.sin(bw) * damals_y - x,
                                             by + np.sin(bw) * damals_x + np.cos(bw) * damals_y - y))
    bewegt = np.hypot(np.gradient(s['x']), np.gradient(s['y'])) + 0.3 * np.abs(np.gradient(s['yaw']))
    faehrt = np.convolve(bewegt, np.ones(20), 'same')[jetzt] > 0.01
    return falsch[(np.hypot(ax, ay) < 1.0) & faehrt]


def kaesten(name):
    """(x0, x1, y0, y1) von allem, was der kleine LiDAR auf seiner Höhe trifft"""
    w = wohnung(name)
    alle = [k for ding in w['bodies'] for k in ding['boxes']] + [(p[0], q[0], p[1], q[1], p[2], q[2]) for p, q in waende(w)]
    return np.array([k[:4] for k in alle if k[4] < SCANNER[2] < k[5]], np.float32)


def bild(waagrecht, lage, tempo, rng, vorlage):
    """Was der Scanner in der Umdrehung misst, die hier endet, wie das echte Gerät. tempo: m/s und rad/s"""
    x, y, winkel = lage
    wann = (np.arange(BEAMS) / BEAMS - 1.0) * SCAN_TIME
    dreht, vor = winkel + tempo[1] * wann, SCANNER[0] + tempo[0] * wann
    ox, oy = (x + vor * np.cos(dreht)).astype(np.float32), (y + vor * np.sin(dreht)).astype(np.float32)
    nah = waagrecht[(waagrecht[:, 0] < x + 7) & (waagrecht[:, 1] > x - 7) & (waagrecht[:, 2] < y + 7) & (waagrecht[:, 3] > y - 7)]
    with np.errstate(divide='ignore', invalid='ignore'):
        rx, ry = (1 / f(vorlage.angles + dreht).astype(np.float32) for f in (np.cos, np.sin))
        a, b, c, d = ((nah[:, i, None] - o) * r for i, o, r in ((0, ox, rx), (1, ox, rx), (2, oy, ry), (3, oy, ry)))
        von, bis = np.maximum(np.minimum(a, b), np.minimum(c, d)), np.minimum(np.maximum(a, b), np.maximum(c, d))
        weit = np.where((bis >= von) & (von > 0), von, np.inf).min(axis=0, initial=np.inf) + rng.normal(0, vorlage.noise, BEAMS)
    return np.where(vorlage.blind, np.nan, weit)


def fahrt(datei):
    s, vorlage, rng, footing = spur(datei), Scanner(), np.random.default_rng(0), Footing()
    raeder, waagrecht, takt = odometrie(s), kaesten('_'.join(datei.stem.split('_')[:2])), s['takt']
    v, w = np.hypot(np.gradient(s['x']), np.gradient(s['y'])) / takt, np.gradient(s['yaw']) / takt
    neben, dauer, geglaubt = np.zeros((3, len(s['x']))), [], raeder.copy()
    for i in range(0, len(s['x']), PAUSE):
        scan = Scan(i * takt, bild(waagrecht, (s['x'][i], s['y'][i], s['yaw'][i]), (v[i], w[i]), rng, vorlage), vorlage.angles[0],
                    vorlage.angles[1] - vorlage.angles[0], SCANNER)
        beginn = time.perf_counter()
        footing.update(scan, tuple(raeder[:, i]))
        dauer.append(time.perf_counter() - beginn)
        neben[:, i:i + PAUSE] = np.array(footing.off)[:, None]
    c, n = np.cos(neben[2]), np.sin(neben[2])
    geglaubt = neben + [c * raeder[0] - n * raeder[1], n * raeder[0] + c * raeder[1], raeder[2]]
    wege = {'nur Räder': raeder, 'mit Kreisel': odometrie(s, True), 'mit kleinem LiDAR': geglaubt}
    return {(name, t): daneben(s, weg, t) for name, weg in wege.items() for t in VORHER}, float(np.median(dauer)), len(s['x']) * takt, float((v * takt).sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('ordner', type=Path)
    parser.add_argument('--fahrten', type=int, default=0, help='so viele der Aufnahmen, gleichmäßig verteilt; 0: alle')
    wahl = parser.parse_args()
    dateien = sorted(wahl.ordner.glob('w*_*_*.json'))
    if wahl.fahrten:
        dateien = [dateien[i] for i in np.linspace(0, len(dateien) - 1, min(wahl.fahrten, len(dateien))).astype(int)]
    with Pool() as pool:
        ergebnisse = pool.map(fahrt, dateien, chunksize=1)
    print(f'{len(dateien)} Fahrten, {sum(e[2] for e in ergebnisse) / 3600:.1f} h, {sum(e[3] for e in ergebnisse):.0f} m; '
          f'{1000 * np.median([e[1] for e in ergebnisse]):.1f} ms je Bild\n')
    print('| Odometrie | gesehen vor | Mitte | 99 von 100 | am meisten | über 3 cm |\n| --- | --- | --- | --- | --- | --- |')
    for name, t in ergebnisse[0][0]:
        cm = 100 * np.concatenate([e[0][name, t] for e in ergebnisse])
        print(f'| {name} | {t} s | {np.median(cm):.1f} cm | {np.percentile(cm, 99):.1f} cm | {cm.max():.0f} cm | {100 * (cm > 3).mean():.2f} % |')


if __name__ == '__main__':
    main()
