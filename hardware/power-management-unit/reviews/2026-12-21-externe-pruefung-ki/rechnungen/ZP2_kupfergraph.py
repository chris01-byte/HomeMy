#!/usr/bin/env python3
"""ZP2: eigener Kupfergraph aus der Platinendatei (pcbnew, gefuellte Flaechen). 
graph(netz) -> Knoten (Pads, Vias, Bahnen, Flaechenstuecke) und Beruehrungen je Lage.
einzelstellen(netz) -> jedes Via und jede Bahn einzeln entfernt; genannt werden die Pads, die den Anschluss an die groesste Restinsel verlieren.
weg(netz, a, b) -> kuerzester Weg (Bahnlaenge) zwischen zwei Pads mit Vias, ohne und mit Flaechen."""
import sys, json, math, heapq
from collections import defaultdict
import pcbnew
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
PCB = 'A/kopie/ZP2/HomeMy_PMU_RevA.kicad_pcb'
B = pcbnew.LoadBoard(PCB)
MM = 1e6
CU = [(pcbnew.F_Cu, 'F'), (pcbnew.In1_Cu, 'In1'), (pcbnew.In2_Cu, 'In2'), (pcbnew.B_Cu, 'B')]
def poly(sps):
    out = []
    for i in range(sps.OutlineCount()):
        o = sps.Outline(i); pts = [(o.CPoint(k).x/MM, o.CPoint(k).y/MM) for k in range(o.PointCount())]
        h = []
        for j in range(sps.HoleCount(i)):
            q = sps.Hole(i, j); h.append([(q.CPoint(k).x/MM, q.CPoint(k).y/MM) for k in range(q.PointCount())])
        if len(pts) > 2:
            p = Polygon(pts, h)
            if not p.is_valid: p = p.buffer(0)
            out.append(p)
    return out
def elemente(netz):
    E = []
    for t in B.GetTracks():
        if t.GetNetname() != netz: continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition(); d = t.GetWidth(pcbnew.F_Cu)/MM; b = t.GetDrillValue()/MM
            E.append(dict(art='via', x=p.x/MM, y=p.y/MM, d=d, b=b, geo={l: Point(p.x/MM, p.y/MM).buffer(d/2, 16) for _, l in CU}, name='Via(%.2f|%.2f)' % (p.x/MM, p.y/MM)))
        else:
            s, e = t.GetStart(), t.GetEnd(); w = t.GetWidth()/MM; l = dict((a, b) for a, b in CU)[t.GetLayer()]
            ls = LineString([(s.x/MM, s.y/MM), (e.x/MM, e.y/MM)]) if (s.x, s.y) != (e.x, e.y) else Point(s.x/MM, s.y/MM)
            E.append(dict(art='bahn', lage=l, w=w, laenge=ls.length, linie=ls, geo={l: ls.buffer(w/2, 8)}, name='Bahn %s %.2f (%.2f|%.2f)-(%.2f|%.2f)' % (l, w, s.x/MM, s.y/MM, e.x/MM, e.y/MM)))
    for f in B.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() != netz: continue
            g = {}
            for lid, l in CU:
                if p.IsOnLayer(lid):
                    sps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sps, lid, 0, 5000, pcbnew.ERROR_INSIDE)
                    q = poly(sps)
                    if q: g[l] = unary_union(q)
            pos = p.GetPosition()
            E.append(dict(art='pad', ref=f.GetReference(), nr=p.GetNumber(), geo=g, name='%s.%s' % (f.GetReference(), p.GetNumber()), x=pos.x/MM, y=pos.y/MM, th=p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH,)))
    for z in B.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != netz: continue
        for lid, l in CU:
            if z.IsOnLayer(lid):
                for q in poly(z.GetFilledPolysList(lid)):
                    E.append(dict(art='flaeche', lage=l, geo={l: q}, name='Flaeche %s %.0f mm2 bei (%.0f|%.0f)' % (l, q.area, q.centroid.x, q.centroid.y), area=q.area))
    return E
def kanten(E):
    adj = defaultdict(set)
    for l in ('F', 'In1', 'In2', 'B'):
        idx = [i for i, e in enumerate(E) if l in e['geo']]
        if not idx: continue
        gs = [E[i]['geo'][l] for i in idx]; tr = STRtree(gs)
        for a, i in enumerate(idx):
            for b in tr.query(gs[a]):
                j = idx[int(b)]
                if j <= i: continue
                if E[i]['art'] == 'flaeche' and E[j]['art'] == 'flaeche': continue
                if gs[a].intersects(gs[int(b)]): adj[i].add(j); adj[j].add(i)
    return adj
def inseln(E, adj, ohne=()):
    ges = set(ohne); out = []
    for s in range(len(E)):
        if s in ges: continue
        st = [s]; ges.add(s); k = []
        while st:
            u = st.pop(); k.append(u)
            for v in adj[u]:
                if v not in ges: ges.add(v); st.append(v)
        out.append(k)
    return out
def einzelstellen(netz, nur=('via', 'bahn')):
    E = elemente(netz); adj = kanten(E); I = inseln(E, adj)
    pads = lambda k: sorted({E[i]['name'] for i in k if E[i]['art'] == 'pad'})
    grund = [pads(k) for k in I if pads(k)]
    erg = []
    for i, e in enumerate(E):
        if e['art'] not in nur: continue
        J = [k for k in inseln(E, adj, (i,)) if pads(k)]
        if len(J) > len(grund):
            J.sort(key=lambda k: (-sum(E[x].get('area', 0) for x in k), -len(pads(k))))
            ab = [pads(k) for k in J[1:]]
            erg.append((e['name'], ab))
    return E, adj, grund, erg
def weg(E, adj, a, b, flaechen=True, sperr=()):
    """Dijkstra ueber Elemente; Kosten: Bahn = ihre Laenge (Naeherung), Via 0, Flaeche = Luftlinie zwischen Ein- und Austritt"""
    s = [i for i, e in enumerate(E) if e['name'] == a]; z = {i for i, e in enumerate(E) if e['name'] == b}
    H = [(0.0, i, (i,)) for i in s]; best = {}
    while H:
        c, u, p = heapq.heappop(H)
        if u in best: continue
        best[u] = c
        if u in z: return c, [E[i]['name'] for i in p]
        for v in adj[u]:
            if v in best or v in sperr: continue
            if E[v]['art'] == 'flaeche' and not flaechen: continue
            k = E[v]['laenge'] if E[v]['art'] == 'bahn' else (10.0 if E[v]['art'] == 'flaeche' else 0.0)
            heapq.heappush(H, (c+k, v, p+(v,)))
    return None
if __name__ == '__main__':
    for n in sys.argv[1:]:
        E, adj, grund, erg = einzelstellen(n)
        print('==', n, 'Elemente', len(E), 'Inseln mit Pads', len(grund))
        for nm, ab in erg:
            if nm.startswith('Via'): print('   ', nm, '->', '; '.join(' '.join(x) for x in ab))
