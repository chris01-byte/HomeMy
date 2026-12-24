"""Tower front segment with an opening for the Unitree L2, and its holder. No ROS.

    python3 tools/l2_mount/l2_halter.py hardware/cad/homemy.step hardware/l2-mount

Coordinates are those of the STEP assembly: x right, y forward, z up, millimetres, floor at z = -42.
"""
import argparse
import math
import re
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import (BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder,
                             BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol)
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Line
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.Message import Message
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader
from OCP.StlAPI import StlAPI_Writer
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.XCAFDoc import XCAFDoc_DocumentTool

FLOOR = 42.0
SEGMENT = 'Shell_mid_straight_column_FRONT'
OUTER, INNER = 137.5, 134.3                 # y of the flat wall, outside and inside

# Pose of the L2, docs/decisions/2026-12-22-l2-in-tower-front.md
TILT = math.radians(20)
SCAN = (0.0, 155.0, 950.0 - FLOOR)
SCAN_HEIGHT = 44.5                          # scan point above the mounting face
AXIS = (0.0, math.cos(TILT), -math.sin(TILT))
UP = (0.0, math.sin(TILT), math.cos(TILT))  # in the mounting face, away from the cable outlet
FACE = tuple(s - SCAN_HEIGHT * a for s, a in zip(SCAN, AXIS))

OPENING_Z, OPENING_R = 956.0 - FLOOR, 43.0
OPENING_CHAMFER = 1.0

FRAME = dict(half_width=64.0, bottom=865.0, top=967.0, thickness=6.0, hole_r=47.0, corner=8.0)
CONTACT = INNER - FRAME['thickness']        # y of the plane between frame and holder
SCREWS = [(x, z) for x in (-52.5, 52.5) for z in (890.0, 950.0)]
INSERT_D, INSERT_DEPTH = 4.0, 7.0           # M3 heat-set insert, as in hardware/gripper/85mm-xl330

PLATE, HALF_WIDTH, HALF_HEIGHT = 5.0, 62.0, 42.0
CHEEK = 43.0                                # inner side of the holder's wedges
L2_CIRCLE_R, L2_ANGLE = 25.5, 22.5          # 4 x M3, max 6 mm deep, manual v1.1 page 8
HOLE_D, HEAD_D, SEAT = 3.3, 7.0, 5.0        # clearance hole, room for the screw head, material under it
VENT_R = 18.0


def solids(shape):
    found, e = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while e.More():
        found.append(TopoDS.Solid(e.Current()))
        e.Next()
    return found


def single(shape):
    clean = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    clean.Build()
    parts = solids(clean.Shape())
    if len(parts) != 1 or not BRepCheck_Analyzer(parts[0]).IsValid():
        raise SystemExit(f'expected one valid solid, got {len(parts)}')
    return parts[0]


def fuse(a, *others):
    for b in others:
        a = BRepAlgoAPI_Fuse(a, b).Shape()
    return a


def cut(a, *others):
    for b in others:
        a = BRepAlgoAPI_Cut(a, b).Shape()
    return a


def box(x0, y0, z0, x1, y1, z1):
    return BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, z0), gp_Pnt(x1, y1, z1)).Shape()


def cylinder(start, direction, radius, length):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*direction)), radius, length).Shape()


def prism_x(points, x0, x1):
    """Polygon in the y-z plane, extruded from x0 to x1."""
    wire = BRepBuilderAPI_MakePolygon()
    for y, z in points:
        wire.Add(gp_Pnt(x0, y, z))
    wire.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire()).Face(), gp_Vec(x1 - x0, 0, 0)).Shape()


def at(x, u, w):
    """Point in the L2's own directions: x sideways, u up in the mounting face, w along the axis."""
    return tuple(f + u * p + w * a + (x if i == 0 else 0) for i, (f, p, a) in enumerate(zip(FACE, UP, AXIS)))


def round_edges(shape, radius, wanted):
    """Fillet all straight edges for which wanted(midpoint, direction) is true."""
    fillet, seen, e = BRepFilletAPI_MakeFillet(shape), [], TopExp_Explorer(shape, TopAbs_EDGE)
    while e.More():
        edge = TopoDS.Edge(e.Current())
        e.Next()
        c = BRepAdaptor_Curve(edge)
        if c.GetType() != GeomAbs_Line or any(edge.IsSame(s) for s in seen):
            continue
        seen.append(edge)
        a, b = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
        mid = [(p + q) / 2 for p, q in ((a.X(), b.X()), (a.Y(), b.Y()), (a.Z(), b.Z()))]
        d = c.Line().Direction()
        if wanted(mid, (d.X(), d.Y(), d.Z())):
            fillet.Add(radius, edge)
    return fillet.Shape()


