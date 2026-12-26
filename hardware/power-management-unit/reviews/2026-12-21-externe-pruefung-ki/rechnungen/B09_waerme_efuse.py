#!/usr/bin/env python3
"""B09: Wärmewiderstand von U3/U4 auf der wirklichen Platine (Ausschnitt 70 x 70 mm, vier Lagen, wahre Kupferflächen).

Verfahren: je Lage ein Gitter (0,35 mm), Leitung in Kupfer und FR-4, dazwischen Querleitung durch das Basismaterial, metallisierte
Bohrungen als zusätzliche Querleitung, Konvektion oben/unten. Wärmequelle: 1 W gleichmäßig in die Fläche des freiliegenden Pads
(2,7 x 2,7 mm). Zum Vergleich derselbe Ausschnitt mit einem 3 x 3-Feld verfüllungsfreier Vias 0,3 mm im Pad (übliche Empfehlung).
Eingaben: Platinendatei (Kopie), Lagenaufbau 70/150/35/1090/35/150/70 um (Fertigerangaben), k_Cu 390, k_FR4 0,3 W/(m K) in Dickenrichtung
und 0,8 in der Ebene, Hülse 25 um, h 10 W/(m2 K) (frei, 25 Grad C) bzw. 5 (eingebaut). R(th)JC,bottom 2,8 K/W (SLVSE94G S. 6).
Aufruf: python3.12 B09_waerme_efuse.py
"""
import sys
import numpy as np
import pcbnew
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

PCB = 'A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'
H = 0.35
HALB = 35.0
LAGEN = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
TCU = [70e-6, 35e-6, 35e-6, 70e-6]
TD = [150e-6, 1090e-6, 150e-6]
KCU, KFR_Z, KFR_XY = 390.0, 0.3, 0.8
brd = pcbnew.LoadBoard(PCB)
mm = pcbnew.FromMM


def kupfer(cx, cy):
    n = int(2 * HALB / H)
    xs = cx - HALB + (np.arange(n) + 0.5) * H
    ys = cy - HALB + (np.arange(n) + 0.5) * H
    karte = np.zeros((4, n, n), bool)
    for il, lay in enumerate(LAGEN):
        ps = pcbnew.SHAPE_POLY_SET()
        for z in brd.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lay):
                continue
            ps.BooleanAdd(z.GetFilledPolysList(lay))
        for t in brd.GetTracks():
            if t.IsOnLayer(lay):
                t.TransformShapeToPolygon(ps, lay, 0, mm(0.01), pcbnew.ERROR_INSIDE)
        for f in brd.GetFootprints():
            for p in f.Pads():
                if p.IsOnLayer(lay):
                    p.TransformShapeToPolygon(ps, lay, 0, mm(0.01), pcbnew.ERROR_INSIDE)
        ps.Simplify()
        # Umrisse mit PIL rastern (vierfach überabgetastet)
        from PIL import Image, ImageDraw
        S = 4
        im = Image.new('1', (n * S, n * S), 0)
        d = ImageDraw.Draw(im)
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [((pcbnew.ToMM(o.CPoint(k).x) - (cx - HALB)) / H * S, (pcbnew.ToMM(o.CPoint(k).y) - (cy - HALB)) / H * S) for k in range(o.PointCount())]
            bb = np.array(pts)
            if bb[:, 0].max() < 0 or bb[:, 1].max() < 0 or bb[:, 0].min() > n * S or bb[:, 1].min() > n * S:
                continue
            d.polygon(pts, fill=1)
            for j in range(ps.HoleCount(i)):
                h = ps.Hole(i, j)
                d.polygon([((pcbnew.ToMM(h.CPoint(k).x) - (cx - HALB)) / H * S, (pcbnew.ToMM(h.CPoint(k).y) - (cy - HALB)) / H * S) for k in range(h.PointCount())], fill=0)
        a = np.array(im, dtype=float).reshape(n, S, n, S).mean(axis=(1, 3))
        karte[il] = a > 0.5
    vias = [(pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y), pcbnew.ToMM(t.GetDrillValue())) for t in brd.GetTracks() if t.GetClass() == 'PCB_VIA']
    for f in brd.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                vias.append((pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), pcbnew.ToMM(p.GetDrillSize().x)))
    return n, karte, [v for v in vias if abs(v[0] - cx) < HALB - H and abs(v[1] - cy) < HALB - H]


