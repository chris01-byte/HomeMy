"""Check a bell STEP file against the design limit, the V2 bell and the frame inside. No ROS.

    python3 tools/bell_shape/check_bell.py hardware/bell/homemy_glocke_schmal.step hardware/cad/homemy.step

Reads the written file again, so it also covers the STEP export. Exit code 1 if a check fails.
"""
import sys

import numpy as np
import open3d as o3d
import trimesh

from narrow_bell import (BRep_Tool, BRepAdaptor_Surface, BRepCheck_Analyzer, FLOOR, GeomAbs_BSplineSurface, LIMIT,
                         STEPControl_Reader, TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID, TopLoc_Location,
                         TopoDS, explore, properties, xyz)
from OCP.BRepMesh import BRepMesh_IncrementalMesh

WINDOW = 130.0                      # half-width of the service window


def solids(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(path) != 1:
        raise SystemExit(f'cannot read {path}')
    reader.TransferRoots()
    return explore(reader.OneShape(), TopAbs_SOLID, TopoDS.Solid)


def mesh(solid, linear=0.03, angular=0.1):
    BRepMesh_IncrementalMesh(solid, linear, False, angular, True)
    vertices, faces, n = [], [], 0
    for f in explore(solid, TopAbs_FACE, TopoDS.Face):
        place = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f, place)
        if t is None:
            continue
        move = place.Transformation()
        vertices.append([xyz(t.Node(i + 1).Transformed(move)) for i in range(t.NbNodes())])
        tri = np.array([[t.Triangle(i + 1).Value(k) for k in (1, 2, 3)] for i in range(t.NbTriangles())]) - 1 + n
        faces.append(tri[:, ::-1] if f.Orientation() == TopAbs_REVERSED else tri)
        n += t.NbNodes()
    return trimesh.Trimesh(np.vstack(vertices), np.vstack(faces), process=False)


def scene(m):
    s = o3d.t.geometry.RaycastingScene()
    s.add_triangles(o3d.core.Tensor(m.vertices.astype(np.float32)), o3d.core.Tensor(m.faces.astype(np.uint32)))
    return s


def distance(s, points):
    return s.compute_distance(o3d.core.Tensor(np.asarray(points, np.float32))).numpy()


def is_bell(solid):
    mass, c = properties(solid)
    return 250e3 < mass < 400e3 and 250 < c[2] < 400 and abs(c[0]) < 200 and sum(
        BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface for f in explore(solid, TopAbs_FACE, TopoDS.Face)) > 20


def wall(m):
    """Wall thickness square to the outer face, away from seams, window and tabs."""
    p, i = trimesh.sample.sample_surface(m, 80000, seed=2)
    n = m.face_normals[i]
    keep = (p[:, 0] * n[:, 0] / 250 ** 2 + p[:, 1] * n[:, 1] / 200 ** 2 > 0) & (np.abs(n[:, 2]) < 0.6)
    keep &= (p[:, 2] > 193) & (p[:, 2] < 462) & (np.abs(p[:, 0]) > 14) & (np.abs(p[:, 1]) > 14)
    keep &= ~((p[:, 1] < 0) & (np.abs(p[:, 0]) < 150) & (p[:, 2] > 240) & (p[:, 2] < 415))
    rays = np.hstack([p - 0.02 * n, -n])[keep].astype(np.float32)
    t = scene(m).cast_rays(o3d.core.Tensor(rays))['t_hit'].numpy() + 0.02
    return np.quantile(t[t < 12], [0.01, 0.5, 0.99])


def main():
    failed = []

    def report(ok, text):
        print(('ok    ' if ok else 'FAIL  ') + text)
        if not ok:
            failed.append(text)
    new_solids, assembly = solids(sys.argv[1]), solids(sys.argv[2])
    tolerance = max(BRep_Tool.Tolerance_s(e) for s in new_solids for e in explore(s, TopAbs_EDGE, TopoDS.Edge))
    report(len(new_solids) == 4 and all(BRepCheck_Analyzer(s).IsValid() for s in new_solids) and tolerance < 0.02,
           f'{len(new_solids)} valid solids, edges closed to {tolerance:.4f} mm')
    new = trimesh.util.concatenate([mesh(s) for s in new_solids])
    old = trimesh.util.concatenate([mesh(s) for s in assembly if is_bell(s)])
    heights = np.array([z for z, _ in LIMIT]) * 1000 - FLOOR
    widths = np.array([w for _, w in LIMIT]) * 1000
    rest = []
    for z in np.arange(heights[0] + 0.5, 474, 2.5):
        cut = new.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        rest.append(np.interp(z, heights, widths) - np.abs(np.asarray(cut.vertices)[:, 0]).max())
    report(min(rest) > -0.03, f'design limit: {min(rest):.2f} to {max(rest):.2f} mm to spare per side')
    a, b = wall(old), wall(new)
    report(abs(a[1] - b[1]) < 0.05 and b[0] > a[0] - 0.05,
           f'wall: median {b[1]:.2f} mm (V2 {a[1]:.2f}), thinnest 1 % {b[0]:.2f} mm (V2 {a[0]:.2f})')
    s, v = scene(new), old.vertices
    for name, part in (('upper edge with its tongue', v[:, 2] > 473), ('lower edge', v[:, 2] < 189.01),
                       ('front and rear seams', np.abs(v[:, 0]) < 10)):
        d = distance(s, v[part]).max()
        report(d < 0.05, f'{name}: as in V2 to {d:.3f} mm')
    edge = (v[:, 1] < 0) & (np.abs(np.abs(v[:, 0]) - WINDOW) < 0.02) & (v[:, 2] > 262) & (v[:, 2] < 395)
    d = distance(s, v[edge]).max()
    report(d < 0.7, f'window edge: as in V2 to {d:.2f} mm')
    spare = np.inf
    for solid in assembly:                                          # everything drawn inside the bell
        mass, c = properties(solid)
        if is_bell(solid) or mass < 1000 or not 150 < c[2] < 480 or abs(c[0]) > 240:
            continue
        p = mesh(solid, 1.0, 0.5)
        p = trimesh.remesh.subdivide_to_size(p.vertices, p.faces, 6.0)[0]
        p = p[(p[:, 2] > 189) & (p[:, 2] < 487)]
        inside = len(p) and (np.abs(p[:, 0]) < np.interp(p[:, 2], heights, widths)).all() and np.abs(p[:, 1]).max() < 160
        if inside:
            spare = min(spare, float(distance(s, p).min()))
    report(spare > 5.0, f'frame inside the bell: {spare:.1f} mm to the bell')
    print('Result: ' + (f'{len(failed)} failed' if failed else 'all good'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
