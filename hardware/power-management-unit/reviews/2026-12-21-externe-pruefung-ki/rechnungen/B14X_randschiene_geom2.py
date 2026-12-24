#!/usr/bin/env python3.12
"""B14X: Übergang Hauptfläche -> Randschiene, freier Streifen x=271,6..274,95, Vias und Löcher dort."""
import numpy as np, csv, glob
import B14X_kern as K
px = K.pixel()
n = K.NR['MOTION_BUS_P']
for l in ('F', 'B', 'I2'):
    print('Lage', l, 'senkrechte Schnitte (Kupferhöhe MOTION_BUS_P, y 5..40):')
    for x in (255, 258, 260, 261.5, 262.5, 265, 268, 271, 273, 274.5, 276, 277.5):
        v = px[l][int(5 / .05):int(40 / .05), int(x / .05)] == n
        d = np.diff(np.concatenate([[0], v.astype(int), [0]])); a = np.nonzero(d == 1)[0]; b = np.nonzero(d == -1)[0]
        print('   x=%.1f: %s' % (x, '; '.join('%.2f–%.2f (%.2f mm)' % (5 + i * .05, 5 + j * .05, (j - i) * .05) for i, j in zip(a, b))))
for l in K.LAGEN:
    f = px[l][int(31 / .05):int(154 / .05), int(271.6 / .05):int(274.9 / .05)]
    print('Kupfer im Streifen x 271,6..274,9, y 31..154, Lage %s: Netze %s' % (l, {K.NETZ[int(a)]: round(float((f == a).mean()), 3) for a in np.unique(f) if a}))
print('Vias dort:', [(v['x'], v['y'], v['netz']) for v in K.G['vias'] if 270.5 < v['x'] < 279 and 20 < v['y'] < 170][:40])
print('Pads dort:', [(p['ref'], p['pin'], p['netz'], p['x'], p['y']) for p in K.G['pads'] if 271 < p['x'] < 280 and 20 < p['y'] < 170])
