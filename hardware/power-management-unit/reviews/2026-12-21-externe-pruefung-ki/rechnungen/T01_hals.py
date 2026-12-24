#!/usr/bin/python3.12
"""T01 Schritt 8: genaue Engstelle (euklidisch) zwischen zwei Anschlussmengen auf einer Lage.

Der Gitterschnitt in T01_netzwerk misst schraege Schnitte zu gross (Manhattan-Metrik, bis Faktor 1,41). Hier: groesste Breite w, bei der
die um w/2 verkleinerte Kupferflaeche (Vereinigung aus Fuellung, Bahnen, Pads derselben Lage) die Anschluesse noch verbindet (Halbierung).
"""
import pickle
import sys

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

import T01_graph as G

g = pickle.load(open(G.GEO, 'rb'))
DK = [0.070, 0.035, 0.035, 0.070]


def lage(netz, l, wmin=0.0):
    p = [z['poly'] for z in g['zonen'] if z['netz'] == netz and z['lage'] == l]
    p += [q['lagen'][l] for q in g['pads'] if q['netz'] == netz and l in q['lagen'] and q['zonconn'] != 1]
    for t in g['tracks']:
        if t['netz'] == netz and t['lage'] == l and t['w'] >= wmin:
            p.append(LineString([t['a'], t['b']]).buffer(t['w'] / 2, 24) if t['a'] != t['b'] else Point(t['a']).buffer(t['w'] / 2, 24))
    for f in g['fpkupfer']:
        pass
    return unary_union([x.buffer(0.002) for x in p])


def pads(netz, namen, l):
    s = set(namen)
    return [q['lagen'][l] for q in g['pads'] if q['netz'] == netz and l in q['lagen'] and '%s.%s' % (q['ref'], q['nr']) in s]


def vias(netz, box=None):
    return [Point(v['pos']) for v in g['vias'] if v['netz'] == netz and v['bohrung'] > 0.35]


def verbunden(U, A, B, w):
    E = U.buffer(-w / 2, 24)
    for c in G.teile(E):
        d = c.buffer(w / 2 + 0.01, 24)
        if any(d.intersects(a) for a in A) and any(d.intersects(b) for b in B):
            return True
    return False


def hals(U, A, B, wmax=40.0):
    lo, hi = 0.0, wmax
    if not verbunden(U, A, B, 0.02):
        return None
    while hi - lo > 0.01:
        m = (lo + hi) / 2
        if verbunden(U, A, B, m):
            lo = m
        else:
            hi = m
    return lo


def ort(U, A, B, w):
    """ungefaehrer Ort: Differenz der Oeffnungen knapp unter und ueber w"""
    a = U.buffer(-(w * 0.995) / 2, 24)
    b = U.buffer(-(w + 0.02) / 2, 24)
    r = a.difference(b.buffer(0.05))
    best = None
    for c in G.teile(r):
        z = c.centroid
        # trennt das Stueck die beiden Mengen?
        if best is None or c.area > best[0]:
            best = (c.area, z.x, z.y)
    return best and (round(best[1], 1), round(best[2], 1))


