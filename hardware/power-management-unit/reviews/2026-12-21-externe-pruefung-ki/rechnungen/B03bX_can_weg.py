#!/usr/bin/env python3
"""Gegenprüfung B03B-04: Weg CAN_H/CAN_L von J16 zu D40 auf der Platine (Länge, Breite) und Durchbrennzeit der Bahn gegen die der Ader.
Bahnen aus modell/platine_bahnen.json (70 µm fertig außen, 35 µm innen). Adiabatisch (Onderdonk), also untere Grenze der Zeit."""
import json, math, heapq
from collections import defaultdict
from pathlib import Path
A = Path(__file__).resolve().parent.parent
T = json.loads((A/'modell/platine_bahnen.json').read_text()); V = json.loads((A/'modell/platine_vias.json').read_text()); P = json.loads((A/'modell/platine_bauteile.json').read_text())
print('Felder', list(T[0].keys()))
def pad(ref, nr):
    for p in P[ref]['pads']:
        if p['nr'] == nr: return p
def weg(netz, a, b):
    g = defaultdict(list); knoten = set()
    for t in T:
        if t['netz'] != netz: continue
        x1,y1,x2,y2 = (t[k] for k in ('x1','y1','x2','y2')) if 'x1' in t else (*t['start'], *t['ende'])
        u = (round(x1,2), round(y1,2), t['lage']); v = (round(x2,2), round(y2,2), t['lage'])
        g[u].append((v, t['laenge'], t['breite'], t['lage'])); g[v].append((u, t['laenge'], t['breite'], t['lage'])); knoten |= {u, v}
    for w in V:
        if w['netz'] != netz: continue
        n = [k for k in knoten if math.hypot(k[0]-w['x'], k[1]-w['y']) < 0.31]
        for i in n:
            for j in n:
                if i != j: g[i].append((j, 0.0, 9.9, 'Via'))
    def nahe(p):
        return [k for k in knoten if k[2]=='F.Cu' and abs(k[0]-p['x']) <= p['dx']/2+0.05 and abs(k[1]-p['y']) <= p['dy']/2+0.05]
    # alle Knoten im selben Pad verbinden (nur Start/Ziel und U13/J17)
    for r, n in (('J16','1'),('J16','2'),('J17','1'),('J17','2'),('D40','1'),('D40','2'),('U13','6'),('U13','7'),('R243','1'),('R244','2')):
        k = nahe(pad(r,n))
        for i in k:
            for j in k:
                if i != j: g[i].append((j, 0.0, 9.9, 'Pad'))
    q = [(0.0, k, []) for k in nahe(a)]; ziel = set(nahe(b)); seen = set()
    heapq.heapify(q)
    while q:
        d, k, w = heapq.heappop(q)
        if k in seen: continue
        seen.add(k)
        if k in ziel: return d, w
        for v, l, br, la in g[k]:
            if v not in seen: heapq.heappush(q, (d+l, v, w+[(la, br, l)]))
    return None, None
for netz, p1, p2 in (('CAN_H','1','1'),('CAN_L','2','2')):
    for von, nach in ((('J16',p1),('D40',p2)), (('J17',p1),('D40',p2)), (('U13','7' if netz=='CAN_H' else '6'),('D40',p2)), (('J16',p1),('U13','7' if netz=='CAN_H' else '6')), (('J17',p1),('U13','7' if netz=='CAN_H' else '6'))):
        d, w = weg(netz, pad(*von), pad(*nach))
        br = sorted({(x[0], x[1]) for x in w if x[1] < 9}) if w else None
        print(netz, von, '->', nach, 'Länge %.1f mm' % d if d is not None else 'kein Weg', br)
k2 = lambda t1, t0: 226**2*math.log((234.5+t1)/(234.5+t0))
S = 0.2*0.07; Sd = 0.128
print('Bahn 0,2 x 0,07 mm: I²t bis Schmelzen ab 40 °C = %.1f A²s; Ader AWG 26 bis 160 °C = %.0f A²s, bis Schmelzen %.0f A²s' % (S*S*k2(1083,40), Sd*Sd*k2(160,40), Sd*Sd*k2(1083,40)))
for I in (7.2, 14.4, 23.5, 27.9, 87, 260): print('   %.1f A: Bahn schmilzt adiabatisch nach %.1f ms, Ader 160 °C nach %.0f ms' % (I, S*S*k2(1083,40)/I**2*1e3, Sd*Sd*k2(160,40)/I**2*1e3))
print('Leistung in D40 bei 30 V: %.0f..%.0f W; Datenblatt: 210 W Spitze bei 8/20 µs' % (30*14.4, 30*27.9))
