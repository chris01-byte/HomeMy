#!/usr/bin/python3.12
"""Induktivität der Stromschleifen des Schalters für Räder und Lift, gerechnet aus dem gezeichneten Kupfer.

Aufruf:  /usr/bin/python3.12 a5_schleife.py <kicad-ordner> <ausgabe.json>      (pcbnew, numpy, scipy, shapely; rund 30 Sekunden)

Magnetoquasistatische Rechnung (PEEC) mit vier Kupferlagen im Raster von 2 mm bei 1 MHz. Die Tore sind die Anschlüsse der Bauteile;
C601 bis C604 und D601 gelten als kurzgeschlossen. Zur Kontrolle rechnet das Programm zuerst zwei parallele Platten, deren Wert bekannt ist.
Unsicherheit rund 20 % (Raster, Bauteile ohne eigene Induktivität). Weiter mit a5_kurzschluss.py.
"""
import json
import os
import sys
import time

import numpy as np
import pcbnew
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from shapely import contains_xy, prepare
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

LAY = ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu']
T = [70e-6, 35e-6, 35e-6, 70e-6]
# Lagenmitten in mm von oben: F 0.07, pp 0.15, In1 0.035, Kern 1.09, In2 0.035, pp 0.15, B 0.07
Z = [0.035, 0.07+0.15+0.0175, 0.07+0.15+0.035+1.09+0.0175, 0.07+0.15+0.035+1.09+0.035+0.15+0.035]
RHO = 1.724e-8*1.2   # etwa 75 Grad
MU0 = 4e-7*np.pi

def kern(a, b, c, f, l):
    """1/(4pi)-freies Vierfachintegral 1/R zweier gleicher Rechtecke f x l (x,y), Versatz a,b,c (Ruehli/Brennan)"""
    A = [a - f, a, a + f, a]; B = [b - l, b, b + l, b]
    s = 0.0
    for k in range(4):
        for m in range(4):
            x, y = A[k], B[m]
            r = np.sqrt(x*x + y*y + c*c)
            t = np.zeros_like(r)
            with np.errstate(divide='ignore', invalid='ignore'):
                t1 = (y*y - c*c)/2*x*np.log(x + r)
                t2 = (x*x - c*c)/2*y*np.log(y + r)
            t1 = np.where(np.isfinite(t1), t1, 0.0); t2 = np.where(np.isfinite(t2), t2, 0.0)
            t = t1 + t2 - (y*y - 2*c*c + x*x)*r/6
            if np.any(c != 0):
                with np.errstate(divide='ignore', invalid='ignore'):
                    at = np.arctan2(x*y, r*c)
                t = t - y*c*x*at
            s = s + (-1)**(k + m)*t
    return s

