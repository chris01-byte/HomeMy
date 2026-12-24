"""Build the narrowed bell from the V2 bell in hardware/cad/homemy.step and write it as STEP. No ROS.

    python3 tools/bell_shape/narrow_bell.py hardware/cad/homemy.step hardware/bell

Writes two files into the given folder:
    homemy_glocke_schmal.step             four quarter shells that meet in flat faces, without any joint
    homemy_glocke_schmal_einteilig.step   the same bell in one piece

STEP frame of the assembly, millimetres: x right, y forward, z up, floor at z = -42.

V2 is a rectangle with corner arcs at every height. Depth, wall and service window stay; the sides move inward by
delta(z), and the corners become quarter ellipses with half-axes r - delta across and r along. The shell is built new
from one smooth face per wall section. All joints of V2 are left out: the lap strips at the four upright seams and the
tongue with its support at the upper edge.
"""
import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import BSpline, make_lsq_spline
from scipy.optimize import linprog

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, \
    BRepBuilderAPI_MakeWire, BRepBuilderAPI_Sewing
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.Geom import Geom_BSplineSurface
from OCP.GeomAbs import GeomAbs_BSplineSurface
from OCP.gp import gp_Ax2, gp_Dir, gp_Pln, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.OCP.collections import Array1_double, Array1_int, Array2_gp_Pnt
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_DocumentTool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'arm_body_model'))
from bell_bands import LIMIT  # noqa: E402  the owner's design limit: height above the floor, half-width, metres

FLOOR = 42.0                                # z_floor = z_step + 42
BOTTOM, TOP = 189.0, 475.0                  # lower and upper edge in the STEP frame
NARROW = 175.0                              # half-width at the tower, as in V2
WALL = 3.2                                  # wall, measured level; as in V2
MARGIN = 0.03                               # stay this far below the limit
NAMES = {(-1, 1): 'Glocke_schmal_vorn_links', (1, 1): 'Glocke_schmal_vorn_rechts',
         (-1, -1): 'Glocke_schmal_hinten_links', (1, -1): 'Glocke_schmal_hinten_rechts'}

# Service window and its four screw tabs, read off V2. The window is a prism: |x| <= 130, WINDOW_LOW <= n * p <= WINDOW_HIGH.
WINDOW_HALF, WINDOW_LOW, WINDOW_HIGH = 130.0, 190.0, 330.0
WINDOW_UP = np.array([0.0, 0.3104, 0.9506]) / np.hypot(0.3104, 0.9506)
TAB_AXIS = np.array([0.0, 0.9671, -0.2545]) / np.hypot(0.9671, 0.2545)
TAB_RADIUS, TAB_FILLET, HOLE_RADIUS = 15.0, 3.0, 4.0
# centre of the inner end face, a point on the axis of the hole
TABS = [((130.0, -141.6149, 393.6027), (124.3431, -152.7253, 390.6771)),
        ((-130.0, -141.6149, 393.6027), (-124.3431, -152.7253, 390.6771)),
        ((129.9986, -183.0131, 259.8727), (124.3418, -185.4417, 266.3613)),
        ((-129.9903, -183.0098, 259.8854), (-124.4765, -185.4029, 266.5089))]
HOLE_SHIFT = 0.1                            # V2 drills the holes exactly tangent to the fillet; keep them clear of it


def xyz(p):
    return p.X(), p.Y(), p.Z()


def point(p):
    return gp_Pnt(*map(float, p))


def direction(p):
    return gp_Dir(*map(float, p))


def explore(shape, kind, cast):
    out, e = [], TopExp_Explorer(shape, kind)
    while e.More():
        out.append(cast(e.Current()))
        e.Next()
    return out


def properties(shape, volume=True):
    g = GProp_GProps()
    (BRepGProp.VolumeProperties_s if volume else BRepGProp.SurfaceProperties_s)(shape, g)
    return g.Mass(), np.array(xyz(g.CentreOfMass()))


# --- V2 ---------------------------------------------------------------------------------------------------------------

