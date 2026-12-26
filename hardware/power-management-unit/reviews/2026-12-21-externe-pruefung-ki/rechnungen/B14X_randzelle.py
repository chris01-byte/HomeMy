#!/usr/bin/env python3.12
"""B14X: Nachbildung der Zellverteilung des Entwurfs an RSH1.4 (gleiche Wärme je berührter 1-mm-Zelle, ohne Ausgleich durch die Klemme) im eigenen Modell."""
import numpy as np
import B14X_kern as K, B14X_waerme as X
w = X.modell(1.0); q50 = w.feld(X.karten(), 0.25); w.rand(5, 5)
def zellen(ref, pin):
    for p in K.G['pads']:
        if p['ref'] == ref and p['pin'] == pin:
            x0, y0, x1, y1 = p['bx']
            return [(ix, iy, max(0, min(x1, ix + 1) - max(x0, ix)) * max(0, min(y1, iy + 1) - max(y0, iy))) for iy in range(int(y0), int(y1) + 1) for ix in range(int(x0), int(x1) + 1)]
b = X.lasten(50, 'max')
for art in ('gleich je berührter Zelle', 'nach Padfläche'):
    q = q50.copy(); T = None
    bb = {k: v for k, v in b.items() if not k.startswith('RSH')}
    for r in ('RSH1', 'RSH2'):
        for pin in ('1', '4'):
            z = [c for c in zellen(r, pin) if c[2] > 0]
            s = sum(c[2] for c in z)
            for ix, iy, f in z:
                P = .625 / len(z) if art.startswith('gleich') else .625 * f / s
                q[iy * w.nx + ix] += P / 1.25          # Näherung: der Kupferfaktor (1+alpha dT) wirkt auf q mit; bei rund 90 °C etwa 1,25
    # Shuntknoten ohne eigene Leitung: Kopplung Klemme-Pad herausnehmen
    if T is None:
        import scipy.sparse as sp
        L0 = w.L
        kn = [w.bauteil[r + s_] for r in ('RSH1', 'RSH2') for s_ in ('.1', '.4')]
        C = L0.tocoo(); m = ~(np.isin(C.row, kn) | np.isin(C.col, kn))
        M = sp.coo_matrix((C.data[m], (C.row[m], C.col[m])), shape=L0.shape).tocsr()
        d = np.asarray(M.sum(axis=1)).ravel()
        w.L = (M - sp.diags(d) + sp.diags(np.isin(np.arange(w.N), kn) * 1.0)).tocsr()
    w.stationaer(q, bb, 40.0, tol=1e-6)
    F = w.lage('F')
    print(art, ': Zellen y=48..53 an RSH1.4, x=36,5 / 37,5 / 38,5 / 39,5 / 40,5')
    for iy in range(48, 54): print('   y=%.1f: ' % (iy + .5), ' '.join('%6.1f' % F[iy, ix] for ix in range(36, 41)))
    i = int(F.argmax()); print('   höchste F-Zelle %.1f °C bei (%.1f|%.1f)' % (F.max(), i % w.nx + .5, i // w.nx + .5))
    w.L = L0