class Platte:
    def __init__(self, D, x0, y0, x1, y1, h, ohne=()):
        self.D, self.h = D, h
        self.nx, self.ny = int(round((x1-x0)/h)), int(round((y1-y0)/h))
        self.x = x0 + (np.arange(self.nx)+0.5)*h; self.y = y0 + (np.arange(self.ny)+0.5)*h
        X, Y = np.meshgrid(self.x, self.y, indexing='ij')
        self.netname = {}; ids = {}
        G = self.G = -np.ones((4, self.nx, self.ny), int)
        rect = box(x0, y0, x1, y1)
        for li, L in enumerate(LAY):
            je = {}
            for z in D['zones']:
                if z['layer'] == L and not z['keepout'] and z['net']:
                    for ring, holes in z['fill']:
                        p = Polygon(ring, holes) if len(ring) > 3 else None
                        if p is not None:
                            if not p.is_valid: p = p.buffer(0)
                            if p.intersects(rect): je.setdefault(z['net'], []).append(p)
            for p in D['pads']:
                if L in p['polys'] and p['net']:
                    for q in p['polys'][L]:
                        q = Polygon(q)
                        if q.area > 1.0 and q.intersects(rect): je.setdefault(p['net'], []).append(q)
            for t in D['tracks']:
                if t['layer'] == L and t['w'] >= 1.0 and t['net']:
                    q = LineString([t['a'], t['b']]).buffer(t['w']/2)
                    if q.intersects(rect): je.setdefault(t['net'], []).append(q)
            for n, ps in je.items():
                if n in ohne: continue
                u = unary_union(ps); prepare(u)
                m = contains_xy(u, X, Y)
                if m.any():
                    k = ids.setdefault(n, len(ids)); G[li][m] = k
        self.ids = ids; self.namen = {v: k for k, v in ids.items()}
        # Knoten: jede Kupferzelle; Vias/THT verbinden Lagen
        self.nid = -np.ones_like(G); c = np.argwhere(G >= 0); self.nid[tuple(c.T)] = np.arange(len(c)); self.nk = len(c)
        self.eltern = np.arange(self.nk)
        for v in D['vias']:
            self._stapel(v['net'], v['x'], v['y'])
        for p in D['pads']:
            if p['drill'] > 0 and len(p['layers']) == 4 and p['net']: self._stapel(p['net'], p['x'], p['y'])
    def zelle(self, x, y):
        i, j = int((x - self.x[0])/self.h + 0.5), int((y - self.y[0])/self.h + 0.5)
        return (i, j) if 0 <= i < self.nx and 0 <= j < self.ny else None
    def _wurzel(self, a):
        while self.eltern[a] != a:
            self.eltern[a] = self.eltern[self.eltern[a]]; a = self.eltern[a]
        return a
    def verbinde(self, a, b):
        a, b = self._wurzel(a), self._wurzel(b)
        if a != b: self.eltern[a] = b
    def _stapel(self, net, x, y):
        if net not in self.ids: return
        k = self.ids[net]; fi, fj = (x - self.x[0])/self.h, (y - self.y[0])/self.h; n = []
        for l in range(4):
            best = None
            for i in range(int(np.floor(fi)) - 1, int(np.floor(fi)) + 3):
                for j in range(int(np.floor(fj)) - 1, int(np.floor(fj)) + 3):
                    if 0 <= i < self.nx and 0 <= j < self.ny and self.G[l][i, j] == k:
                        d = np.hypot(i - fi, j - fj)
                        if d <= 1.25 and (best is None or d < best[0]): best = (d, self.nid[l][i, j])
            if best: n.append(best[1])
        for a, b in zip(n, n[1:]): self.verbinde(a, b)
    def knoten(self, net, lage, bereich):
        """alle Knoten eines Netzes auf einer Lage im Rechteck (x0,y0,x1,y1)"""
        l = LAY.index(lage); k = self.ids[net]; aus = []
        for i, xx in enumerate(self.x):
            for j, yy in enumerate(self.y):
                if bereich[0] <= xx <= bereich[2] and bereich[1] <= yy <= bereich[3] and self.G[l][i, j] == k: aus.append(self.nid[l][i, j])
        if not aus:   # nächste Zelle
            mx, my = (bereich[0]+bereich[2])/2, (bereich[1]+bereich[3])/2
            c = np.argwhere(self.G[l] == k); d = np.hypot(self.x[c[:, 0]]-mx, self.y[c[:, 1]]-my); q = c[np.argmin(d)]
            if d.min() > 2*self.h: raise SystemExit(f'kein Kupfer {net} {lage} bei {bereich}: {d.min():.1f} mm')
            aus = [self.nid[l][q[0], q[1]]]
        return aus
    def kurz(self, *listen):
        a = [n for l in listen for n in l]
        for b in a[1:]: self.verbinde(a[0], b)
        return a[0]
    def fertig(self):
        h = self.h*1e-3; G = self.G
        wz = np.array([self._wurzel(a) for a in range(self.nk)]); u, self.kn = np.unique(wz, return_inverse=True); self.nn = len(u)
        bx = np.argwhere((G[:, :-1, :] >= 0) & (G[:, :-1, :] == G[:, 1:, :])); by = np.argwhere((G[:, :, :-1] >= 0) & (G[:, :, :-1] == G[:, :, 1:]))
        self.bx, self.by = bx, by; n1, n2 = len(bx), len(by); self.nb = n1 + n2
        a = np.r_[self.nid[bx[:, 0], bx[:, 1], bx[:, 2]], self.nid[by[:, 0], by[:, 1], by[:, 2]]]
        b = np.r_[self.nid[bx[:, 0], bx[:, 1]+1, bx[:, 2]], self.nid[by[:, 0], by[:, 1], by[:, 2]+1]]
        a, b = self.kn[a], self.kn[b]; i = np.arange(self.nb)
        self.A = sp.csr_matrix((np.r_[np.ones(self.nb), -np.ones(self.nb)], (np.r_[a, b], np.r_[i, i])), shape=(self.nn, self.nb))
        self.R = np.r_[[RHO/T[l] for l in bx[:, 0]], [RHO/T[l] for l in by[:, 0]]]
        nx, ny = self.nx, self.ny; self.FX, self.FY = 2*nx, 2*ny
        di = np.arange(-nx, nx); dj = np.arange(-ny, ny); DI, DJ = np.meshgrid(di*h, dj*h, indexing='ij')
        self.K = {}; self.Lself = np.zeros(4)
        for l in range(4):
            for m in range(l, 4):
                c = abs(Z[l]-Z[m])*1e-3
                k = MU0/(4*np.pi)/(h*h)*kern(DI, DJ, c, h, h)     # Strom in x: Breite h (y), Länge h (x) -> /(w*w)
                # Fernfeld glätten: Formel verliert bei großem Abstand Stellen
                r = np.sqrt(DI**2 + DJ**2 + c*c); fern = r > 25*h
                k = np.where(fern, MU0/(4*np.pi)*h*h/np.where(r > 0, r, 1), k)
                k0 = np.fft.ifftshift(k); self.K[l, m] = self.K[m, l] = np.fft.rfft2(k0)
                if l == m: self.Lself[l] = k[nx, ny]
        return self
    def Lmal(self, I):
        nx, ny = self.nx, self.ny; aus = np.zeros(self.nb, complex); o = 0
        for bb in (self.bx, self.by):
            n = len(bb); q = I[o:o+n]
            for teil in (0, 1):
                w = q.real if teil == 0 else q.imag
                F = []
                for l in range(4):
                    g = np.zeros((self.FX, self.FY)); s = bb[:, 0] == l; g[bb[s, 1], bb[s, 2]] = w[s]; F.append(np.fft.rfft2(g))
                for l in range(4):
                    s = bb[:, 0] == l
                    if not s.any(): continue
                    f = sum(self.K[l, m]*F[m] for m in range(4)); r = np.fft.irfft2(f, (self.FX, self.FY))[bb[s, 1], bb[s, 2]]
                    z = np.zeros(n); z[s] = r; aus[o:o+n] += z if teil == 0 else 1j*z
            o += n
        return aus
    def loese(self, tore, freq, tol=1e-4, zeig=False):
        """tore: Liste (plus-Knoten, minus-Knoten). Rückgabe Z-Matrix der Tore"""
        w = 2*np.pi*freq; Ld = np.r_[self.Lself[self.bx[:, 0]], self.Lself[self.by[:, 0]]]
        # Nahkopplung zwischen übereinanderliegenden Lagen nur im Vorkonditionierer über Diagonale
        Zd = self.R + 1j*w*Ld*0.6
        Yn = (self.A @ sp.diags(1/Zd) @ self.A.T).tocsc()
        # je Insel ein Bezugsknoten
        nc, lab = sp.csgraph.connected_components(abs(Yn), directed=False)
        self.nc, self.lab = nc, lab
        erd = np.array([np.argmax(lab == c) for c in range(nc)]); D = sp.csc_matrix((np.full(nc, abs(Yn.diagonal()).mean()), (erd, erd)), shape=Yn.shape)
        LU = spl.splu(Yn + D); A, At = self.A, self.A.T.tocsr(); nb, nn = self.nb, self.nn
        def op(v):
            I, V = v[:nb], v[nb:]
            return np.r_[self.R*I + 1j*w*self.Lmal(I) - At @ V, A @ I + D @ V]
        def vor(v):
            a, b = v[:nb], v[nb:]; V = LU.solve(b - A @ (a/Zd)); return np.r_[(a + At @ V)/Zd, V]
        O = spl.LinearOperator((nb+nn,)*2, op, dtype=complex); M = spl.LinearOperator((nb+nn,)*2, vor, dtype=complex)
        Zp = np.zeros((len(tore),)*2, complex); self.sol = []
        for k, (p, m) in enumerate(tore):
            p, m = self.kn[self._wurzel(p)], self.kn[self._wurzel(m)]
            if lab[p] != lab[m]: raise SystemExit(f'Tor {k}: kein geschlossener Weg')
            b = np.zeros(nb+nn, complex); b[nb+p] += 1; b[nb+m] -= 1; it = [0]
            def zae(r): it[0] += 1
            x, info = spl.gmres(O, b, M=M, tol=tol, restart=80, maxiter=6, callback=zae, callback_type='pr_norm')
            self.sol.append(x)
            if zeig or info: print(f'   Tor {k}: {it[0]} Schritte, info {info}, Rest {np.linalg.norm(op(x)-b):.1e}')
            V = x[nb:]
            for q, (pp, mm) in enumerate(tore):
                pp, mm = self.kn[self._wurzel(pp)], self.kn[self._wurzel(mm)]; Zp[q, k] = V[pp] - V[mm]
        return Zp
