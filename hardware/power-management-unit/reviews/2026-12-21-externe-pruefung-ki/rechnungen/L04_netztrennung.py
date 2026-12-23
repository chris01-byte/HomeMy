#!/usr/bin/python3.12
"""L04: kupferbezogene Unterbrechungen. Je Netz wird jedes einzelne Via und jedes Bahnstück entfernt; gemeldet werden Unterbrechungen,
die mindestens zwei Anschlüsse gemeinsam vom Rest des Netzes trennen (das sieht eine Fehleranalyse je Bauteilpin nicht)."""
import sys, math, json
sys.dont_write_bytecode = True
from collections import defaultdict
import pcbnew
A = 'A'
b = pcbnew.LoadBoard(A + '/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
mm = pcbnew.ToMM
LN = {pcbnew.F_Cu: 'F', pcbnew.In1_Cu: 'In1', pcbnew.In2_Cu: 'In2', pcbnew.B_Cu: 'B'}
nur = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else None
tr, vi, pd, zo = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
for t in b.GetTracks():
    (vi if t.GetClass() == 'PCB_VIA' else tr)[t.GetNetname()].append(t)
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname():
            pd[p.GetNetname()].append((f.GetReference() + '.' + p.GetNumber(), p))
for z in b.Zones():
    if not z.GetIsRuleArea():
        zo[z.GetNetname()].append(z)
imber = lambda e: 135 <= e[0] <= 280 and 125 <= e[1] <= 260


def netzgraph(n):
    """Elemente mit Form je Lage; Kanten bei Berührung"""
    E = []            # (art, name, {lid: shape}, ort)
    for r, p in pd[n]:
        E.append(('pad', r, {l: p.GetEffectiveShape(l) for l in LN if p.IsOnLayer(l)}, (mm(p.GetPosition().x), mm(p.GetPosition().y))))
    for v in vi[n]:
        E.append(('via', 'Via', {l: v.GetEffectiveShape(l) for l in LN}, (mm(v.GetPosition().x), mm(v.GetPosition().y))))
    for t in tr[n]:
        E.append(('bahn', 'Bahn ' + LN[t.GetLayer()], {t.GetLayer(): t.GetEffectiveShape(t.GetLayer())}, (mm((t.GetStart().x + t.GetEnd().x) / 2), mm((t.GetStart().y + t.GetEnd().y) / 2))))
    for z in zo[n]:
        for l in LN:
            if not z.IsOnLayer(l):
                continue
            poly = z.GetFilledPolysList(l)
            for i in range(poly.OutlineCount()):
                e = pcbnew.SHAPE_POLY_SET(); e.AddOutline(poly.Outline(i))
                for h in range(poly.HoleCount(i)):
                    e.AddHole(poly.Hole(i, h), 0)
                bb = e.BBox().GetCenter()
                E.append(('fläche', 'Fläche ' + LN[l], {l: e}, (mm(bb.x), mm(bb.y))))
    N = len(E)
    K = [set() for _ in range(N)]
    bbs = [{l: s.BBox() for l, s in e[2].items()} for e in E]
    for i in range(N):
        for j in range(i + 1, N):
            for l in E[i][2].keys() & E[j][2].keys():
                if not bbs[i][l].GetInflated(2000).Intersects(bbs[j][l]):
                    continue
                if E[i][2][l].Collide(E[j][2][l], 1000):
                    K[i].add(j); K[j].add(i)
                    break
    return E, K


def teile(E, K, weg):
    N = len(E); seen = [False] * N
    seen[weg] = True
    out = []
    for s in range(N):
        if seen[s]:
            continue
        q = [s]; seen[s] = True; pins = []
        while q:
            k = q.pop()
            if E[k][0] == 'pad':
                pins.append(E[k][1])
            for m in K[k]:
                if not seen[m]:
                    seen[m] = True; q.append(m)
        if pins:
            out.append(sorted(set(pins)))
    return out


for n in sorted(pd):
    if nur and n not in nur:
        continue
    if not nur and (n.startswith('unconn') or not any(imber((mm(p.GetPosition().x), mm(p.GetPosition().y))) for r, p in pd[n])):
        continue
    E, K = netzgraph(n)
    alle = teile(E, K, 0) if E[0][0] != 'pad' else None
    gef = {}
    for i, e in enumerate(E):
        if e[0] not in ('via', 'bahn'):
            continue
        t = teile(E, K, i)
        if len(t) < 2:
            continue
        t.sort(key=len, reverse=True)
        for g in t[1:]:
            bt = {x.split('.')[0] for x in g}
            if len(bt) >= 2 or (len(bt) == 1 and len(g) >= 2):
                gef.setdefault(tuple(g), []).append((e[1], round(e[3][0], 1), round(e[3][1], 1)))
    if gef:
        print('== %s (%d Elemente)' % (n, len(E)))
        for g, o in sorted(gef.items(), key=lambda q: -len(q[0])):
            print('   getrennt: %s | durch %d Stück(e): %s' % (' '.join(g)[:230], len(o), ', '.join('%s (%.1f|%.1f)' % x for x in o[:5])))