def tower_segment(original):
    """The V2 front segment with the opening and a frame inside that takes the screws."""
    f = FRAME
    y, t = CONTACT, f['thickness']
    # the lower edge slopes at 45 degrees, so the segment prints upright without support there
    frame = prism_x([(INNER + 0.5, f['bottom'] - t - 0.5), (y, f['bottom']), (y, f['top']), (INNER + 0.5, f['top'])],
                    -f['half_width'], f['half_width'])
    frame = round_edges(frame, f['corner'], lambda m, d: abs(d[1]) > 0.99 and m[2] > f['top'] - 1)
    frame = cut(frame, cylinder((0, y - 1, OPENING_Z), (0, 1, 0), f['hole_r'], INNER - y + 1))
    s = fuse(original, frame)
    s = cut(s, cylinder((0, y - 1, OPENING_Z), (0, 1, 0), OPENING_R, 20),
            BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(0, OUTER - OPENING_CHAMFER, OPENING_Z), gp_Dir(0, 1, 0)),
                                 OPENING_R, OPENING_R + 2 * OPENING_CHAMFER, 2 * OPENING_CHAMFER).Shape())
    return single(cut(s, *[cylinder((x, y, z), (0, 1, 0), INSERT_D / 2, INSERT_DEPTH) for x, z in SCREWS]))


def l2_holes():
    """Holes in the mounting face, seen from behind: the first one 22.5 degrees to the right of the cable."""
    return [(L2_CIRCLE_R * math.sin(a), -L2_CIRCLE_R * math.cos(a))
            for a in (math.radians(L2_ANGLE + 90 * k) for k in range(4))]


def holder():
    """Plate behind the L2 with a wedge on each side; prints on its back without support."""
    def profile(w_front=None):
        back = [at(0, u, -PLATE)[1:] for u in (-HALF_HEIGHT, HALF_HEIGHT)]
        if w_front is None:                 # up to the contact plane
            front = []
            for y, z in (back[1], back[0]):
                k = (CONTACT - y) / AXIS[1]
                front.append((CONTACT, z + k * AXIS[2]))
            return back + front
        return back + [at(0, u, w_front)[1:] for u in (HALF_HEIGHT, -HALF_HEIGHT)]

    body = fuse(prism_x(profile(0.0), -HALF_WIDTH, HALF_WIDTH),
                prism_x(profile(), -HALF_WIDTH, -CHEEK), prism_x(profile(), CHEEK, HALF_WIDTH))
    body = round_edges(body, 5.0, lambda m, d: abs(abs(m[0]) - HALF_WIDTH) < 0.1
                       and abs(d[1] * AXIS[1] + d[2] * AXIS[2]) > 0.99)
    holes = [cylinder(at(x, u, -PLATE - 1), AXIS, HOLE_D / 2, PLATE + 2) for x, u in l2_holes()]
    holes.append(cylinder(at(0, 0, -PLATE - 1), AXIS, VENT_R, PLATE + 2))
    for x, z in SCREWS:
        holes += [cylinder((x, 60, z), (0, 1, 0), HOLE_D / 2, 80),
                  cylinder((x, 60, z), (0, 1, 0), HEAD_D / 2, CONTACT - SEAT - 60)]
    # notch for the cable at the bottom, and two slots beside it for a cable tie
    def slot(x, u, width, height):
        p = BRepBuilderAPI_MakePolygon()
        for dx, du in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.Add(gp_Pnt(*at(x + dx * width / 2, u + du * height / 2, -PLATE - 1)))
        p.Close()
        v = gp_Vec(*AXIS).Multiplied(PLATE + 2)
        return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(p.Wire()).Face(), v).Shape()
    holes += [slot(0, -HALF_HEIGHT, 13, 22), slot(-12, -36.5, 3, 5), slot(12, -36.5, 3, 5)]
    return single(cut(body, *holes))


