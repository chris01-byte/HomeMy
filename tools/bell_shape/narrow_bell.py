"""Narrow the V2 bell of hardware/cad/homemy.step to its design limit and write it as STEP. No ROS.

    python3 tools/bell_shape/narrow_bell.py hardware/cad/homemy.step hardware/bell/homemy_glocke_schmal.step

STEP frame of the assembly, millimetres: x right, y forward, z up, floor at z = -42.

At every height the V2 bell is a rectangle with corner arcs, and its wall faces end exactly where the arcs begin.
Every point of a V2 part is moved, the topology stays:
  middle, front and rear   stays: service window, seams, tabs
  side walls               move inward by delta(z)
  corners                  quarter ellipse instead of quarter circle, half-axes r - delta across and r along
A point keeps its distance to the outer face and its way along the wall. Up to 133 mm beside the centre it even keeps
its x (window edge at 130 mm, screws at 124 mm); there the wall only follows in depth, at most 0.6 mm.
Faces and edges that do not move are kept as they are in V2.
"""
import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import BSpline, make_lsq_spline
from scipy.optimize import linprog

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Defeaturing
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Geom import Geom_BSplineCurve, Geom_BSplineSurface
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_BSplineSurface, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.OCP.collections import Array1_double, Array1_gp_Pnt, Array1_int, Array2_gp_Pnt
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_SOLID, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import (TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Iterator, TopoDS_Shell, TopoDS_Solid, TopoDS_Vertex,
                        TopoDS_Wire)
from OCP.XCAFDoc import XCAFDoc_DocumentTool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'arm_body_model'))
from bell_bands import LIMIT  # noqa: E402  the owner's design limit: height above the floor, half-width, metres

FLOOR = 42.0                                # z_floor = z_step + 42
BOTTOM, TOP = 189.0, 475.0                  # outer face of the bell in the STEP frame
NARROW = 175.0                              # half-width at the tower, as in V2
MARGIN = 0.03                               # stay this far below the limit
KEEP_X, KEEP_WAY = 133.0, 150.0             # keep x up to here; keep the way along the wall up to here
FACE_TOL, EDGE_TOL = 0.004, 0.002           # allowed error of the new surfaces and curves
NAMES = {(-1, 1): 'Glocke_schmal_vorn_links', (1, 1): 'Glocke_schmal_vorn_rechts',
         (-1, -1): 'Glocke_schmal_hinten_links', (1, -1): 'Glocke_schmal_hinten_rechts'}
GAUSS_X, GAUSS_W = np.polynomial.legendre.leggauss(24)


def xyz(p):
    return p.X(), p.Y(), p.Z()


def explore(shape, kind, cast):
    out, e = [], TopExp_Explorer(shape, kind)
    while e.More():
        out.append(cast(e.Current()))
        e.Next()
    return out


def children(shape):
    out, it = [], TopoDS_Iterator(shape, False)
    while it.More():
        out.append(it.Value())
        it.Next()
    return out


def properties(shape, volume=True):
    g = GProp_GProps()
    (BRepGProp.VolumeProperties_s if volume else BRepGProp.SurfaceProperties_s)(shape, g)
    return g.Mass(), np.array(xyz(g.CentreOfMass()))


# --- V2 parts ---------------------------------------------------------------------------------------------------------

def read_quarters(path):
    """The four quarter shells of the V2 bell, by the signs of x and y of their centre."""
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != 1:
        raise SystemExit(f'cannot read {path}')
    reader.TransferRoots()
    out = {}
    for solid in explore(reader.OneShape(), TopAbs_SOLID, TopoDS.Solid):
        mass, c = properties(solid)
        if not (250e3 < mass < 400e3 and 250 < c[2] < 400 and abs(c[0]) < 200):
            continue
        walls = [f for f in explore(solid, TopAbs_FACE, TopoDS.Face)
                 if BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface]
        if len(walls) > 20:
            out[(int(np.sign(c[0])), int(np.sign(c[1])))] = solid
    if sorted(out) != sorted(NAMES):
        raise SystemExit(f'expected four quarter shells, found {sorted(out)}')
    return out


