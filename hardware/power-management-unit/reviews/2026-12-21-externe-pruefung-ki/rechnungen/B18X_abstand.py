#!/usr/bin/python3.12
"""B18X: Abstand Messpunktfläche zu Nachbarpad (Kupferkante zu Kupferkante, echte Padform) aus der Platinendatei."""
import math
import pcbnew
b = pcbnew.LoadBoard('A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
def pad(r, n):
    for p in b.FindFootprintByReference(r).Pads():
        if p.GetNumber() == n: return p
def pts(p):
    A = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(A, pcbnew.F_Cu, 0, 2000, pcbnew.ERROR_INSIDE)
    o = A.Outline(0); return [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]
def seg(p, q, r):
    dx, dy = r[0] - q[0], r[1] - q[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / L))
    return math.hypot(q[0] + t * dx - p[0], q[1] + t * dy - p[1])
def dist(a, c):
    A, B = pts(a), pts(c)
    return min(min(seg(p, B[j], B[(j + 1) % len(B)]) for p in A for j in range(len(B))), min(seg(p, A[j], A[(j + 1) % len(A)]) for p in B for j in range(len(A))))
for (r1, n1), (r2, n2) in ((('TP7', '1'), ('C406', '1')), (('TP7', '1'), ('C406', '2')), (('TP7', '1'), ('R35', '1')), (('TP8', '1'), ('R35', '2')), (('TP13', '1'), ('R218', '2')), (('TP13', '1'), ('R218', '1')), (('TP3', '1'), ('R27', '2')),
                           (('TP14', '1'), ('C307', '1')), (('TP26', '1'), ('Q40', '2')), (('TP12', '1'), ('R54', '2')), (('TP37', '1'), ('U3', '1')), (('TP39', '1'), ('U4', '1')), (('TP35', '1'), ('D407', '1')), (('TP28', '1'), ('TP29', '1'))):
    p, q = pad(r1, n1), pad(r2, n2)
    print('%s [%s] - %s.%s [%s]: %.2f mm' % (r1, p.GetNetname(), r2, n2, q.GetNetname(), dist(p, q)))