def revolve(profile):
    """Profile (radius, height above the mounting face) turned around the L2's axis."""
    wire = BRepBuilderAPI_MakePolygon()
    for r, h in profile:
        wire.Add(gp_Pnt(*at(r, 0, h)))
    wire.Close()
    return BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire()).Face(),
                                 gp_Ax1(gp_Pnt(*FACE), gp_Dir(*AXIS))).Shape()


HULL = [(0, 0), (37.5, 0), (37.5, 2), (35.6, 2.2), (35, 24), (34.8, 43), (33.6, 52), (31, 60), (28.5, 65), (0, 65)]


def l2_envelope():
    """Everything the turning head can reach, from the drawing in the manual."""
    return single(revolve(HULL))


def l2_model():
    """The L2 with its cheeks and window, for the assembly only."""
    low = revolve([(0, 0), (37.5, 0), (37.5, 2), (35.6, 2.2), (35, 24), (34.8, 36), (33.5, 38), (0, 38)])
    # the hull ends 1 mm higher here, so that it does not touch the cheeks tangentially
    head = BRepAlgoAPI_Common(revolve(HULL[:-2] + [(28.0, 66), (0, 66)]), cylinder(at(-40, 0, SCAN_HEIGHT), (1, 0, 0), 20.5, 80)).Shape()
    head = cut(head, box(-16, 100, 860, 16, 200, 1000))
    return single(fuse(low, head, cylinder(at(-16.5, 0, SCAN_HEIGHT), (1, 0, 0), 17.2, 33)))


def read_segment(path):
    doc = TDocStd_Document(TCollection_ExtendedString('homemy'))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    if reader.ReadFile(str(path)) != 1:
        raise SystemExit(f'cannot read {path}; run git lfs pull')
    reader.Transfer(doc)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())

    def name(label):
        a = TDataStd_Name()
        return a.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), a) else ''

    def walk(label, place, names):
        if tool.IsReference_s(label):
            target = TDF_Label()
            tool.GetReferredShape_s(label, target)
            yield from walk(target, place * tool.GetLocation_s(label), names + name(label) + name(target))
        elif tool.IsAssembly_s(label):
            children = Sequence_TDF_Label()
            tool.GetComponents_s(label, children)
            for i in range(1, children.Length() + 1):
                yield from walk(children.Value(i), place, names)
        elif SEGMENT in names:
            yield from solids(tool.GetShape_s(label).Moved(place))

    roots = Sequence_TDF_Label()
    tool.GetFreeShapes(roots)
    found = [s for i in range(1, roots.Length() + 1) for s in walk(roots.Value(i), TopLoc_Location(), '')]
    if len(found) != 1:
        raise SystemExit(f'expected one solid named {SEGMENT}, found {len(found)}')
    return found[0]


def write_step(parts, path):
    doc = TDocStd_Document(TCollection_ExtendedString('l2-mount'))
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    for name, solid in parts.items():
        TDataStd_Name.Set_s(tool.AddShape(solid, False), TCollection_ExtendedString(name))
    writer = STEPCAFControl_Writer()
    writer.SetNameMode(True)
    writer.Transfer(doc, STEPControl_AsIs)
    writer.Write(str(path))
    text = Path(path).read_text(encoding='utf-8')
    text = re.sub(r"FILE_NAME\('[^']*','[^']*'", f"FILE_NAME('{Path(path).name}',''", text, count=1)
    Path(path).write_text(text, encoding='utf-8')


def read_step(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != 1:
        raise SystemExit(f'cannot read {path}')
    reader.TransferRoots()
    return solids(reader.OneShape())


def bounds(shape):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b)
    lo, hi = b.CornerMin(), b.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def on_bed(shape, down):
    """Turn the shape so that the direction down points to the print bed, and put it at the origin."""
    t = gp_Trsf()
    t.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*(-d for d in down)), gp_Dir(1, 0, 0)))
    s = BRepBuilderAPI_Transform(shape, t, True).Shape()
    lo, _ = bounds(s)
    m = gp_Trsf()
    m.SetTranslation(gp_Vec(*(-v for v in lo)))
    return BRepBuilderAPI_Transform(s, m, True).Shape()


def write_stl(shape, path):
    BRepMesh_IncrementalMesh(shape, 0.02, False, 0.1, True)
    writer = StlAPI_Writer()
    writer.ASCIIMode = False
    writer.Write(shape, str(path))