def redrill_upper_tab(solid, radius=4.0, shift=0.1):
    """V2 drills the screw hole exactly tangent to the edge of the tab. Close the upper one and drill it 0.1 mm further in."""
    def cylinders(r):
        return [(f, a.Cylinder().Axis()) for f in explore(solid, TopAbs_FACE, TopoDS.Face)
                if (a := BRepAdaptor_Surface(f)).GetType() == GeomAbs_Cylinder and abs(a.Cylinder().Radius() - r) < 0.01
                and a.Cylinder().Axis().Location().Z() > 350]
    holes, tabs = cylinders(radius), cylinders(15.0)
    if not holes:
        return solid
    tool = BRepAlgoAPI_Defeaturing()
    tool.SetShape(solid)
    for face, _ in holes:
        tool.AddFaceToRemove(face)
    tool.Build()
    closed = explore(tool.Shape(), TopAbs_SOLID, TopoDS.Solid)[0]
    d, a = np.array(xyz(holes[0][1].Direction())), np.array(xyz(holes[0][1].Location()))
    v = np.array(xyz(tabs[0][1].Location())) - a
    v -= v @ d * d
    start = a + v / np.linalg.norm(v) * shift - 30 * d
    drill = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, start)), gp_Dir(*map(float, d))), radius, 60.0).Shape()
    return explore(BRepAlgoAPI_Cut(closed, drill).Shape(), TopAbs_SOLID, TopoDS.Solid)[0]


# --- Shape ------------------------------------------------------------------------------------------------------------

def knots(n, degree=5):
    return np.r_[[BOTTOM] * (degree + 1), np.linspace(BOTTOM, TOP, n + 1)[1:-1], [TOP] * (degree + 1)]


def outline(quarter):
    """Half-width, half-depth and corner radius of V2 over z, read off the outer wall faces of a front quarter."""
    grid = np.linspace(BOTTOM, TOP, 144)
    side, front, start = [np.full(len(grid), -np.inf) for _ in range(3)]
    for face in explore(quarter, TopAbs_FACE, TopoDS.Face):
        a = BRepAdaptor_Surface(face)
        if a.GetType() != GeomAbs_BSplineSurface or properties(face, False)[0] < 2500:
            continue
        us = np.linspace(a.FirstUParameter(), a.LastUParameter(), 3)
        vs = np.linspace(a.FirstVParameter(), a.LastVParameter(), 160)
        p = np.abs(np.array([[xyz(a.Value(u, v)) for v in vs] for u in us]))
        z = p[1, :, 2]
        order = np.argsort(z)
        inside = (grid >= z.min() - 1e-3) & (grid <= z.max() + 1e-3)

        def at(values):
            return np.where(inside, np.interp(grid, z[order], values[order]), -np.inf)
        if np.ptp(p[:, :, 0], axis=0).max() < 0.01:                 # side wall: x does not change along the way
            side = np.maximum(side, at(p[1, :, 0]))
        elif np.ptp(p[:, :, 1], axis=0).max() < 0.01:               # front wall; it ends where the corner arc begins
            y = at(p[1, :, 1])
            start = np.where(y > front, at(p[:, :, 0].max(axis=0)), start)
            front = np.maximum(front, y)
    t = knots(13)
    return [make_lsq_spline(grid, v, t, 5) for v in (side, front, side - start)]


