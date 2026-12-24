#!/usr/bin/python3.12
"""ZT8: Abstandsabfragen auf der eigenen Geometriebasis (kopie/ZT8/geo.pickle).
  ZT8_geo.py um C9.1 3        fremdes Kupfer um das blanke Pad C9.1 bis 3 mm: blank / lackiert, Rand zu Rand
  ZT8_geo.py paar NETZ1 NETZ2 kleinster Abstand je Lage mit Ort und Art
"""
import pickle, sys
from functools import lru_cache
from shapely.ops import unary_union, nearest_points
from shapely.strtree import STRtree
A = 'A/'
D = pickle.load(open(A + 'kopie/ZT8/geo.pickle', 'rb'))
T = D['teile']
MASKE = {l: unary_union([g for _, g in D['maske'][l]]) for l in ('F', 'B')}

@lru_cache(None)
def baum(lage):
    idx = [i for i, t in enumerate(T) if t[0] == lage]
    return idx, STRtree([T[i][4] for i in idx])

def blank(t):
    if t[0] not in ('F', 'B'):
        return None
    g = t[4].intersection(MASKE[t[0]])
    return None if g.is_empty or g.area < 1e-5 else g

def pad(ken, lage='F'):
    return [t for t in T if t[2] == 'pad' and t[3] == ken and t[0] == lage]

def um(ken, r, lage='F'):
    zeilen = []
    for t in pad(ken, lage):
        g = blank(t) or t[4]
        idx, b = baum(lage)
        for k in b.query(g.buffer(r)):
            o = T[idx[k]]
            if o[1] == t[1]:
                continue
            bl = blank(o)
            if bl is not None:
                d = g.distance(bl)
                if d <= r:
                    a, c = nearest_points(g, bl)
                    zeilen.append((round(d, 3), 'blank', o[1], o[3], round(c.x, 2), round(c.y, 2)))
            if o[2] != 'pad' or bl is None:
                d = g.distance(o[4])
                if d <= r:
                    a, c = nearest_points(g, o[4])
                    zeilen.append((round(d, 3), 'lack', o[1], o[2] + ' ' + o[3], round(c.x, 2), round(c.y, 2)))
    best = {}
    for z in sorted(zeilen):
        best.setdefault((z[1], z[2]), z)
    return sorted(best.values())

def paar(n1, n2):
    aus = []
    for l in ('F', 'In1', 'In2', 'B'):
        a = [t for t in T if t[0] == l and t[1] == n1]
        c = [t for t in T if t[0] == l and t[1] == n2]
        if not a or not c:
            continue
        bc = STRtree([t[4] for t in c])
        best = None
        for t in a:
            i = bc.nearest(t[4])
            d = t[4].distance(c[i][4])
            if best is None or d < best[0]:
                p, q = nearest_points(t[4], c[i][4])
                best = (d, l, t[2] + ' ' + t[3], c[i][2] + ' ' + c[i][3], round(p.x, 2), round(p.y, 2))
        aus.append(best)
        # blank gegen blank
        if l in ('F', 'B'):
            ab = [(t, blank(t)) for t in a]
            cb = [(t, blank(t)) for t in c]
            ab = [(t, g) for t, g in ab if g is not None]
            cb = [(t, g) for t, g in cb if g is not None]
            if ab and cb:
                bb = STRtree([g for _, g in cb])
                best = None
                for t, g in ab:
                    i = bb.nearest(g)
                    d = g.distance(cb[i][1])
                    if best is None or d < best[0]:
                        p, q = nearest_points(g, cb[i][1])
                        best = (d, l + ' blank/blank', t[3], cb[i][0][3], round(p.x, 2), round(p.y, 2))
                aus.append(best)
                # blank gegen irgendein Kupfer (Lack auf einer Seite)
                bb2 = STRtree([t[4] for t in c]); bb3 = STRtree([t[4] for t in a])
                b1 = min(((g.distance(c[bb2.nearest(g)][4]), l + ' blank %s/lack' % n1, t[3], c[bb2.nearest(g)][2] + ' ' + c[bb2.nearest(g)][3], round(nearest_points(g, c[bb2.nearest(g)][4])[0].x, 2), round(nearest_points(g, c[bb2.nearest(g)][4])[0].y, 2)) for t, g in ab))
                b2 = min(((g.distance(a[bb3.nearest(g)][4]), l + ' blank %s/lack' % n2, t[3], a[bb3.nearest(g)][2] + ' ' + a[bb3.nearest(g)][3], round(nearest_points(g, a[bb3.nearest(g)][4])[0].x, 2), round(nearest_points(g, a[bb3.nearest(g)][4])[0].y, 2)) for t, g in cb))
                aus += [b1, b2]
    return aus

if __name__ == '__main__':
    if sys.argv[1] == 'um':
        r = float(sys.argv[3])
        l = sys.argv[4] if len(sys.argv) > 4 else 'F'
        for ken in sys.argv[2].split(','):
            print('==', ken, [t[1] for t in pad(ken, l)][:1], 'Lage', l, 'Umkreis', r, 'mm')
            for z in um(ken, r, l):
                print('   %6.3f mm  %-5s %-28s %-44s (%.2f | %.2f)' % z)
    elif sys.argv[1] == 'paar':
        for i in range(2, len(sys.argv), 2):
            print('==', sys.argv[i], '|', sys.argv[i + 1])
            for z in paar(sys.argv[i], sys.argv[i + 1]):
                print('   %6.3f mm  %-34s %-46s %-46s (%.2f | %.2f)' % z)