def volume(shape):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass() / 1000


def moved(shape, y):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(0, y, 0))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def distance(a, b):
    return BRepExtrema_DistShapeShape(a, b).Value()


def overlap(a, b):
    return volume(BRepAlgoAPI_Common(a, b).Shape())


def check(segment, bracket, original):
    """Checks on the files as read back. Returns the failures."""
    envelope, failures = l2_envelope(), []

    def expect(text, value, low, high=math.inf):
        ok = low <= value <= high
        print(f'  {"ok  " if ok else "FAIL"} {text}: {value:.2f}')
        if not ok:
            failures.append(text)

    print('checks, millimetres:')
    expect('L2 to the opening, mounted', distance(envelope, segment), 2.5)
    expect('L2 and holder to the segment while sliding in, smallest of 14 positions',
           min(distance(moved(envelope, -5 * k), segment) for k in range(1, 15)), 2.5)
    expect('L2 to the holder beside the mounting face',
           distance(moved(BRepAlgoAPI_Common(envelope, box(-60, 0, 0, 60, 300, 2000)).Shape(), 0),
                    BRepAlgoAPI_Common(bracket, box(CHEEK - 0.5, 0, 0, 99, 300, 2000)).Shape()), 5.0)
    expect('overlap of L2 and holder (cm3)', overlap(envelope, bracket), 0, 1e-6)
    expect('overlap of holder and segment (cm3)', overlap(bracket, segment), 0, 1e-6)
    expect('gap between holder and frame', distance(bracket, segment), 0, 1e-6)
    expect('material in front of the inserts', OUTER - CONTACT - INSERT_DEPTH, 2.0)
    expect('screw depth in the L2 with M3x10', 10 - PLATE, 4.0, 6.0)
    expect('screw depth in the insert with M3x10', 10 - SEAT, 4.0, INSERT_DEPTH)
    lo, hi = bounds(segment)
    lo0, hi0 = bounds(original)
    expect('change of the outer size of the segment', max(abs(a - b) for a, b in zip(lo + hi, lo0 + hi0)), 0, 0.01)
    for part, name in ((segment, 'segment'), (bracket, 'holder')):
        expect(f'{name} is one valid solid', float(BRepCheck_Analyzer(part).IsValid()), 1)
    return failures


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('assembly', type=Path, help='hardware/cad/homemy.step (STEP V2, Git LFS)')
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    step, stl = args.output / 'Druckteile_STEP', args.output / 'Druckteile_STL'
    for folder in (step, stl):
        folder.mkdir(parents=True, exist_ok=True)

    Message.DefaultMessenger_s().ChangePrinters().Clear()
    original = read_segment(args.assembly)
    segment, bracket = tower_segment(original), holder()
    f = FRAME
    sample = single(BRepAlgoAPI_Common(segment, box(-f['half_width'] - 4, 100, f['bottom'] - 12,
                                                    f['half_width'] + 4, 200, 975)).Shape())
    write_step({'Turmsegment_vorn_L2': segment}, step / '01_Turmsegment_vorn_L2_1x.step')
    write_step({'L2_Halter': bracket}, step / '02_L2_Halter_1x.step')
    write_step({'Turmsegment_vorn_L2': segment, 'L2_Halter': bracket, 'L2_Modell_Handbuch': l2_model()},
               args.output / 'L2_Turm_Baugruppe.step')
    write_stl(on_bed(segment, (0, 0, -1)), stl / '01_Turmsegment_vorn_L2_1x.stl')
    write_stl(on_bed(bracket, tuple(-a for a in AXIS)), stl / '02_L2_Halter_1x.stl')
    write_stl(on_bed(sample, (0, 1, 0)), stl / '00_Probestueck_Oeffnung.stl')

    for solid in read_step(args.output / 'L2_Turm_Baugruppe.step'):
        if not BRepCheck_Analyzer(solid).IsValid():
            raise SystemExit('invalid solid in the assembly')
    [segment] = read_step(step / '01_Turmsegment_vorn_L2_1x.step')
    [bracket] = read_step(step / '02_L2_Halter_1x.step')
    print(f'segment {volume(original):.0f} -> {volume(segment):.0f} cm3, holder {volume(bracket):.0f} cm3, '
          f'sample {volume(sample):.0f} cm3')
    if check(segment, bracket, original):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