if __name__ == '__main__':
    p = lambda r, a, b: ['%s.%d' % (r, i) for i in range(a, b + 1)]
    F = [('BATT_FUSED_P', 0, ['D1.1'], p('J1', 1, 8)), ('BATT_FUSED_P', 0, ['RSH1.1'], p('J1', 1, 8)), ('SYS_BUS_P', 0, ['D2.1'], p('Q6', 7, 13)), ('SYS_BUS_P', 0, ['D404.1'], p('Q6', 7, 13)),
         ('SYS_BUS_P', 0, ['C408.1'], ['RSH2.1']), ('SYS_BUS_P', 0, ['C409.1'], p('Q6', 7, 13)), ('SYS_BUS_P', 0, ['C410.1'], p('Q6', 7, 13)), ('SYS_BUS_P', 0, ['U3.1'], p('Q6', 7, 13)), ('SYS_BUS_P', 0, ['U4.1'], p('Q6', 7, 13)),
         ('MOTION_BUS_P', 0, ['J7.1'], p('J5', 1, 8)), ('MOTION_BUS_P', 3, ['J7.1'], p('J5', 1, 8)), ('MOTION_BUS_P', 0, ['J8.1'], p('J5', 1, 8)), ('MOTION_BUS_P', 3, ['J8.1'], p('J5', 1, 8)), ('MOTION_BUS_P', 0, ['J12.1'], ['J8.1']),
         ('MOTION_BUS_P', 3, ['J12.1'], ['J8.1']), ('MOTION_BUS_P', 0, ['C312.1'], ['J12.1']), ('MOTION_BUS_P', 0, ['C313.1'], ['J12.1']), ('MOTION_BUS_P', 0, ['D60.1'], ['J12.1']), ('MOTION_BUS_P', 2, ['D63.1'], ['C313.1']),
         ('CHOP_DRAIN', 0, ['J12.2'], ['Q40.3']), ('CHOP_DRAIN', 0, ['D61.1'], ['Q40.3']), ('CHOPPER_N', 3, ['C312.2'], ['NT7.1']), ('CHOPPER_N', 3, ['C313.2'], ['NT7.1']),
         ('DRIVE_N', 0, ['J7.2'], ['NT3.1']), ('LIFT_N', 1, ['J8.2'], ['NT4.1']), ('LIFT_N', 2, ['J8.2'], ['NT4.1']), ('PC_N', 3, ['J9.2'], ['NT5.1']), ('LOGIC_BUCK_N', 2, ['J10.2'], ['NT6.1']),
         ('ARM_L_N', 0, p('J4', 1, 8), ['NT1.1']), ('ARM_L_N', 3, p('J4', 1, 8), ['NT1.1']), ('ARM_R_N', 0, p('J6', 1, 8), ['NT2.1']), ('ARM_R_N', 3, p('J6', 1, 8), ['NT2.1']),
         ('LOGIC_5V_N', 3, ['J18.3'], ['J11.2']), ('LOGIC_5V_N', 3, ['C246.2'], ['J18.3']), ('BATT_N', 0, ['NT1.2'], p('J2', 1, 8)), ('BATT_N', 3, ['NT1.2'], p('J2', 1, 8)), ('BATT_N', 0, ['NT9.2'], p('J2', 1, 8)),
         ('BATT_SENSED_P', 0, ['RSH1.4'], p('Q1', 7, 13)), ('BATT_SENSED_P', 0, ['RSH1.4'], p('Q3', 7, 13)), ('MOTION_SENSED_P', 0, ['RSH2.4'], p('Q7', 7, 13)), ('SYS_BUS_P', 0, ['RSH2.1'], p('Q5', 7, 13)),
         ('MOTION_BUS_P', 0, p('J3', 1, 8), p('Q9', 7, 13)), ('MOTION_BUS_P', 0, p('J5', 1, 8), p('Q9', 7, 13))]
    for n, l, a, b in F:
        U = lage(n, l, 0.5)
        A, B = pads(n, a, l), pads(n, b, l)
        if n in ('CHOPPER_N', 'LIFT_N', 'DRIVE_N', 'PC_N', 'LOGIC_BUCK_N', 'LOGIC_5V_N', 'CHOP_DRAIN', 'MOTION_BUS_P'):
            # Pads mit Waermestegen: die Stege gehoeren zur Fuellung, das Pad wird um den Spalt erweitert
            A = [x.buffer(0.45) for x in A]
            B = [x.buffer(0.45) for x in B]
        w = hals(U, A, B)
        if w is None:
            print('%-15s %-7s %-10s -> %-8s nicht auf dieser Lage verbunden' % (n, G.LN[l], a[0], b[0]))
            continue
        q = w * DK[l]
        print('%-15s %-7s %-10s -> %-8s Engstelle %6.2f mm  = %.4f mm2  Schmelzen %8.0f A2s  260 C %7.0f A2s  bei %s' % (n, G.LN[l], a[0], b[0], w, q, 82980 * q * q, 32930 * q * q, ort(U, A, B, w)), flush=True)
