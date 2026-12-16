"""Ueberhang-Pruefung der Druckteile in Druckorientierung (STL): nach unten zeigende Flaechen ueber dem Bett."""
import glob
import os
import sys

import numpy as np
import trimesh

for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.stl"))):
    m = trimesh.load(f)
    n, a, c = m.face_normals, m.area_faces, m.triangles_center
    down = (n[:, 2] < -0.766) & (c[:, 2] > 0.3)          # steiler als 50 deg Ueberhang, nicht auf dem Bett
    flat = (n[:, 2] < -0.99) & (c[:, 2] > 0.3)
    msg = f"{os.path.basename(f):36s} wasserdicht={m.is_watertight}  Ueberhang>50deg: {a[down].sum():7.1f} mm2, davon waagerecht {a[flat].sum():7.1f} mm2"
    if a[flat].sum() > 1:
        zs = np.round(c[flat][:, 2], 1)
        parts = []
        for z in np.unique(zs):
            sel = flat.copy()
            sel[flat] = zs == z
            pts = m.triangles[sel].reshape(-1, 3)
            ext = pts.max(0) - pts.min(0)
            parts.append(f"z={z:g}: {a[sel].sum():.0f} mm2 ({ext[0]:.1f}x{ext[1]:.1f})")
        msg += "\n      " + "; ".join(parts)
    print(msg)
