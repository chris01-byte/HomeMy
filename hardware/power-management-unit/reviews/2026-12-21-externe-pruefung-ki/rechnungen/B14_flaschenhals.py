#!/usr/bin/python3.12
"""B14: Flaschenhalsbreite je Lage: größte Breite w, bei der zwei Anschlüsse nach Abtragen von w/2 am Rand (Erosion)
auf dieser Lage noch zusammenhängen; dazu der Ort des Halses. Bohrungen sind abgezogen. Nur Geometrie, kein Feld."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from B14_kern import *
from B14_waerme import pad
from shapely.geometry import Point, box
from shapely.ops import unary_union, nearest_points
G = lade()
def stifte(ref, nr=None):
    return unary_union([p['form'].buffer(0.01) for p in G['pads'] if p['ref'] == ref and (nr is None or p['nr'] == nr) and p['nr'] != 'GRAFIK'])
def kupfer(net, l):
    g = G['cu'][l].get(net)
    if g is None: return None
    lo = [Point(v['x'], v['y']).buffer(v['bohrung'] / 2, 16) for v in G['vias'] if v['netz'] == net]
    return g.difference(unary_union(lo)) if lo else g
def verbunden(g, a, b, w):
    e = g.buffer(-w / 2, 8)
    ko = a.buffer(w / 2 + 0.05), b.buffer(w / 2 + 0.05)
    for p in getattr(e, 'geoms', [e]):
        if not p.is_empty and p.intersects(ko[0]) and p.intersects(ko[1]): return p
    return None
def hals(net, l, a, b, wmax=80):
    g = kupfer(net, l)
    if g is None: return None
    # Bohrungen in den Anschlusspads füllen
    g = unary_union([g, a.intersection(g.buffer(0.3)), b.intersection(g.buffer(0.3))])
    if not verbunden(g, a, b, 0.02): return 0.0, None
    lo, hi = 0.02, wmax
    while hi - lo > 0.02:
        m = (lo + hi) / 2
        if verbunden(g, a, b, m): lo = m
        else: hi = m
    # Ort: bei w=hi zerfällt das Kupfer in Teile A und B; nächster Punkt zwischen ihnen
    e = g.buffer(-hi / 2, 8); T = list(getattr(e, 'geoms', [e]))
    ta = [p for p in T if p.intersects(a.buffer(hi / 2 + 0.05))]; tb = [p for p in T if p.intersects(b.buffer(hi / 2 + 0.05))]
    ort = None
    if ta and tb:
        best = min(((p.distance(q), p, q) for p in ta for q in tb), key=lambda x: x[0])
        u, v = nearest_points(best[1], best[2]); ort = (round((u.x + v.x) / 2, 1), round((u.y + v.y) / 2, 1))
    return lo, ort
D = [str(i) for i in range(7, 14)]
PAARE = [
 ('BATT_FUSED_P', 'J1', stifte('J1'), 'RSH1.1', pad(G, 'RSH1', ['1'])),
 ('SYS_BUS_P', 'Q6', pad(G, 'Q6', D), 'U3.1', pad(G, 'U3', ['1', '2'])), ('SYS_BUS_P', 'Q6', pad(G, 'Q6', D), 'U4.1', pad(G, 'U4', ['1', '2'])),
 ('MOTION_BUS_P', 'Q9', pad(G, 'Q9', D), 'J3', stifte('J3')), ('MOTION_BUS_P', 'Q10', pad(G, 'Q10', D), 'J5', stifte('J5')),
 ('MOTION_BUS_P', 'J5', stifte('J5'), 'J7.1', stifte('J7', '1')), ('MOTION_BUS_P', 'J5', stifte('J5'), 'J8.1', stifte('J8', '1')), ('MOTION_BUS_P', 'J5', stifte('J5'), 'J12.1', stifte('J12', '1')),
 ('MOTION_BUS_P', 'J12.1', stifte('J12', '1'), 'C312.1', stifte('C312', '1')), ('MOTION_BUS_P', 'J12.1', stifte('J12', '1'), 'C313.1', stifte('C313', '1')), ('MOTION_BUS_P', 'J12.1', stifte('J12', '1'), 'D63.1', stifte('D63', '1')), ('MOTION_BUS_P', 'C313.1', stifte('C313', '1'), 'D63.1', stifte('D63', '1')),
 ('ARM_L_N', 'J4', stifte('J4'), 'NT1.1', pad(G, 'NT1', ['1'])), ('ARM_R_N', 'J6', stifte('J6'), 'NT2.1', pad(G, 'NT2', ['1'])),
 ('BATT_N', 'NT1.2', pad(G, 'NT1', ['2']), 'J2', stifte('J2')), ('BATT_N', 'NT2.2', pad(G, 'NT2', ['2']), 'J2', stifte('J2')),
 ('DRIVE_N', 'J7.2', stifte('J7', '2'), 'NT3.1', pad(G, 'NT3', ['1'])), ('LIFT_N', 'J8.2', stifte('J8', '2'), 'NT4.1', pad(G, 'NT4', ['1'])),
 ('CHOP_DRAIN', 'J12.2', stifte('J12', '2'), 'Q40.3', pad(G, 'Q40', ['3'])), ('CHOP_DRAIN', 'D63.2', stifte('D63', '2'), 'Q40.3', pad(G, 'Q40', ['3'])),
 ('CHOPPER_N', 'V(231.5|172)', Point(231.5, 172).buffer(0.4), 'NT7.1', pad(G, 'NT7', ['1'])), ('CHOPPER_N', 'V(231.5|172)', Point(231.5, 172).buffer(0.4), 'C312.2', stifte('C312', '2')), ('CHOPPER_N', 'C312.2', stifte('C312', '2'), 'NT7.1', pad(G, 'NT7', ['1'])),
 ('PC_BUCK_IN_P', 'V(43.2|173.8)', Point(43.2, 173.8).buffer(0.4), 'J9.1', stifte('J9', '1')), ('PC_N', 'J9.2', stifte('J9', '2'), 'NT5.1', pad(G, 'NT5', ['1'])),
 ('LOGIC_BUCK_IN_P', 'V(93.2|173.8)', Point(93.2, 173.8).buffer(0.4), 'J10.1', stifte('J10', '1')), ('LOGIC_BUCK_N', 'J10.2', stifte('J10', '2'), 'V(50|181)', Point(50, 180.8).buffer(0.6)), ('LOGIC_BUCK_N', 'V(50|181)', Point(50, 180.8).buffer(0.6), 'NT6.1', pad(G, 'NT6', ['1'])),
 ('V5V', 'J11.1', stifte('J11', '1'), 'J18.1', stifte('J18', '1')), ('V5V', 'J11.1', stifte('J11', '1'), 'V(84|206)', Point(84, 206).buffer(0.8)), ('V5V', 'V(92|206)', Point(92, 206).buffer(0.8), 'J18.1', stifte('J18', '1')), ('LOGIC_5V_N', 'J18.3', stifte('J18', '3'), 'J11.2', stifte('J11', '2')), ('LOGIC_5V_N', 'J11.2', stifte('J11', '2'), 'NT8.1', pad(G, 'NT8', ['1'])),
]
for net, na, a, nb, b in PAARE:
    z = []
    for l in LAGEN:
        r = hals(net, l, a, b)
        if r and r[0] > 0: z.append('%s %.2f mm bei %s' % (l, r[0], r[1]))
    print('%-16s %-14s -> %-8s %s' % (net, na, nb, ' | '.join(z) or 'auf keiner Lage allein durchgehend'))