mm = pcbnew.ToMM
def platine(pfad):
    """Kupfer der Platine als einfache Listen"""
    b = pcbnew.LoadBoard(pfad)
    L = {b.GetLayerID(n): n for n in ('F.Cu','In1.Cu','In2.Cu','B.Cu')}
    D = dict(fps={}, pads=[], tracks=[], vias=[], zones=[])
    for f in b.GetFootprints():
        p = f.GetPosition()
        D['fps'][f.GetReference()] = dict(x=mm(p.x), y=mm(p.y), rot=f.GetOrientationDegrees(), side=b.GetLayerName(f.GetLayer()), fp=f.GetFPIDAsString(), val=f.GetValue())
        for q in f.Pads():
            c = q.GetPosition(); s = q.GetSize()
            lay = [n for i, n in L.items() if q.IsOnLayer(i)]
            polys = {}
            for n in lay:
                ps = pcbnew.SHAPE_POLY_SET()
                q.TransformShapeToPolygon(ps, b.GetLayerID(n), 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                polys[n] = [[(mm(ps.Outline(i).CPoint(k).x), mm(ps.Outline(i).CPoint(k).y)) for k in range(ps.Outline(i).PointCount())] for i in range(ps.OutlineCount())]
            D['pads'].append(dict(ref=f.GetReference(), num=q.GetNumber(), net=q.GetNetname(), x=mm(c.x), y=mm(c.y), sx=mm(s.x), sy=mm(s.y), rot=q.GetOrientationDegrees(), layers=lay, drill=mm(q.GetDrillSize().x), att=int(q.GetAttribute()), polys=polys,
                 paste=q.IsOnLayer(pcbnew.F_Paste), mask=q.IsOnLayer(pcbnew.F_Mask), smargin=q.GetLocalSolderMaskMargin()))
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            c = t.GetPosition()
            D['vias'].append(dict(net=t.GetNetname(), x=mm(c.x), y=mm(c.y), d=mm(t.GetWidth(pcbnew.F_Cu)), h=mm(t.GetDrillValue())))
        else:
            a, e = t.GetStart(), t.GetEnd()
            D['tracks'].append(dict(net=t.GetNetname(), layer=b.GetLayerName(t.GetLayer()), a=(mm(a.x), mm(a.y)), b=(mm(e.x), mm(e.y)), w=mm(t.GetWidth()), cls=t.GetClass()))
    for z in b.Zones():
        for i, n in L.items():
            if z.IsOnLayer(i):
                ko = z.GetIsRuleArea()
                fl = []
                if not ko and z.HasFilledPolysForLayer(i):
                    ps = z.GetFilledPolysList(i)
                    for k in range(ps.OutlineCount()):
                        o = ps.Outline(k)
                        ring = [(mm(o.CPoint(j).x), mm(o.CPoint(j).y)) for j in range(o.PointCount())]
                        holes = [[(mm(ps.Hole(k,h).CPoint(j).x), mm(ps.Hole(k,h).CPoint(j).y)) for j in range(ps.Hole(k,h).PointCount())] for h in range(ps.HoleCount(k))]
                        fl.append((ring, holes))
                ol = z.Outline()
                out_ = [[(mm(ol.Outline(k).CPoint(j).x), mm(ol.Outline(k).CPoint(j).y)) for j in range(ol.Outline(k).PointCount())] for k in range(ol.OutlineCount())]
                D['zones'].append(dict(name=z.GetZoneName(), net=z.GetNetname(), layer=n, prio=z.GetAssignedPriority(), keepout=ko, fill=fl, outline=out_, clr=mm(z.GetLocalClearance() or 0), conn=int(z.GetPadConnection()), minw=mm(z.GetMinThickness())))
    return D


def bau(D, x0, y0, x1, y1, h, ohne=(), rsh_kurz=True, d601=(263.1, 70.7, 269.9, 70.7)):
    P = Platte(D, x0, y0, x1, y1, h, ohne=ohne)
    K = P.knoten; d = h*0.75
    q = lambda n, l, x, y, rx=1.3, ry=1.3: K(n, l, (x-rx, y-ry, x+rx, y+ry))
    T = {}
    cp = P.kurz(*[q('MOTION_BUS_P', 'F.Cu', 218.38, y, .8, 1.4) for y in (38.3, 41.7, 45.1, 48.5)])
    cn = P.kurz(*[q('BATT_N', 'F.Cu', 221.5, y, .9, 1.4) for y in (38.3, 41.7, 45.1, 48.5)])
    r1 = P.kurz(K('MOTION_BUS_P', 'F.Cu', (225.95, 38.3, 231.55, 40.85))); r4 = P.kurz(K('DRIVE_SENSED_P', 'F.Cu', (225.95, 46.35, 231.55, 48.9)))
    if rsh_kurz: P.verbinde(r1, r4)
    qd = P.kurz(K('DRIVE_SENSED_P', 'F.Cu', (222.8, 53.8, 233.6, 61.0))); qs = P.kurz(K('DRIVE_BUS_P', 'F.Cu', (224.6, 62.3, 233.85, 63.9)))
    dk = P.kurz(q('DRIVE_BUS_P', 'F.Cu', d601[0], d601[1], 1.25, 1.65)); da = P.kurz(q('BATT_N', 'F.Cu', d601[2], d601[3], 1.25, 1.65))
    T['C60x'] = (cp, cn); T['Q601'] = (qd, qs); T['D601'] = (dk, da)
    if P.zelle(269, 108): T['J7'] = (P.kurz(q('DRIVE_BUS_P', 'F.Cu', 269, 108)), P.kurz(q('DRIVE_N', 'F.Cu', 269, 102.92)))
    if y1 > 180:
        T['C312'] = (P.kurz(q('MOTION_BUS_P', 'B.Cu', 259.25, 178)), P.kurz(q('CHOPPER_N', 'F.Cu', 259.25, 173)))
        T['C313'] = (P.kurz(q('MOTION_BUS_P', 'B.Cu', 255, 195)), P.kurz(q('CHOPPER_N', 'F.Cu', 255, 190)))
    T['ArmL'] = (P.kurz(K('MOTION_BUS_P', 'F.Cu', (217, 13, 227, 23))), P.kurz(K('ARM_L_N', 'F.Cu', (258, 45, 268, 55))))
    if P.zelle(263, 82): T['ArmR'] = (P.kurz(K('MOTION_BUS_P', 'F.Cu', (247, 13, 257, 23))), P.kurz(K('ARM_R_N', 'F.Cu', (258, 77, 268, 87))))
    # Netzbrücken
    for n, a, b in (('ARM_L_N', (214, 109), (214, 119)), ('ARM_R_N', (252.8, 109), (252.8, 119)), ('DRIVE_N', (153, 138), (163, 138)), ('LIFT_N', (183, 138), (193, 138)), ('CHOPPER_N', (123, 138), (133, 138))):
        if n in P.ids and P.zelle(*a) and P.zelle(*b):
            for l in ('F.Cu', 'B.Cu', 'In1.Cu', 'In2.Cu'):
                try: P.verbinde(P.kurz(q(n, l, *a, 4.5, 4.5)), P.kurz(q('BATT_N', l, *b, 4.5, 4.5)))
                except SystemExit as e: pass
    return P, T
def loopmatrix(P, T, baum, freq):
    """baum: Tore, die kurzgeschlossen sind; übrige werden angeregt"""
    for t in baum: P.verbinde(*T[t])
    P.fertig(); namen = [t for t in T if t not in baum]
    Zm = P.loese([T[t] for t in namen], freq, tol=1e-3)
    return namen, Zm
def probe():
    """Zwei parallele Platten 10 x 50 mm im Abstand der Innenlagen, an einem Ende verbunden: ohne Randfeld 7,07 nH, mit Randfeld rund 5,5 bis 6"""
    f = lambda lage, net: dict(name=net, net=net, layer=lage, prio=0, keepout=False, fill=[([(0, 0), (50, 0), (50, 10), (0, 10)], [])])
    P = Platte(dict(fps={}, pads=[], tracks=[], vias=[], zones=[f('In1.Cu', 'A'), f('In2.Cu', 'B')]), -2, -2, 52, 12, 1.0)
    P.kurz(P.knoten('A', 'In1.Cu', (49, 0, 50, 10)), P.knoten('B', 'In2.Cu', (49, 0, 50, 10)))
    tor = P.kurz(P.knoten('A', 'In1.Cu', (0, 0, 1, 10))), P.kurz(P.knoten('B', 'In2.Cu', (0, 0, 1, 10)))
    P.fertig()
    return P.loese([tor], 1e6)[0, 0].imag / (2 * np.pi * 1e6) * 1e9


def main():
    ordner, ziel, h, f, t0 = sys.argv[1], sys.argv[2], 2.0, 1e6, time.time()
    D = platine(os.path.join(ordner, 'HomeMy_PMU_RevA.kicad_pcb'))
    P, T = bau(D, 84, 9, 280, 217, h)
    K = P.knoten
    q = lambda n, l, x, y, rx=1.3, ry=1.3: K(n, l, (x-rx, y-ry, x+rx, y+ry))
    del T['ArmR']
    T['SRC'] = (P.kurz(q('DRIVE_BUS_P', 'F.Cu', 228.6, 71.0, 1, 1)), P.kurz(q('BATT_N', 'In2.Cu', 218.65, 86, 1.2, 1.2)))
    T['J8'] = (P.kurz(q('DRIVE_BUS_P', 'F.Cu', 269, 134)), P.kurz(q('LIFT_N', 'F.Cu', 269, 128.92)))
    # Motion-Schalter und RSH2 geschlossen
    P.verbinde(P.kurz(q('SYS_BUS_P', 'F.Cu', 120.97, 50.85, 1.3, 2.8)), P.kurz(q('MOTION_SENSED_P', 'F.Cu', 129.03, 50.85, 1.3, 2.8)))
    for y in (35, 70):
        P.verbinde(P.kurz(K('MOTION_SENSED_P', 'F.Cu', (151.4, y-5.4, 158.6, y+5.4))), P.kurz(K('MOTION_COMMON', 'F.Cu', (160, y-5.5, 161.5, y+3.5))))
        P.verbinde(P.kurz(K('MOTION_COMMON', 'F.Cu', (178.5, y-3.5, 180.2, y+5.5))), P.kurz(K('MOTION_BUS_P', 'F.Cu', (181.4, y-5.4, 188.6, y+5.4))))
    T['SYS'] = (P.kurz(q('SYS_BUS_P', 'F.Cu', 120.5, 91.1), q('SYS_BUS_P', 'F.Cu', 104.5, 90.7), q('SYS_BUS_P', 'F.Cu', 96.5, 90.7), q('SYS_BUS_P', 'F.Cu', 108, 87.9, 2.4, 0.8)),
                P.kurz(q('BATT_N', 'F.Cu', 120.5, 94.1), q('BATT_N', 'F.Cu', 104.5, 93.7), q('BATT_N', 'F.Cu', 96.5, 93.7), q('BATT_N', 'F.Cu', 108, 84.0, 2.4, 2.4)))
    n, Zm = loopmatrix(P, T, ['C60x', 'D601'], f)
    L, R, kontrolle = Zm.imag / (2 * np.pi * f) * 1e9, Zm.real * 1e3, probe()
    import hashlib
    sha = hashlib.sha256(open(os.path.join(ordner, 'HomeMy_PMU_RevA.kicad_pcb'), 'rb').read()).hexdigest()
    json.dump({'schema': 'homemy.pmu.a5-schleife.v1', 'pcb_sha256': sha, 'raster_mm': h, 'frequenz_hz': f, 'tore': n, 'L_nH': L.round(2).tolist(), 'R_mOhm': R.round(2).tolist(),
               'probe_parallele_platten_nH': round(kontrolle, 2), 'unsicherheit': 0.2}, open(ziel, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(ziel, 'a').write('\n')
    print('Schleife je Tor in nH:', {k: round(L[i, i], 1) for i, k in enumerate(n)}, f'| Probe {kontrolle:.2f} nH | {time.time() - t0:.0f} s')
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    main()
