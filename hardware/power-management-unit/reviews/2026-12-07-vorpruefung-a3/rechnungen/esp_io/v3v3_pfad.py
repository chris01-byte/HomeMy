#!/usr/bin/python3
"""Widerstand des V3V3-Pfads U12 (Regler) -> U10 Pad 2 und -> U26 (Supervisor) auf einer KOPIE der A2-Platine.
Vereinfachung: nur Leiterbahnen + Vias (Via 1 mOhm), kuerzester Einzelpfad nach Widerstand (Dijkstra);
parallele Wege werden nicht gutgeschrieben (obere Grenze). Kupfer: aussen 70 um, innen 35 um (Annahme laut GP-01).
Aufruf: /usr/bin/python3 -I skripte/v3v3_pfad.py kicad_kopie/HomeMy_PMU_RevA.kicad_pcb [NETZ]"""
import sys, math, heapq, collections, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); NET = sys.argv[2] if len(sys.argv) > 2 else "V3V3"
mm = lambda v: v / 1e6
RHO = 1.72e-8 * 1.2  # Ohm m, ca. 70 degC
zones = [(z.GetLayerName(), round(z.GetFilledArea() / 1e12, 1)) for z in b.Zones() if z.GetNetname() == NET]
print("Zonen auf", NET, ":", zones or "keine")
G = collections.defaultdict(list); key = lambda x, y, l: (round(mm(x), 2), round(mm(y), 2), l)
hist = collections.Counter(); layers = set()
for t in b.GetTracks():
    if t.GetNetname() != NET: continue
    if t.GetClass() == "PCB_VIA":
        ls = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)]
        for i in range(len(ls) - 1):
            a, c = key(t.GetPosition().x, t.GetPosition().y, ls[i]), key(t.GetPosition().x, t.GetPosition().y, ls[i + 1])
            G[a].append((c, 0.0005, 0, "via")); G[c].append((a, 0.0005, 0, "via"))
        continue
    L = mm(t.GetLength()); w = mm(t.GetWidth()); lay = t.GetLayer()
    th = 70e-6 if lay in (pcbnew.F_Cu, pcbnew.B_Cu) else 35e-6
    R = RHO * (L / 1000) / (w / 1000 * th)
    a, c = key(t.GetStart().x, t.GetStart().y, lay), key(t.GetEnd().x, t.GetEnd().y, lay)
    G[a].append((c, R, L, f"{b.GetLayerName(lay)} w={w:.2f}")); G[c].append((a, R, L, f"{b.GetLayerName(lay)} w={w:.2f}"))
    hist[(b.GetLayerName(lay), round(w, 2))] += L
print("Leiterbahnlaenge je Lage/Breite [mm]:", {k: round(v, 1) for k, v in sorted(hist.items())})
# --- Zonen: jede gefuellte Insel = ein Knoten ohne Widerstand (Flaechenwiderstand vernachlaessigt -> untere Grenze)
ISL = []
for zi, z in enumerate(b.Zones()):
    if z.GetNetname() != NET: continue
    for lay in z.GetLayerSet().CuStack():
        ps = z.GetFilledPolysList(lay)
        for oi in range(ps.OutlineCount()):
            ISL.append((lay, ps, oi, ("ZONE", zi, lay, oi), round(ps.Outline(oi).Area() / 1e12, 1)))
def island(x_mm, y_mm, lay):
    pt = pcbnew.VECTOR2I(int(x_mm * 1e6), int(y_mm * 1e6))
    for l, ps, oi, node, _ in ISL:
        if l == lay and ps.Contains(pt, oi): return node
    return None
for n in list(G):
    if n[0] == "ZONE": continue
    zn = island(n[0], n[1], n[2])
    if zn: G[n].append((zn, 0.0, 0, "zone")); G[zn].append((n, 0.0, 0, "zone"))
print("Zoneninseln [Lage, mm2]:", [(b.GetLayerName(l), a) for l, _, _, _, a in ISL if a > 5])
def padnodes(ref, num):
    fp = b.FindFootprintByReference(ref); out = []
    for p in fp.Pads():
        if p.GetNumber() != num or p.GetNetname() != NET: continue
        bb = p.GetBoundingBox(); c = p.GetPosition(); hx, hy = mm(bb.GetWidth()) / 2 + 0.35, mm(bb.GetHeight()) / 2 + 0.35
        for lay in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            if not p.IsOnLayer(lay): continue
            for dx, dy in ((0, 0), (hx, 0), (-hx, 0), (0, hy), (0, -hy), (hx, hy), (-hx, hy), (hx, -hy), (-hx, -hy)):
                zn = island(mm(c.x) + dx, mm(c.y) + dy, lay)
                if zn: out.append(zn)
        for n in list(G):
            if n[0] == "ZONE": continue
            if bb.Contains(pcbnew.VECTOR2I(int(n[0] * 1e6), int(n[1] * 1e6))) and (p.IsOnLayer(n[2])): out.append(n)
    return out
def path(src, dst):
    S = padnodes(*src); D = set(padnodes(*dst)); dist = {n: 0 for n in S}; pq = [(0, n, 0, ()) for n in S]; seen = set()
    while pq:
        d, n, L, seg = heapq.heappop(pq)
        if n in seen: continue
        seen.add(n)
        if n in D: return d, L, seg
        for m, R, l, tag in G[n]:
            if m not in seen: heapq.heappush(pq, (d + R, m, L + l, seg + ((tag, l),)))
    return None
for dst in (("U10", "2"), ("U26", "3"), ("C239", "1"), ("U51", "1")):
    r = path(("U12", "2"), dst)
    if not r: print("U12.2 ->", dst, ": kein reiner Leiterbahnpfad gefunden (Zone/Pad-Verkettung)"); continue
    R, L, seg = r; agg = collections.Counter()
    for tag, l in seg: agg[tag] += l
    print(f"U12.2 -> {dst[0]}.{dst[1]}: R = {R*1000:.0f} mOhm, Laenge {L:.0f} mm, Abschnitte:", {k: round(v, 1) for k, v in agg.items() if k not in ('via', 'zone')}, "Vias:", sum(1 for t, _ in seg if t == 'via'), "Zonenuebergaenge:", sum(1 for t, _ in seg if t == 'zone'))
    for I in (0.1, 0.355, 0.5): print(f"    Spannungsabfall bei {I*1000:.0f} mA: {R*I*1000:.0f} mV (Hin; Rueckweg LOGIC_GND-Flaeche nicht gerechnet)")