class Difference:
    """a(z) - b(z) with derivatives; exactly zero towards the top where it falls below 0.1 micrometre."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def __call__(self, z, nu=0):
        d = self.a(z, nu) - self.b(z, nu)
        return np.where((d < 1e-4) & (np.asarray(z) > 300), 0.0, d) if nu == 0 else d


def narrowing(half_width):
    """delta(z) = V2 - new half-width. The new half-width stays below the design limit, only falls towards the top, has a
    single turning point, and its curvature goes up and down as little as possible: no waves in the wall.

    Linear program over the coefficients of a spline, the largest third derivative and its absolute value per height.
    """
    lz, lw = np.array([z for z, _ in LIMIT]) * 1000 - FLOOR, np.array([w for _, w in LIMIT]) * 1000
    straight = lz[np.flatnonzero(lw > NARROW)[-1] + 1]              # from here on the limit is the tower's width
    t = np.r_[[BOTTOM] * 6, np.linspace(BOTTOM, straight, 17)[1:], np.linspace(straight, TOP, 7)[1:-1], [TOP] * 6]
    g = np.linspace(BOTTOM, TOP, 573)
    basis = BSpline(t, np.eye(len(t) - 6), 5)
    b = [basis(g)] + [basis.derivative(k)(g) for k in (1, 2, 3)]
    n, m, limited = b[0].shape[1], len(g), g >= lz[0]
    limit = np.maximum(np.interp(g, lz, lw) - MARGIN, NARROW)

    def row(c, largest=0.0, each=None):
        return np.hstack([c, np.full((len(c), 1), largest), np.zeros((len(c), m)) if each is None else each])
    fixed = np.zeros((2, n))
    fixed[0, 0] = fixed[1, -1] = 1                                  # 250 mm at the bottom, 175 mm at the top

    def solve(turn):
        low, high, each = g < turn, g > turn, np.eye(m)
        rows = [row(b[0][limited]), row(b[1]), row(b[2][low]), row(-b[2][high]), row(b[3], each=-each),
                row(-b[3], each=-each), row(np.zeros((m, n)), -1.0, each)]
        right = np.r_[limit[limited], np.zeros(sum(len(r) for r in rows[1:]))] + 1e-9
        # 1 mm of room on average weighs as much as 0.01 per mm of curvature going up and down
        cost = np.r_[-b[0][limited].mean(axis=0), 500, np.full(m, 100 * (g[1] - g[0]))]
        return linprog(cost, A_ub=np.vstack(rows), b_ub=right, A_eq=row(fixed), b_eq=[float(half_width(BOTTOM)), NARROW],
                       bounds=[(None, None)] * n + [(0, None)] * (m + 1), method='highs')
    best = min((s for s in map(solve, range(290, 331, 5)) if s.success), key=lambda s: s.fun)
    new = BSpline(t, best.x[:n], 5)
    spare = np.interp(g, lz, lw)[limited] - new(g[limited])
    print(f'new half-width: {spare.min():.2f} to {spare.max():.2f} mm below the limit, {spare.mean():.1f} mm on average')
    return Difference(half_width, new)


def step(u):
    u = np.clip(u, 0, 1)
    return u ** 3 * (10 - 15 * u + 6 * u * u)


def arc_length(angle, a, b):
    h = angle / 2
    q = h[:, None] * (1 + GAUSS_X)
    return h * (np.hypot(a[:, None] * np.cos(q), b[:, None] * np.sin(q)) * GAUSS_W).sum(1)


def arc_angle(length, a, b):
    angle = length / np.sqrt((a * a + b * b) / 2)
    for _ in range(12):
        d = (arc_length(angle, a, b) - length) / np.hypot(a * np.cos(angle), b * np.sin(angle))
        angle = np.clip(angle - d, 0, math.pi / 2 + 0.05)
        if np.abs(d).max() < 1e-13:
            break
    return angle


class Narrowing:
    """The movement of every point: call it with an (n, 3) array in the STEP frame."""

    def __init__(self, half_width, half_depth, radius, delta):
        self.hx, self.hy, self.r, self.delta = half_width, half_depth, radius, delta

    def __call__(self, points):
        p = np.atleast_2d(np.asarray(points, float))
        x, y, zc = p[:, 0], p[:, 1], np.clip(p[:, 2], BOTTOM - 2, TOP)   # faces reach a little below the edge
        ax_, ay_ = np.abs(x), np.abs(y)
        hx, hy, r, de = self.hx(zc), self.hy(zc), self.r(zc), self.delta(zc)
        cx, cy = hx - r, hy - r                                     # centre of the corner arc
        moved = np.abs(de) > 1e-9
        side, corner = (ax_ > cx) & (ay_ <= cy) & moved, (ax_ > cx) & (ay_ > cy) & moved
        # the narrowed side is steeper: keep the wall as thick as in V2, measured square to its face
        thick = np.sqrt((1 + (self.hx(zc, 1) - self.delta(zc, 1)) ** 2) / (1 + self.hx(zc, 1) ** 2))
        thick = 1 + (thick - 1) * step(de)                          # starts smoothly where the narrowing starts
        out = p.copy()
        out[side, 0] = (np.sign(x) * (hx - de - (hx - ax_) * thick))[side]
        if corner.any():
            i = corner
            nx, ny = self._corner(ax_[i], ay_[i], r[i], de[i], cx[i], cy[i], thick[i])
            out[i, 0], out[i, 1] = np.sign(x[i]) * nx, np.sign(y[i]) * ny
        return out

    @staticmethod
    def _corner(x, y, r, de, cx, cy, thick):
        dx, dy = x - cx, y - cy
        a, b, way = r - de, r, r * np.arctan2(dx, dy)
        full, new_full = r * math.pi / 2, arc_length(np.full_like(a, math.pi / 2), a, b)
        keep = np.maximum(KEEP_WAY - cx, 0.0)
        angle = arc_angle(way + (new_full - full) * step((way - keep) / (full - keep)), a, b)
        nx, ny = b * np.sin(angle), a * np.cos(angle)
        n = np.hypot(nx, ny)
        nx, ny = nx / n, ny / n
        depth = (r - np.hypot(dx, dy)) * (1 + (thick - 1) * nx ** 4)
        ex, ey = cx + a * np.sin(angle) - depth * nx, cy + b * np.cos(angle) - depth * ny
        w = step((x - KEEP_X) / (KEEP_WAY - KEEP_X))                # near the window: x stays, only the depth follows
        k = np.minimum(dx, 0.98 * a)
        drop = b * np.sqrt(1 - (k / a) ** 2) - np.sqrt(r ** 2 - np.minimum(dx, r) ** 2)
        return x + w * (ex - x), y + w * (ey - y) + (1 - w) * drop


# --- Rebuilding a solid -----------------------------------------------------------------------------------------------

DEGREE = 3


def knot_vector(a, b, n, old=None):
    """n even spans on [a, b]; knots of the old geometry keep their continuity. old: (knots, multiplicities, degree)."""
    inner = {t: 1 for t in np.linspace(a, b, n + 1)[1:-1]}
    for t, m in zip(*old[:2]) if old else ():
        if a + 1e-9 * (b - a) < t < b - 1e-9 * (b - a):
            for q in [q for q in inner if abs(q - t) < 0.35 * (b - a) / n]:
                del inner[q]
            inner[t] = min(DEGREE, max(1, DEGREE - (old[2] - m)))
    middle = [t for t in sorted(inner) for _ in range(inner[t])]
    return np.array([a] * (DEGREE + 1) + middle + [b] * (DEGREE + 1))


def collocation(k):
    n = len(k) - DEGREE - 1
    at = np.clip([k[i + 1:i + DEGREE + 1].mean() for i in range(n)], k[0], k[-1])
    return at, np.linalg.inv(BSpline.design_matrix(at, k, DEGREE).toarray())


def occ_knots(k):
    values, counts = np.unique(k, return_counts=True)
    a, b = Array1_double(1, len(values)), Array1_int(1, len(values))
    for i, (v, c) in enumerate(zip(values, counts)):
        a.SetValue(i + 1, float(v))
        b.SetValue(i + 1, int(c))
    return a, b


def moved_surface(trimmed, whole, move):
    """A surface with the same parameters as the old one, through the moved points. Returns (surface, largest error)."""
    u = [trimmed.FirstUParameter(), trimmed.LastUParameter()]
    v = [trimmed.FirstVParameter(), trimmed.LastVParameter()]
    trim_u, trim_v = tuple(u), tuple(v)
    if not whole.IsUPeriodic():
        d = (u[1] - u[0]) * 0.004
        u = [max(whole.FirstUParameter(), u[0] - d), min(whole.LastUParameter(), u[1] + d)]
    if not whole.IsVPeriodic():
        d = (v[1] - v[0]) * 0.004
        v = [max(whole.FirstVParameter(), v[0] - d), min(whole.LastVParameter(), v[1] + d)]

    def points(us, vs):
        return np.array([[xyz(trimmed.Value(a, b)) for b in vs] for a in us])
    old_u = old_v = None
    if trimmed.GetType() == GeomAbs_BSplineSurface:
        s = trimmed.BSpline()
        old_u = ([s.UKnot(i + 1) for i in range(s.NbUKnots())], [s.UMultiplicity(i + 1) for i in range(s.NbUKnots())],
                 s.UDegree())
        old_v = ([s.VKnot(i + 1) for i in range(s.NbVKnots())], [s.VMultiplicity(i + 1) for i in range(s.NbVKnots())],
                 s.VDegree())

    def fit(nu, nv):
        ku, kv = knot_vector(*u, nu, old_u), knot_vector(*v, nv, old_v)
        (gu, bu), (gv, bv) = collocation(ku), collocation(kv)
        w = points(gu, gv)
        c = np.einsum('ij,kl,jlm->ikm', bu, bv, move(w.reshape(-1, 3)).reshape(w.shape))
        a = np.linspace(max(trim_u[0], u[0]), min(trim_u[1], u[1]), min(3 * nu, 130))
        b = np.linspace(max(trim_v[0], v[0]), min(trim_v[1], v[1]), min(2 * nv, 60))
        want = move(points(a, b).reshape(-1, 3)).reshape(len(a), len(b), 3)
        have = np.einsum('ij,kl,jlm->ikm', BSpline.design_matrix(a, ku, DEGREE).toarray(),
                         BSpline.design_matrix(b, kv, DEGREE).toarray(), c)
        return ku, kv, c, np.linalg.norm(have - want, axis=2).max()
    grid = points(np.linspace(*u, 13), np.linspace(*v, 13))
    lengths = [np.linalg.norm(np.diff(grid, axis=k), axis=2).sum(k).max() for k in (0, 1)]
    nu, nv = (int(np.clip(math.ceil(q / np.clip(q / 8, 0.6, 8.0)), 4, 60)) for q in lengths)
    best = fit(nu, nv)
    while best[3] > FACE_TOL and best[2].shape[0] * best[2].shape[1] < 9000:       # refine where it helps more
        before, more_u, more_v = best[3], fit(int(nu * 1.6) + 1, nv), fit(nu, int(nv * 1.6) + 1)
        if more_u[3] <= more_v[3]:
            nu, best = int(nu * 1.6) + 1, more_u
        else:
            nv, best = int(nv * 1.6) + 1, more_v
        if 0.8 * before < best[3] < 0.02:
            break
    ku, kv, c, error = best
    poles = Array2_gp_Pnt(1, c.shape[0], 1, c.shape[1])
    for i in range(c.shape[0]):
        for j in range(c.shape[1]):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, c[i, j])))
    (a, ma), (b, mb) = occ_knots(ku), occ_knots(kv)
    return Geom_BSplineSurface(poles, a, b, ma, mb, DEGREE, DEGREE), error


def moved_curve(curve, move):
    a, b, old = curve.FirstParameter(), curve.LastParameter(), None

    def points(ts):
        return np.array([xyz(curve.Value(float(t))) for t in ts])
    if curve.GetType() == GeomAbs_BSplineCurve:
        s = curve.BSpline()
        old = ([s.Knot(i + 1) for i in range(s.NbKnots())], [s.Multiplicity(i + 1) for i in range(s.NbKnots())], s.Degree())
    ts = np.linspace(a, b, 401)
    want = move(points(ts))
    length = np.linalg.norm(np.diff(want[::12], axis=0), axis=1).sum()
    n = int(np.clip(math.ceil(length / np.clip(length / 8, 0.4, 5.0)), 4, 60))
    while True:
        k = knot_vector(a, b, n, old)
        at, inverse = collocation(k)
        c = inverse @ move(points(at))
        error = np.linalg.norm(BSpline.design_matrix(ts, k, DEGREE).toarray() @ c - want, axis=1).max()
        if error <= EDGE_TOL or n > 400:
            break
        n = int(n * 1.5) + 1
    poles = Array1_gp_Pnt(1, len(c))
    for i, q in enumerate(c):
        poles.SetValue(i + 1, gp_Pnt(*map(float, q)))
    values, counts = occ_knots(k)
    return Geom_BSplineCurve(poles, values, counts, DEGREE), error


class Rebuild:
    """The same topology with moved geometry. Edges keep their curves in the parameter space of the faces."""

    def __init__(self, move):
        self.move, self.make, self.here = move, BRep_Builder(), TopLoc_Location()
        self.vertices, self.edges, self.error = [], [], 0.0

    @staticmethod
    def _known(table, shape):
        return next((new for old, new in table if old.IsSame(shape)), None)

    def vertex(self, old):
        new = self._known(self.vertices, old)
        if new is None:
            new = TopoDS_Vertex()
            p = self.move([xyz(BRep_Tool.Pnt_s(old))])[0]
            self.make.MakeVertex(new, gp_Pnt(*map(float, p)), max(BRep_Tool.Tolerance_s(old), 1e-6))
            self.vertices.append((old, new))
        return new

    def edge(self, old):
        new = self._known(self.edges, old)
        if new is not None:
            return new
        new, forward = TopoDS_Edge(), TopoDS.Edge(old.Oriented(TopAbs_FORWARD))
        if BRep_Tool.Degenerated_s(old):
            self.make.MakeEdge(new)
            self.make.Degenerated(new, True)
        else:
            c = BRepAdaptor_Curve(forward)
            ends = c.FirstParameter(), c.LastParameter()
            p = np.array([xyz(c.Value(float(t))) for t in np.linspace(*ends, 41)])
            if np.linalg.norm(self.move(p) - p, axis=1).max() < 1e-7:
                curve = BRep_Tool.Curve_s(forward, 0.0, 1.0)
            else:
                curve, error = moved_curve(c, self.move)
                self.error = max(self.error, error)
            self.make.MakeEdge(new, curve, max(BRep_Tool.Tolerance_s(old), 1e-6))
            self.make.Range(new, *ends)
        for v in children(forward):
            self.make.Add(new, self.vertex(TopoDS.Vertex(v)).Oriented(v.Orientation()))
        self.edges.append((old, new))
        return new

    def face(self, old):
        forward = TopoDS.Face(old.Oriented(TopAbs_FORWARD))
        trimmed, whole = BRepAdaptor_Surface(forward, True), BRepAdaptor_Surface(forward, False)
        tolerance, plane = max(BRep_Tool.Tolerance_s(old), 1e-6), trimmed.GetType() == GeomAbs_Plane
        p = np.array([xyz(trimmed.Value(u, v))
                      for u in np.linspace(trimmed.FirstUParameter(), trimmed.LastUParameter(), 9)
                      for v in np.linspace(trimmed.FirstVParameter(), trimmed.LastVParameter(), 9)])
        q = self.move(p)
        keep = np.linalg.norm(q - p, axis=1).max() < 1e-7
        if plane and not keep:                                      # moved within its own plane
            n, o = np.array(xyz(trimmed.Plane().Axis().Direction())), np.array(xyz(trimmed.Plane().Location()))
            keep = np.abs((q - o) @ n).max() < 1e-6
        if keep:
            surface = BRep_Tool.Surface_s(forward)
        else:
            surface, error = moved_surface(trimmed, whole, self.move)
            self.error = max(self.error, error)
        new = TopoDS_Face()
        self.make.MakeFace(new, surface, self.here, tolerance)
        for wire in children(forward):
            if wire.ShapeType() != TopAbs_WIRE:
                continue
            loop, edges = TopoDS_Wire(), [TopoDS.Edge(e) for e in children(wire.Oriented(TopAbs_FORWARD))]
            self.make.MakeWire(loop)
            for e in edges:
                edge = self.edge(e)
                if not (plane and keep):                            # planes need no curves in their parameter space
                    c1 = BRepAdaptor_Curve2d(TopoDS.Edge(e.Oriented(TopAbs_FORWARD)), forward)
                    if any(o.IsSame(e) and o.Orientation() != e.Orientation() for o in edges):      # seam
                        c2 = BRepAdaptor_Curve2d(TopoDS.Edge(e.Oriented(TopAbs_REVERSED)), forward)
                        self.make.UpdateEdge(edge, c1.Curve(), c2.Curve(), surface, self.here, tolerance)
                    else:
                        self.make.UpdateEdge(edge, c1.Curve(), surface, self.here, tolerance)
                    self.make.Range(edge, surface, self.here, c1.FirstParameter(), c1.LastParameter())
                self.make.Add(loop, edge.Oriented(e.Orientation()))
            loop.Closed(True)
            self.make.Add(new, loop.Oriented(wire.Orientation()))
        return new.Oriented(old.Orientation())

    def solid(self, old):
        new = TopoDS_Solid()
        self.make.MakeSolid(new)
        for shell in children(old):
            if shell.ShapeType() != TopAbs_SHELL:
                continue
            s = TopoDS_Shell()
            self.make.MakeShell(s)
            for f in children(shell.Oriented(TopAbs_FORWARD)):
                self.make.Add(s, self.face(TopoDS.Face(f)))
            s.Closed(shell.Closed())
            self.make.Add(new, s.Oriented(shell.Orientation()))
        BRepLib.SameParameter_s(new, 1e-3, True)
        BRepLib.UpdateTolerances_s(new, True)
        return new


def write_step(parts, path):
    doc = TDocStd_Document(TCollection_ExtendedString('bell'))
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    for name, solid in parts.items():
        TDataStd_Name.Set_s(tool.AddShape(solid, False), TCollection_ExtendedString(name))
    writer = STEPCAFControl_Writer()
    writer.SetNameMode(True)
    writer.Transfer(doc, STEPControl_AsIs)
    writer.Write(str(path))
    text = Path(path).read_text(encoding='utf-8')
    text = re.sub(r"FILE_NAME\('[^']*'", f"FILE_NAME('{Path(path).name}'", text, count=1)
    Path(path).write_text(text, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('assembly', help='hardware/cad/homemy.step (STEP V2)')
    ap.add_argument('output')
    args = ap.parse_args()
    quarters = read_quarters(args.assembly)
    hx, hy, r = outline(quarters[(-1, 1)])
    move = Narrowing(hx, hy, r, narrowing(hx))
    z = np.linspace(BOTTOM, TOP, 287)
    print(f'narrowed by up to {move.delta(z).max():.1f} mm per side at {z[move.delta(z).argmax()] + FLOOR:.0f} mm above the '
          f'floor; tightest corner radius {((r(z) - move.delta(z)) ** 2 / r(z)).min():.0f} mm')
    parts = {}
    for key, name in NAMES.items():
        old = redrill_upper_tab(quarters[key]) if key[1] < 0 else quarters[key]
        job = Rebuild(move)
        parts[name] = job.solid(old)
        ok = BRepCheck_Analyzer(parts[name]).IsValid()
        print(f'{name}: valid {ok}, {properties(old)[0] / 1000:.1f} -> {properties(parts[name])[0] / 1000:.1f} cm3, '
              f'largest fitting error {job.error:.4f} mm', flush=True)
        if not ok:
            raise SystemExit('invalid solid, nothing written')
    write_step(parts, args.output)
    print(f'{args.output}: {Path(args.output).stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