def rechne(cx, cy, n, karte, vias, h_luft, name):
    N = 4 * n * n
    idx = lambda l, i, j: l * n * n + i * n + j
    r, c, v = [], [], []
    diag = np.zeros(N)

    def kante(a, b, g):
        r.extend([a, b]); c.extend([b, a]); v.extend([-g, -g])
        np.add.at(diag, a, g); np.add.at(diag, b, g)
    I, J = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    for l in range(4):
        td = (TD[l - 1] / 2 if l else 0) + (TD[l] / 2 if l < 3 else 0)
        flaech = np.where(karte[l], KCU * TCU[l], KFR_XY * TCU[l]) + KFR_XY * td      # W/K je Quadrat
        g = 2 / (1 / flaech[:, :-1] + 1 / flaech[:, 1:])
        a, b = idx(l, I[:, :-1], J[:, :-1]).ravel(), idx(l, I[:, 1:], J[:, 1:]).ravel()
        kante(a, b, g.ravel())
        g = 2 / (1 / flaech[:-1, :] + 1 / flaech[1:, :])
        a, b = idx(l, I[:-1, :], J[:-1, :]).ravel(), idx(l, I[1:, :], J[1:, :]).ravel()
        kante(a, b, g.ravel())
    A = (H * 1e-3) ** 2
    for l in range(3):
        kante(idx(l, I, J).ravel(), idx(l + 1, I, J).ravel(), np.full(n * n, KFR_Z * A / TD[l]))
    for x, y, d in vias:
        j, i = int((x - cx + HALB) / H), int((y - cy + HALB) / H)
        q = np.pi * d * 1e-3 * 25e-6
        for l in range(3):
            kante(np.array([idx(l, i, j)]), np.array([idx(l + 1, i, j)]), np.array([KCU * q / (TD[l] + (TCU[l] + TCU[l + 1]) / 2)]))
    for l in (0, 3):
        np.add.at(diag, idx(l, I, J).ravel(), h_luft * A)
    # Rand: Platine geht weiter -> adiabatisch angenommen (ungünstig), Ausschnitt 70 x 70 mm
    q = np.zeros(N)
    m = (np.abs(cx - HALB + (J + .5) * H - cx) <= 1.35) & (np.abs(cy - HALB + (I + .5) * H - cy) <= 1.35)
    q[idx(0, I[m], J[m])] = 1.0 / m.sum()
    flach = lambda li: np.concatenate([np.ravel(x) for x in li])
    M = coo_matrix((np.concatenate([flach(v), diag]), (np.concatenate([flach(r), np.arange(N)]), np.concatenate([flach(c), np.arange(N)]))), shape=(N, N)).tocsr()
    T = spsolve(M, q)
    tp = T[idx(0, I[m], J[m])].mean()
    print('   %-46s h=%4.1f  Pad %.1f K/W, mit R(th)JC,bot 2,8: Sperrschicht-Umgebung %.1f K/W' % (name, h_luft, tp, tp + 2.8))
    return tp + 2.8


for ref, cx, cy in (('U3', 40.0, 176.0), ('U4', 90.0, 176.0)):
    n, karte, vias = kupfer(cx, cy)
    print(ref, 'Kupferanteil je Lage F/In1/In2/B: %s %%' % ', '.join('%.0f' % (100 * karte[l].mean()) for l in range(4)), ' Bohrungen im Ausschnitt', len(vias))
    im_pad = [w for w in vias if abs(w[0] - cx) < 1.35 and abs(w[1] - cy) < 1.35]
    print('   Bohrungen im freiliegenden Pad:', im_pad)
    for h in (10.0, 5.0):
        rechne(cx, cy, n, karte, vias, h, 'wie gezeichnet (%d Via)' % len(im_pad))
    andere = [w for w in vias if w not in im_pad] + [(cx + a, cy + b, 0.3) for a in (-0.9, 0, 0.9) for b in (-0.9, 0, 0.9)]
    rechne(cx, cy, n, karte, andere, 10.0, 'zum Vergleich 9 Vias 0,3 mm im Pad')
