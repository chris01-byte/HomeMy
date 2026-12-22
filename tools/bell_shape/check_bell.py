"""Check the bell STEP files against the design limit, the V2 bell and the frame inside. No ROS.

    python3 tools/bell_shape/check_bell.py hardware/bell hardware/cad/homemy.step

Reads both written files again, so it also covers the STEP export. Exit code 1 if a check fails.
"""
import sys
from pathlib import Path

import numpy as np
import open3d as o3d
import trimesh

from narrow_bell import (BOTTOM, BRep_Tool, BRepAdaptor_Surface, BRepAlgoAPI_Common, BRepCheck_Analyzer, FLOOR, LIMIT, TOP,
                         TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopLoc_Location, TopoDS, WINDOW_HALF, WINDOW_HIGH,
                         WINDOW_LOW, WINDOW_UP, explore, is_v2_bell, properties, read_solids, xyz)
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GeomAbs import GeomAbs_Plane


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


def near_window(p, room):
    up = p @ WINDOW_UP
    return (p[:, 1] < 0) & (np.abs(p[:, 0]) < WINDOW_HALF + room) & (up > WINDOW_LOW - room) & (up < WINDOW_HIGH + room)


def wall(m):
    """Wall thickness square to the outer face, everywhere except at the window with its tabs."""
    p, i = trimesh.sample.sample_surface(m, 80000, seed=2)
    n = m.face_normals[i]
    keep = (p[:, 0] * n[:, 0] / 250 ** 2 + p[:, 1] * n[:, 1] / 200 ** 2 > 0) & (np.abs(n[:, 2]) < 0.7)
    keep &= (p[:, 2] > BOTTOM + 4) & (p[:, 2] < TOP - 1) & ~near_window(p, 20)
    rays = np.hstack([p - 0.02 * n, -n])[keep].astype(np.float32)
    t = scene(m).cast_rays(o3d.core.Tensor(rays))['t_hit'].numpy() + 0.02
    return t[t < 12]


def seams_are_flat(solid):
    """The quarter ends exactly in x = 0 and y = 0, and every face there is a plane in that plane."""
    m = mesh(solid)
    sx, sy = np.sign(properties(solid)[1][:2])
    if (m.vertices[:, 0] * sx).min() < -1e-4 or (m.vertices[:, 1] * sy).min() < -1e-4:
        return False
    found = [0.0, 0.0]
    for f in explore(solid, TopAbs_FACE, TopoDS.Face):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Plane:
            n, o = np.abs(xyz(a.Plane().Axis().Direction())), np.array(xyz(a.Plane().Location()))
            for k in (0, 1):
                if n[k] > 1 - 1e-9 and abs(o[k]) < 1e-6:
                    found[k] += properties(f, False)[0]
    # wall times height; up to 6 % more where the side wall is steeper than in V2, less at the window
    full, gap = 3.2 * (TOP - BOTTOM), 3.2 * (WINDOW_HIGH - WINDOW_LOW) * WINDOW_UP[2]
    return full - 1 < found[1] < 1.06 * full and abs(found[0] - (full if sy > 0 else full - gap)) < 10


def main():
    failed = []

    def report(ok, text):
        print(('ok    ' if ok else 'FAIL  ') + text)
        if not ok:
            failed.append(text)
    folder = Path(sys.argv[1])
    parts = read_solids(folder / 'homemy_glocke_schmal.step')
    whole = read_solids(folder / 'homemy_glocke_schmal_einteilig.step')
    assembly = read_solids(sys.argv[2])
    tolerance = max(BRep_Tool.Tolerance_s(e) for s in parts + whole for e in explore(s, TopAbs_EDGE, TopoDS.Edge))
    report(len(parts) == 4 and len(whole) == 1 and all(BRepCheck_Analyzer(s).IsValid() for s in parts + whole)
           and tolerance < 0.01, f'{len(parts)} quarters and {len(whole)} whole bell, valid, edges closed to {tolerance:.4f} mm')
    volume = [sum(properties(s)[0] for s in k) for k in (parts, whole)]
    overlap = sum(abs(properties(BRepAlgoAPI_Common(a, b).Shape())[0]) for i, a in enumerate(parts) for b in parts[i + 1:])
    report(abs(volume[0] - volume[1]) < 100 and overlap < 1,
           f'quarters together make the whole bell ({volume[1] / 1000:.1f} cm3, {abs(volume[0] - volume[1]) / 1000:.3f} cm3 apart), '
           f'overlap {overlap:.2f} mm3')
    report(all(seams_are_flat(s) for s in parts), 'seams are flat faces in x = 0 and y = 0, nothing sticks out')
    new = mesh(whole[0])
    report(abs(new.bounds[0][2] - BOTTOM) < 1e-3 and abs(new.bounds[1][2] - TOP) < 1e-3,
           f'flat lower and upper edge, {BOTTOM + FLOOR:.0f} and {TOP + FLOOR:.0f} mm above the floor')
    heights = np.array([z for z, _ in LIMIT]) * 1000 - FLOOR
    widths = np.array([w for _, w in LIMIT]) * 1000
    rest = []
    for z in np.arange(heights[0] + 0.5, 474, 2.5):
        cut = new.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        rest.append(np.interp(z, heights, widths) - np.abs(np.asarray(cut.vertices)[:, 0]).max())
    report(min(rest) > -0.03, f'design limit: {min(rest):.2f} to {max(rest):.2f} mm to spare per side')
    t = wall(new)
    report(t.min() > 2.8 and t.max() < 3.3, f'wall square to its face: {t.min():.2f} to {t.max():.2f} mm, median {np.median(t):.2f}')
    old = trimesh.util.concatenate([mesh(s) for s in assembly if is_v2_bell(s)])
    s, v = scene(new), old.vertices
    edge = (v[:, 1] < 0) & (np.abs(np.abs(v[:, 0]) - WINDOW_HALF) < 0.02) & (v[:, 2] > 262) & (v[:, 2] < 395)
    d = distance(s, v[edge]).max()
    report(d < 0.8, f'window edge: as in V2 to {d:.2f} mm, the V2 cover fits')
    spare = np.inf
    for solid in assembly:                                          # everything drawn inside the bell
        mass, c = properties(solid)
        if is_v2_bell(solid) or mass < 1000 or not 150 < c[2] < 480 or abs(c[0]) > 240:
            continue
        p = mesh(solid, 1.0, 0.5)
        p = trimesh.remesh.subdivide_to_size(p.vertices, p.faces, 6.0)[0]
        p = p[(p[:, 2] > BOTTOM) & (p[:, 2] < TOP)]
        if len(p) and (np.abs(p[:, 0]) < np.interp(p[:, 2], heights, widths)).all() and np.abs(p[:, 1]).max() < 160:
            spare = min(spare, float(distance(s, p).min()))
    report(spare > 5.0, f'frame inside the bell: {spare:.1f} mm to the bell')
    print('Result: ' + (f'{len(failed)} failed' if failed else 'all good'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
