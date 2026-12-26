#!/usr/bin/python3.12
"""B14.3: Nachweis, woher die 110 °C des Entwurfs an RSH1 kommen. Ausschnitt um RSH1 mit 1-mm-Zellen, einmal mit der Zellbildung des
Entwurfs (Querleitwert je Zelle aus Reihen hintereinander, zwei halbe Zellen in Reihe, Lagenabstand 0,2025 mm, gleiche Wärme je berührter Zelle),
einmal mit Gewichtung nach Padfläche. Rand = Temperaturen des eigenen Modells (Fall 1)."""
from B14_puls import *
x0, y0, b = 14, 30, 40
def loese(gleich, d01):
    n = b; s = 4
    lok = Lokal(x0, y0, b, 1.0)
    I, J, g = [], [], []
    for l in LAGEN:
        f = FEIN[l][y0 * 4:y0 * 4 + n * s, x0 * 4:x0 * 4 + n * s]
        k = K_CU * T_CU[l] * f + 0.3 * 0.4e-3
        r = (1 / k).reshape(n, s, n, s)
        gx = (1 / r.sum(3)).sum(1); gy = (1 / r.sum(1)).sum(2)
        i = lok.id[l]; rei = lambda a, c: 2 * a * c / (a + c)
        I += [i[:, :-1].ravel(), i[:-1].ravel()]; J += [i[:, 1:].ravel(), i[1:].ravel()]; g += [rei(gx[:, :-1], gx[:, 1:]).ravel(), rei(gy[:-1], gy[1:]).ravel()]
    for (o, u), dd in zip((('F', 'I1'), ('I1', 'I2'), ('I2', 'B')), (d01, 1.125e-3, d01)):
        gv = np.full((n, n), 0.3e-6 / dd)
        for v in [(v['x'], v['y'], v['bohrung']) for v in G['vias']] + list({(p['x'], p['y'], p['bohrung'][0]) for p in G['pads'] if p['bohrung'][0] > 0 and p['art'] != 3}):
            jx, jy = int(v[0]) - x0, int(v[1]) - y0
            if 0 <= jx < n and 0 <= jy < n: gv[jy, jx] += K_CU * math.pi * (v[2] * 1e-3 - T_HUELSE) * T_HUELSE / dd
        I.append(lok.id[o].ravel()); J.append(lok.id[u].ravel()); g.append(gv.ravel())
    I, J, g = map(np.concatenate, (I, J, g))
    P = verlust(lok, 'BATT_FUSED_P', {'J1': [('huelse', 'J1', None)], 'R': [('F', pf('RSH1', ['1']))]}, {'J1': 50.0}, 'R')
    P += verlust(lok, 'BATT_SENSED_P', {'R': [('F', pf('RSH1', ['4']))], 'D1': [('F', pf('Q1', D))], 'D2': [('F', pf('Q2', D))], 'D3': [('F', pf('Q3', D))]}, {'R': 50.0, 'D1': -16.3, 'D2': -16.9}, 'D3')
    d = np.zeros(lok.N); np.add.at(d, I, g); np.add.at(d, J, g)
    ob = np.zeros(lok.N); ob[lok.id['F'].ravel()] = 5e-6; ob[lok.id['B'].ravel()] = 5e-6
    nn = np.arange(lok.N)
    K = sp.coo_matrix((np.concatenate([-g, -g, d + ob]), (np.concatenate([I, J, nn]), np.concatenate([J, I, nn]))), shape=(lok.N,) * 2).tocsr()
    T = lok.start(); fest = np.zeros(lok.N, bool)
    for l in LAGEN:
        i = lok.id[l]; fest[np.concatenate([i[0], i[-1], i[:, 0], i[:, -1]])] = True
    fr = ~fest; lu = spl.splu(K[fr][:, fr].tocsc()); Kr = K[fr][:, fest]
    for _ in range(5):
        Q = P * (1 + ALPHA * (T - 20)) + ob * 40
        for nr in ('1', '4'):
            f = pf('RSH1', [nr]); bb = f.bounds
            if gleich:
                z = [lok.id['F'][y - y0, x - x0] for y in range(int(bb[1]), int(math.ceil(bb[3]))) for x in range(int(bb[0]), int(math.ceil(bb[2])))]
                np.add.at(Q, np.array(z), 0.625 / len(z))
            else:
                kn, w = lok.zellen(f); np.add.at(Q, kn, 0.625 * w / w.sum())
        kn, w = lok.zellen(pf('Q2', ['13'])); 
        if len(kn): np.add.at(Q, kn, 0.56 * w / (10.8 * 7.26))
        T[fr] = lu.solve(Q[fr] - Kr @ T[fest])
    F = T[lok.id['F']]; j = np.unravel_index(F.argmax(), F.shape)
    print('%-38s höchste Zelle %.1f °C bei (%.1f|%.1f); Zeile y=50,5: %s' % ('gleiche Wärme je berührter Zelle' if gleich else 'nach Padfläche gewichtet', F.max(), x0 + j[1] + .5, y0 + j[0] + .5, ' '.join('%d:%.0f' % (x, F[50 - y0, x - x0]) for x in range(28, 43))))
loese(True, 0.2025e-3); loese(False, 0.15e-3)
