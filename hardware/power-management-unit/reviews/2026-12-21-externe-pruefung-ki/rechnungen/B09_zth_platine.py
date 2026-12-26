#!/usr/bin/env python3
"""B09: zeitabhängiger Wärmewiderstand des freiliegenden Pads von U3 auf der Platine (Ausschnitt 50 x 50 mm, Gitter 0,5 mm).
Gleiches Modell wie B09_waerme_efuse.py (dessen Kupferkarten werden wiederverwendet), zusätzlich Wärmekapazitäten
(Kupfer 3,45e6, FR-4 2,2e6 J/(m3 K)); implizite Zeitschritte. Ausgabe: Zth des Pads für 1 Via (gezeichnet) und 9 Vias (Vergleich)."""
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu

src = open('A/rechnungen/B09_waerme_efuse.py', encoding='utf-8').read().split("\nfor ref, cx, cy in")[0]
src = src.replace('H = 0.35', 'H = 0.5').replace('HALB = 35.0', 'HALB = 25.0')
ns = {}
exec(compile(src, 'modell', 'exec'), ns)
H, TCU, TD, KCU, KFR_Z, KFR_XY = (ns[k] for k in ('H', 'TCU', 'TD', 'KCU', 'KFR_Z', 'KFR_XY'))
HALB = ns['HALB']


def matrix(cx, cy, n, karte, vias, h_luft):
    N = 4 * n * n
    idx = lambda l, i, j: l * n * n + i * n + j
    r, c, v, diag = [], [], [], np.zeros(N)

    def kante(a, b, g):
        a, b, g = np.ravel(a), np.ravel(b), np.ravel(g)
        r.extend([a, b]); c.extend([b, a]); v.extend([-g, -g])
        np.add.at(diag, a, g); np.add.at(diag, b, g)
    I, J = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    A = (H * 1e-3) ** 2
    cap = np.zeros(N)
    for l in range(4):
        td = (TD[l - 1] / 2 if l else 0) + (TD[l] / 2 if l < 3 else 0)
        f = np.where(karte[l], KCU * TCU[l], KFR_XY * TCU[l]) + KFR_XY * td
        kante(idx(l, I[:, :-1], J[:, :-1]), idx(l, I[:, 1:], J[:, 1:]), 2 / (1 / f[:, :-1] + 1 / f[:, 1:]))
        kante(idx(l, I[:-1, :], J[:-1, :]), idx(l, I[1:, :], J[1:, :]), 2 / (1 / f[:-1, :] + 1 / f[1:, :]))
        cap[idx(l, I, J).ravel()] = (A * (np.where(karte[l], 3.45e6, 2.2e6) * TCU[l] + 2.2e6 * td)).ravel()
    for l in range(3):
        kante(idx(l, I, J), idx(l + 1, I, J), np.full(n * n, KFR_Z * A / TD[l]))
    for x, y, d in vias:
        j, i = int((x - cx + HALB) / H), int((y - cy + HALB) / H)
        q = np.pi * d * 1e-3 * 25e-6
        for l in range(3):
            kante([idx(l, i, j)], [idx(l + 1, i, j)], [KCU * q / (TD[l] + (TCU[l] + TCU[l + 1]) / 2)])
    for l in (0, 3):
        np.add.at(diag, idx(l, I, J).ravel(), h_luft * A)
    m = (np.abs(-HALB + (J + .5) * H) <= 1.35) & (np.abs(-HALB + (I + .5) * H) <= 1.35)
    q = np.zeros(N); q[idx(0, I[m], J[m])] = 1.0 / m.sum()
    G = coo_matrix((np.concatenate(v + [diag]), (np.concatenate(r + [np.arange(N)]), np.concatenate(c + [np.arange(N)]))), shape=(N, N)).tocsc()
    return G, cap, q, idx(0, I[m], J[m])


def zth(G, cap, q, pad):
    T, t, aus = np.zeros(len(q)), 0.0, []
    for dt, ns_ in ((0.2e-3, 5), (1e-3, 9), (5e-3, 8), (25e-3, 10), (0.1, 7), (0.5, 8), (3, 10)):
        lu = splu(diags(cap / dt).tocsc() + G)
        for _ in range(ns_):
            T = lu.solve(cap / dt * T + q); t += dt
            aus.append((t, T[pad].mean()))
    return aus


if __name__ == '__main__':
    cx, cy = 40.0, 176.0
    n, karte, vias = ns['kupfer'](cx, cy)
    pad1 = [w for w in vias if abs(w[0] - cx) < 1.35 and abs(w[1] - cy) < 1.35]
    rest = [w for w in vias if w not in pad1]
    erg = {}
    for name, vv in (('1 Via (gezeichnet)', vias), ('9 Vias', rest + [(cx + a, cy + b, 0.3) for a in (-0.9, 0, 0.9) for b in (-0.9, 0, 0.9)])):
        erg[name] = zth(*matrix(cx, cy, n, karte, vv, 10.0))
    print('   t        Zth Pad 1 Via    9 Vias   [K/W]')
    for (t, a), (_, b) in zip(*erg.values()):
        print('%8.4f s  %10.2f  %10.2f' % (t, a, b))