def read_solids(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != 1:
        raise SystemExit(f'cannot read {path}')
    reader.TransferRoots()
    return explore(reader.OneShape(), TopAbs_SOLID, TopoDS.Solid)


def is_v2_bell(solid):
    mass, c = properties(solid)
    return 250e3 < mass < 400e3 and 250 < c[2] < 400 and abs(c[0]) < 200 and sum(
        BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface for f in explore(solid, TopAbs_FACE, TopoDS.Face)) > 20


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
    t = np.r_[[BOTTOM] * 6, np.linspace(BOTTOM, TOP, 14)[1:-1], [TOP] * 6]
    return [make_lsq_spline(grid, v, t, 5) for v in (side, front, side - start)]


# --- Shape ------------------------------------------------------------------------------------------------------------

def narrowed(half_width):
    """New half-width: below the design limit, only falling towards the top, one turning point, and a curvature that goes
    up and down as little as possible: no waves in the wall. Linear program over the coefficients of a spline, the
    largest third derivative and its absolute value per height."""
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
    fixed[0, 0] = fixed[1, -1] = 1                                  # V2's width at the bottom, the tower's at the top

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
    spare, less = np.interp(g, lz, lw)[limited] - new(g[limited]), half_width(g) - new(g)
    print(f'new half-width: {spare.min():.2f} to {spare.max():.2f} mm below the limit, up to {less.max():.1f} mm less than '
          f'V2 at {g[less.argmax()] + FLOOR:.0f} mm above the floor')
    return new


class Shape:
    """Wall sections of the first quadrant as functions of a way u in 0..1 and the height z, outside or `depth` inside."""

    def __init__(self, v2_width, v2_depth, v2_radius, width):
        self.v2_width, self.hy, self.r, self.w = v2_width, v2_depth, v2_radius, width

    def _parts(self, z, depth):
        hx, hy, r, w = self.v2_width(z), self.hy(z), self.r(z), self.w(z)
        # the narrowed side is steeper: keep the wall as thick as in V2, measured square to its face
        q = np.sqrt((1 + self.w(z, 1) ** 2) / (1 + self.v2_width(z, 1) ** 2))
        s = np.clip(hx - w, 0, 1)
        q = 1 + (q - 1) * s ** 3 * (10 - 15 * s + 6 * s * s)
        return hx - r, hy - r, r - (hx - w), r, hy, w, depth * (q - 1), depth

    def front(self, u, z, depth):
        cx, _, _, _, hy, _, _, t = self._parts(z, depth)
        return cx * u, hy - t

    def corner(self, u, z, depth):
        cx, cy, a, b, _, _, extra, t = self._parts(z, depth)
        s, c = np.sin(u * math.pi / 2), np.cos(u * math.pi / 2)
        nx, ny = b * s, a * c
        n = np.hypot(nx, ny)
        nx, ny = nx / n, ny / n
        t = t + extra * nx ** 4
        return cx + a * s - t * nx, cy + b * c - t * ny

    def side(self, u, z, depth):
        _, cy, _, _, _, w, extra, t = self._parts(z, depth)
        return w - t - extra, cy * (1 - u)


# --- Solids -----------------------------------------------------------------------------------------------------------

SPANS_Z, SPANS_U = 72, 18


def spline_basis(a, b, spans, degree):
    k = np.r_[[a] * (degree + 1), np.linspace(a, b, spans + 1)[1:-1], [b] * (degree + 1)]
    n = len(k) - degree - 1
    at = np.array([k[i + 1:i + degree + 1].mean() for i in range(n)])
    values, counts = np.unique(k, return_counts=True)
    v, c = Array1_double(1, len(values)), Array1_int(1, len(values))
    for i, (x, y) in enumerate(zip(values, counts)):
        v.SetValue(i + 1, float(x))
        c.SetValue(i + 1, int(y))
    return at, np.linalg.inv(BSpline.design_matrix(np.clip(at, a, b), k, degree).toarray()), k, v, c


def wall_face(section, signs, depth, u_range=(0.0, 1.0), degree=1):
    """One wall section as a face. Every face uses the same heights, so neighbours share their edges exactly."""
    at_z, inv_z, kz, vz, cz = spline_basis(BOTTOM, TOP, SPANS_Z, 3)
    at_u, inv_u, ku, vu, cu = spline_basis(*u_range, SPANS_U if degree > 1 else 1, degree)

    def values(us, zs):
        u, z = np.meshgrid(us, zs, indexing='ij')
        x, y = section(np.abs(u) if section.__name__ == 'front' else u, z, depth)
        if u_range[0] < 0:                                          # a flat wall across the middle of the robot
            x, y = (np.sign(u) * x, y) if section.__name__ == 'front' else (x, np.sign(u) * y)
        return np.stack([signs[0] * x, signs[1] * y, z], axis=-1)
    poles = np.einsum('ij,kl,jlm->ikm', inv_u, inv_z, values(at_u, at_z))
    us, zs = np.linspace(*u_range, 40), np.linspace(BOTTOM, TOP, 200)
    fit = np.einsum('ij,kl,jlm->ikm', BSpline.design_matrix(us, ku, degree).toarray(),
                    BSpline.design_matrix(zs, kz, 3).toarray(), poles)
    error = np.linalg.norm(fit - values(us, zs), axis=2).max()
    if error > 0.002:
        raise SystemExit(f'wall face fits only to {error:.4f} mm')
    array = Array2_gp_Pnt(1, poles.shape[0], 1, poles.shape[1])
    for i in range(poles.shape[0]):
        for j in range(poles.shape[1]):
            array.SetValue(i + 1, j + 1, point(poles[i, j]))
    return BRepBuilderAPI_MakeFace(Geom_BSplineSurface(array, vu, vz, cu, cz, degree, 3), 1e-6).Face()


def closed_solid(faces):
    """Sew the faces, close every open loop with a flat face, and return the solid."""
    sewing = BRepBuilderAPI_Sewing(1e-4)
    for f in faces:
        sewing.Add(f)
    sewing.Perform()
    solid = BRepBuilderAPI_MakeSolid(TopoDS.Shell(explore(sewing.SewedShape(), TopAbs_SHELL, TopoDS.Shell)[0])).Solid()
    return solid.Reversed() if properties(solid)[0] < 0 else solid


def edges_in(faces, axis, value):
    """Boundary edges of the faces that lie in the plane axis = value."""
    out = []
    for f in faces:
        for e in explore(f, TopAbs_EDGE, TopoDS.Edge):
            c = BRepAdaptor_Curve(e)
            p = np.array([xyz(c.Value(t)) for t in np.linspace(c.FirstParameter(), c.LastParameter(), 7)])
            if np.abs(p[:, axis] - value).max() < 1e-6:
                out.append(e)
    return out


def flat_face(faces, axis, value):
    """The flat ring or strip between the inner and outer edges of the wall in the plane axis = value."""
    def with_ends(e):
        c = BRepAdaptor_Curve(e)
        return e, np.array(xyz(c.Value(c.FirstParameter()))), np.array(xyz(c.Value(c.LastParameter())))

    def near(p, q):
        return np.linalg.norm(p - q) < 1e-5
    edges = [with_ends(e) for e in edges_in(faces, axis, value)]
    ends = [p for e in edges for p in e[1:]]
    lonely = [p for p in ends if sum(near(p, q) for q in ends) == 1]
    while lonely:                                                   # a strip: join its open ends across the wall
        p = lonely.pop(0)
        q = lonely.pop(int(np.argmin([np.linalg.norm(q - p) for q in lonely])))
        edges.append((BRepBuilderAPI_MakeEdge(point(p), point(q)).Edge(), p, q))
    normal, loops = np.eye(3)[axis], []
    while edges:                                                    # chain the edges to closed loops
        e, _, end = edges.pop(0)
        wire = BRepBuilderAPI_MakeWire(e)
        while (i := next((i for i, (_, p, q) in enumerate(edges) if near(p, end) or near(q, end)), None)) is not None:
            e, p, q = edges.pop(i)
            end = q if near(p, end) else p
            wire.Add(e)
        loops.append(BRepBuilderAPI_MakeFace(gp_Pln(point(normal * value), direction(normal)), wire.Wire(), True).Face())
    loops.sort(key=lambda f: -abs(properties(f, False)[0]))
    if len(loops) == 1:
        return loops[0]
    return explore(BRepAlgoAPI_Cut(loops[0], loops[1]).Shape(), TopAbs_FACE, TopoDS.Face)[0]


def quarter(shape, sx, sy):
    walls = [wall_face(getattr(shape, name), (sx, sy), depth, degree=3 if name == 'corner' else 1)
             for depth in (0.0, WALL) for name in ('front', 'corner', 'side')]
    return closed_solid(walls + [flat_face(walls, axis, value) for axis, value in ((0, 0.0), (1, 0.0), (2, BOTTOM), (2, TOP))])


def ring(shape, depth):
    """All wall faces at one depth, flat walls in one piece."""
    out = [wall_face(shape.front, (1, sy), depth, (-1.0, 1.0)) for sy in (1, -1)]
    out += [wall_face(across, (sx, 1), depth, (-1.0, 1.0)) for sx in (1, -1) for across in [_side_across(shape)]]
    return out + [wall_face(shape.corner, (sx, sy), depth, degree=3) for sx in (1, -1) for sy in (1, -1)]


def _side_across(shape):
    def side(u, z, depth):
        return shape.side(1 - np.abs(u), z, depth)
    return side


def one_piece(shape):
    outer, inner = ring(shape, 0.0), ring(shape, WALL)
    return closed_solid(outer + inner + [flat_face(outer + inner, 2, v) for v in (BOTTOM, TOP)])


def cavity(shape):
    inner = ring(shape, WALL)
    return closed_solid(inner + [flat_face(inner, 2, v) for v in (BOTTOM, TOP)])


def window_prism():
    across = np.cross(WINDOW_UP, [1.0, 0.0, 0.0])
    corner = np.array([-WINDOW_HALF, 0, 0]) + WINDOW_LOW * WINDOW_UP - 295 * across
    frame = gp_Ax2(point(corner), direction(WINDOW_UP), direction([1, 0, 0]))
    return BRepPrimAPI_MakeBox(frame, 2 * WINDOW_HALF, 70.0, WINDOW_HIGH - WINDOW_LOW).Shape()


def tab(end, hole, hollow):
    """A screw tab: a disc with a rounded inner rim and a hole, cut off where it meets the inside of the wall."""
    end, hole, length = np.array(end), np.array(hole), 14.0
    disc = BRepPrimAPI_MakeCylinder(gp_Ax2(point(end - length * TAB_AXIS), direction(TAB_AXIS)), TAB_RADIUS, length).Shape()
    fillet = BRepFilletAPI_MakeFillet(disc)
    for e in explore(disc, TopAbs_EDGE, TopoDS.Edge):
        c = BRepAdaptor_Curve(e)
        p = np.array([xyz(c.Value(t)) for t in np.linspace(c.FirstParameter(), c.LastParameter(), 5)])
        if np.abs((p - end) @ TAB_AXIS).max() < 1e-6:
            fillet.Add(TAB_FILLET, e)
            break
    in_plane = (end - hole) - (end - hole) @ TAB_AXIS * TAB_AXIS
    start = hole + in_plane / np.linalg.norm(in_plane) * HOLE_SHIFT - 40 * TAB_AXIS
    drill = BRepPrimAPI_MakeCylinder(gp_Ax2(point(start), direction(TAB_AXIS)), HOLE_RADIUS, 80.0).Shape()
    body = BRepAlgoAPI_Common(BRepAlgoAPI_Cut(fillet.Shape(), drill).Shape(), hollow).Shape()
    return max(explore(body, TopAbs_SOLID, TopoDS.Solid), key=lambda s: properties(s)[0])


def with_window(solid, tabs):
    out = BRepAlgoAPI_Cut(solid, window_prism()).Shape()
    for t in tabs:
        out = BRepAlgoAPI_Fuse(out, t).Shape()
    solids = explore(out, TopAbs_SOLID, TopoDS.Solid)
    if len(solids) != 1:
        raise SystemExit(f'expected one solid, got {len(solids)}')
    return solids[0]


# --- Output -----------------------------------------------------------------------------------------------------------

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
    print(f'{path}: {Path(path).stat().st_size / 1e6:.1f} MB')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('assembly', help='hardware/cad/homemy.step (STEP V2)')
    ap.add_argument('folder', type=Path)
    args = ap.parse_args()
    front_left = next(s for s in read_solids(args.assembly) if is_v2_bell(s) and properties(s)[1][0] < 0 < properties(s)[1][1])
    hx, hy, r = outline(front_left)
    shape = Shape(hx, hy, r, narrowed(hx))
    hollow = cavity(shape)
    tabs = [tab(end, hole, hollow) for end, hole in TABS]
    parts = {}
    for (sx, sy), name in NAMES.items():
        parts[name] = quarter(shape, sx, sy)
        if sy < 0:
            parts[name] = with_window(parts[name], [t for t, (end, _) in zip(tabs, TABS) if end[0] * sx > 0])
    whole = {'Glocke_schmal_einteilig': with_window(one_piece(shape), tabs)}
    for name, solid in {**parts, **whole}.items():
        ok = BRepCheck_Analyzer(solid).IsValid()
        print(f'{name}: valid {ok}, {properties(solid)[0] / 1000:.1f} cm3, {len(explore(solid, TopAbs_FACE, TopoDS.Face))} faces')
        if not ok:
            raise SystemExit('invalid solid, nothing written')
    args.folder.mkdir(parents=True, exist_ok=True)
    write_step(parts, args.folder / 'homemy_glocke_schmal.step')
    write_step(whole, args.folder / 'homemy_glocke_schmal_einteilig.step')


if __name__ == '__main__':
    main()
