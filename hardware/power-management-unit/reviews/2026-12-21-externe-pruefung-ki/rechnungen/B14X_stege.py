#!/usr/bin/env python3.12
"""B14X: Stege der Wärmefallen und massive Anbindung, gemessen entlang der um 0,2 mm (halber Spalt) aufgeweiteten Padkontur im 0,05-mm-Bild."""
import numpy as np, pcbnew
import B14X_kern as K
px = K.pixel(); b = pcbnew.LoadBoard(K.A + '/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'); mm = pcbnew.ToMM
I = {'J7.1': 8, 'J7.2': 8, 'J8.1': 10, 'J8.2': 10, 'J9.1': 3, 'J9.2': 3, 'J10.1': 2.2, 'J10.2': 2.2, 'J11.1': 5.6, 'J11.2': 5.6, 'J12.1': 10.5, 'J12.2': 10.5, 'J18.1': 5, 'J18.3': 5, 'D63.1': 10.5, 'D63.2': 10.5, 'C246.1': 1, 'C246.2': 1, 'C312.1': 3, 'C312.2': 3, 'C313.1': 3, 'C313.2': 3, 'C3.2': .1, 'C10.2': .1}
for f in b.GetFootprints():
    for p in f.Pads():
        n = f.GetReference() + '.' + p.GetNumber()
        if n not in I or p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH: continue
        nn = p.GetNetCode(); s = []; qs = 0
        for l, lid in (('F', pcbnew.F_Cu), ('I1', pcbnew.In1_Cu), ('I2', pcbnew.In2_Cu), ('B', pcbnew.B_Cu)):
            ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, lid, pcbnew.FromMM(.2), pcbnew.FromMM(.005), pcbnew.ERROR_INSIDE)
            o = ps.Outline(0); P = np.array([(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())]); P = np.vstack([P, P[:1]])
            pts = np.vstack([np.linspace(a, c, max(2, int(np.hypot(*(c - a)) / .02)), endpoint=False) for a, c in zip(P[:-1], P[1:])])
            v = px[l][(pts[:, 1] / .05).astype(int), (pts[:, 0] / .05).astype(int)] == nn
            if v.mean() < .06: continue
            st = int((np.diff(np.concatenate([v[-1:], v]).astype(int)) == 1).sum()); um = np.hypot(*np.diff(P, axis=0).T).sum()
            s.append('%s %.0f %% des Umfangs, %d Stege, %.1f mm' % (l, 100 * v.mean(), st, v.mean() * um)); qs += v.mean() * um * K.DICKE[l] * 1e3
        print('%-7s %-15s %s | %.3f mm² -> %.0f A/mm² bei %.1f A' % (n, p.GetNetname(), '; '.join(s), qs, I[n] / qs if qs else 0, I[n]))
