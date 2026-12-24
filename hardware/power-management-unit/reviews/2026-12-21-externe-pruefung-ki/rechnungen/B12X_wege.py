#!/usr/bin/env python3
"""B12X: eigene Leiterweg-Laengen (kuerzester Weg ueber Bahnen und Vias) direkt aus der Platinendatei (pcbnew).
Knoten = Bahnenden, Via- und Pad-Mittelpunkte je Lage; Verbindung, wenn ein Punkt innerhalb des anderen Kupfers liegt.
T-Abzweige: Bahn wird an jedem auf ihr liegenden Punkt geteilt. Flaechen werden nicht als Weg gezaehlt (gesondert ausgewiesen).
"""
import sys, math, heapq
from collections import defaultdict
import pcbnew
from pathlib import Path
A = Path(__file__).resolve().parent.parent
PCB = str(A/'kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
b = pcbnew.LoadBoard(PCB)
MM = 1e6
LN = {pcbnew.F_Cu: 'F', pcbnew.In1_Cu: 'In1', pcbnew.In2_Cu: 'In2', pcbnew.B_Cu: 'B'}
LAGEN = list(LN)

def netz(name):
    tr, vi, pa = [], [], []
    for t in b.GetTracks():
        if t.GetNetname() != name: continue
        if t.GetClass() == 'PCB_VIA': vi.append(t)
        else: tr.append(t)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == name: pa.append((f.GetReference(), p.GetNumber(), p))
    return tr, vi, pa

def graph(name):
    tr, vi, pa = netz(name)
    P = []            # (x, y, lage, art, radius/objekt)
    idx = {}
    G = defaultdict(list)
    def add(x, y, l, tag):
        k = (round(x, 4), round(y, 4), l)
        if k not in idx:
            idx[k] = len(P); P.append([x, y, l, set()])
        P[idx[k]][3].add(tag)
        return idx[k]
    segs = []
    for t in tr:
        s, e = t.GetStart(), t.GetEnd(); l = t.GetLayer()
        a1 = add(s.x/MM, s.y/MM, l, 't'); a2 = add(e.x/MM, e.y/MM, l, 't')
        segs.append((a1, a2, l, t.GetWidth()/MM, t.GetLength()/MM))
    nvia = 0
    for v in vi:
        p = v.GetPosition(); ids = [add(p.x/MM, p.y/MM, l, 'v') for l in LAGEN]
        for i in ids[1:]:
            G[ids[0]].append((i, 0.0, 'via')); G[i].append((ids[0], 0.0, 'via'))
        r = v.GetWidth(pcbnew.F_Cu)/2/MM
        for i, q in enumerate(P):
            pass
        for i in ids: P[i][3].add(('r', r))
    pads = {}
    for ref, nr, p in pa:
        pos = p.GetPosition()
        ls = [l for l in LAGEN if p.IsOnLayer(l)]
        ids = [add(pos.x/MM, pos.y/MM, l, 'p') for l in ls]
        for i in ids[1:]:
            G[ids[0]].append((i, 0.0, 'pad')); G[i].append((ids[0], 0.0, 'pad'))
        pads[f'{ref}.{nr}'] = (ids, p)
        # jeder Bahn-/Via-Punkt im Pad ist verbunden
        for i, q in enumerate(list(P)):
            if q[2] in ls and i not in ids:
                if p.GetEffectiveShape(q[2]).Collide(pcbnew.VECTOR2I(int(q[0]*MM), int(q[1]*MM)), 1000):
                    d = math.hypot(q[0]-pos.x/MM, q[1]-pos.y/MM)
                    j = ids[ls.index(q[2])]
                    G[i].append((j, d, 'pad')); G[j].append((i, d, 'pad'))
    # Punkte auf Segmenten (T-Abzweige, Vias auf der Bahn)
    for a1, a2, l, w, L in segs:
        x1, y1 = P[a1][:2]; x2, y2 = P[a2][:2]
        D = math.hypot(x2-x1, y2-y1)
        auf = [(0.0, a1), (D, a2)]
        for i, q in enumerate(P):
            if q[2] != l or i in (a1, a2): continue
            if D == 0: continue
            u = ((q[0]-x1)*(x2-x1)+(q[1]-y1)*(y2-y1))/D
            if -1e-6 <= u <= D+1e-6:
                h = abs((q[0]-x1)*(y2-y1)-(q[1]-y1)*(x2-x1))/D
                if h <= w/2: auf.append((u, i))
        auf.sort()
        for (u1, i), (u2, j) in zip(auf, auf[1:]):
            G[i].append((j, u2-u1, ('s', LN[l], w))); G[j].append((i, u2-u1, ('s', LN[l], w)))
    # nahe Punkte (Via- oder Bahnende ueberlappt mit anderem Punkt derselben Lage)
    for i in range(len(P)):
        for j in range(i+1, len(P)):
            if P[i][2] == P[j][2]:
                d = math.hypot(P[i][0]-P[j][0], P[i][1]-P[j][1])
                if d < 0.10 and d > 0:
                    G[i].append((j, d, 'nah')); G[j].append((i, d, 'nah'))
    return P, G, pads, segs, vi

def weg(P, G, s, z):
    dist = {i: 0.0 for i in s}; pred = {}
    q = [(0.0, i) for i in s]; heapq.heapify(q)
    while q:
        d, i = heapq.heappop(q)
        if d > dist.get(i, 1e9): continue
        if i in z:
            path = []; k = i
            while k in pred: path.append((pred[k][0], k, pred[k][1])); k = pred[k][0]
            return d, path[::-1]
        for j, w, art in G[i]:
            nd = d+w+(1e-9 if art == 'via' else 0)
            if nd < dist.get(j, 1e9)-1e-12:
                dist[j] = nd; pred[j] = (i, art); heapq.heappush(q, (nd, j))
    return None, None

def bericht(name, paare):
    P, G, pads, segs, vi = graph(name)
    print(f'== {name}: {len(segs)} Bahnstuecke, zusammen {sum(s[4] for s in segs):.1f} mm, {len(vi)} Vias')
    for a, z in paare:
        if a not in pads or z not in pads: print('   Pad fehlt', a, z); continue
        d, p = weg(P, G, pads[a][0], set(pads[z][0]))
        if d is None: print(f'   {a} -> {z}: kein Weg nur ueber Bahnen'); continue
        lag = defaultdict(float); wmin = 9; v = 0; letzter = None
        for i, j, art in p:
            if isinstance(art, tuple):
                lag[art[1]] += math.hypot(P[i][0]-P[j][0], P[i][1]-P[j][1]); wmin = min(wmin, art[2])
            if art == 'via': v += 1
        print(f'   {a} -> {z}: {d:.1f} mm, Vias {v}, schmalste Bahn {wmin:.2f} mm, je Lage ' + ', '.join(f'{k} {x:.1f}' for k, x in sorted(lag.items())))
    return P, G, pads, segs, vi

if __name__ == '__main__':
    bericht('ESP_CHIP_EN', [('R218.2', 'U10.3'), ('J21.5', 'U10.3'), ('R219.1', 'U10.3'), ('R218.2', 'U29.1'), ('U29.1', 'U10.3')])
    bericht('SW_RESET_N', [('U26.2', 'R218.1'), ('U26.2', 'U60.1'), ('U26.2', 'U65.1'), ('U26.2', 'Q21.1')])
    bericht('I2C_SDA', [('U10.17', 'U11.4'), ('U10.17', 'J23.1'), ('R226.2', 'U10.17')])
    bericht('I2C_SCL', [('U10.18', 'U11.5'), ('U10.18', 'J23.2'), ('R227.2', 'U10.18')])
    bericht('CAN_H', [('J16.1', 'D40.1'), ('J17.1', 'D40.1'), ('J16.1', 'U13.7'), ('J17.1', 'U13.7'), ('J16.1', 'J17.1')])
    bericht('CAN_L', [('J16.2', 'D40.2'), ('J17.2', 'D40.2'), ('J16.2', 'U13.6'), ('J17.2', 'U13.6'), ('J16.2', 'J17.2')])
    bericht('V3V3', [('U10.2', 'C205.1'), ('U10.2', 'C239.1'), ('U10.2', 'C240.1'), ('U10.2', 'C405.1')])
    bericht('MAIN_FAULT_ESP_N', [('R410.2', 'U10.28')])
    bericht('MAIN_FAULT_GPIO_N', [('U60.11', 'R410.1')])
    bericht('ESP_BOOT_N', [('J21.4', 'U10.27'), ('R220.2', 'U10.27')])
    bericht('ESP_MAIN_HOLD', [('U10.22', 'R211.1')])
    bericht('CAN_GND', [('J16.3', 'R419.1'), ('J17.3', 'R419.1')])
    bericht('LED_DATA_OUT', [('R248.2', 'J18.2'), ('D409.1', 'J18.2')])
    bericht('LED_BUFFER_OUT', [('U14.4', 'R248.1')])
    bericht('CAN_TX', [('U10.10', 'U13.1')])
    bericht('CAN_RX', [('U10.9', 'U13.4')])
