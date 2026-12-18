#!/usr/bin/env python3
"""Durchbiegung der A3-Platine unter einer Einzelkraft, mit vier und mit zehn Befestigungspunkten (A3-43).

Aufruf:  python3 a3_durchbiegung.py [<ausgabe.json>]

Modell wie in der Gegenprüfung vom 2026-11-16 (dort plate.py/plate2.py): dünne Platte 280 x 260 mm nach Kirchhoff,
rechteckige ACM-Elemente mit 12 Freiheitsgraden, Biegesteifigkeit D = 14 N·m (pessimistisch 7,7 N·m), Querkontraktion
0,15. Die Befestigungslöcher halten nur die Durchsenkung fest (keine Einspannung). Die Lochlage kommt aus
../mechanik/lochbild.csv. Gerechnet wird die Durchsenkung am Kraftangriffspunkt bei 10 N.
"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def basis(x, y):
    return np.array([1, x, y, x * x, x * y, y * y, x**3, x * x * y, x * y * y, y**3, x**3 * y, x * y**3])


def dbx(x, y):
    return np.array([0, 1, 0, 2 * x, y, 0, 3 * x * x, 2 * x * y, y * y, 0, 3 * x * x * y, y**3])


def dby(x, y):
    return np.array([0, 0, 1, 0, x, 2 * y, 0, x * x, 2 * x * y, 3 * y * y, x**3, 3 * x * y * y])


def dxx(x, y):
    return np.array([0, 0, 0, 2, 0, 0, 6 * x, 2 * y, 0, 0, 6 * x * y, 0])


def dyy(x, y):
    return np.array([0, 0, 0, 0, 0, 2, 0, 0, 2 * x, 6 * y, 0, 6 * x * y])


def dxy(x, y):
    return np.array([0, 0, 0, 0, 1, 0, 0, 2 * x, 2 * y, 0, 3 * x * x, 3 * y * y])


def elem(a, b, D, nu):
    nodes = [(0, 0), (a, 0), (a, b), (0, b)]
    C = np.zeros((12, 12))
    for i, (x, y) in enumerate(nodes):
        C[3 * i], C[3 * i + 1], C[3 * i + 2] = basis(x, y), dbx(x, y), dby(x, y)
    Ci = np.linalg.inv(C)
    Dm = D * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    gp, gw = np.polynomial.legendre.leggauss(4)
    K = np.zeros((12, 12))
    for xi, wx in zip(gp, gw):
        for eta, wy in zip(gp, gw):
            x, y, w = (xi + 1) * a / 2, (eta + 1) * b / 2, wx * wy * a * b / 4
            Bm = np.vstack([dxx(x, y), dyy(x, y), 2 * dxy(x, y)]) @ Ci
            K += w * Bm.T @ Dm @ Bm
    return K


def nachgiebigkeit(punkte, lager, D=14.0, nu=0.15, kraft=10.0):
    xs = sorted(set(list(np.arange(0, 281, 10.0)) + [p[0] for p in lager] + [p[0] for p in punkte.values()]))
    ys = sorted(set(list(np.arange(0, 261, 10.0)) + [p[1] for p in lager] + [p[1] for p in punkte.values()]))
    xs, ys = np.array(xs) / 1000, np.array(ys) / 1000
    nx, ny = len(xs), len(ys)
    nid = lambda i, j: j * nx + i                                      # noqa: E731
    ndof = 3 * nx * ny
    K = np.zeros((ndof, ndof))
    cache = {}
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b = round(xs[i + 1] - xs[i], 6), round(ys[j + 1] - ys[j], 6)
            if (a, b) not in cache:
                cache[(a, b)] = elem(a, b, D, nu)
            n = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            dofs = sum([[3 * k, 3 * k + 1, 3 * k + 2] for k in n], [])
            K[np.ix_(dofs, dofs)] += cache[(a, b)]
    knoten = lambda x, y: nid(int(np.argmin(abs(xs - x / 1000))), int(np.argmin(abs(ys - y / 1000))))   # noqa: E731
    fest = [3 * knoten(x, y) for x, y in lager]
    frei = np.setdiff1d(np.arange(ndof), fest)
    Kf = K[np.ix_(frei, frei)]
    F = np.zeros((ndof, len(punkte)))
    ks = []
    for n, (x, y) in enumerate(punkte.values()):
        k = 3 * knoten(x, y)
        ks.append(k)
        F[k, n] = kraft
    U = np.zeros((ndof, len(punkte)))
    U[frei] = np.linalg.solve(Kf, F[frei])
    return {name: round(float(U[k, n]) * 1000, 3) for n, (name, k) in enumerate(zip(punkte, ks))}


def main():
    loecher = [(float(r['x_von_links_mm']), float(r['y_von_oben_mm']))
               for r in csv.DictReader(open(os.path.join(HERE, '..', 'mechanik', 'lochbild.csv'), encoding='utf-8'))]
    vier = loecher[:4]
    punkte = {'J1': (20, 50), 'J2': (20, 112), 'J3': (222, 18), 'J5': (252, 18), 'J4': (263, 50), 'J6': (263, 82),
              'Mitte': (140, 130), 'C312': (255, 178), 'C313': (255, 195), 'C3': (48, 151), 'C10': (138, 151)}
    erg = {'kraft_n': 10.0, 'loecher_mm': loecher, 'punkte_mm': punkte, 'durchsenkung_mm': {}}
    for name, lager in (('4 Löcher (H1–H4)', vier), ('10 Löcher (H1–H10)', loecher)):
        for D in (14.0, 7.7):
            erg['durchsenkung_mm'][f'{name}, D = {D} N·m'] = nachgiebigkeit(punkte, lager, D)
    print('Durchsenkung in mm bei 10 N am jeweiligen Punkt')
    print(f'{"":32s}' + ''.join(f'{p:>7s}' for p in punkte))
    for k, v in erg['durchsenkung_mm'].items():
        print(f'{k:32s}' + ''.join(f'{v[p]:7.2f}' for p in punkte))
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'w', encoding='utf-8') as fh:
            json.dump(erg, fh, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
