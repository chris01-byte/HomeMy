"""Bilder der Einbauorte für die Optik."""
import math, sys
import numpy as np
import trimesh
import welt, bild
from faelle import MOUNTS

GREY, ARM, DARK, WIN, RING, OAK = (0.84, 0.85, 0.87), (0.58, 0.60, 0.64), (0.13, 0.13, 0.14), (0.30, 0.32, 0.36), (0.70, 0.71, 0.74), (0.18, 0.18, 0.2)


def l2_housing(pos, tilt_down, ring=True):
    """L2 als Gehäuse (75 x 75 x 40 mm Fuß) mit Kuppel (Ø 60 mm), Achse nach vorn, um tilt nach unten geneigt."""
    base = trimesh.creation.box((0.040, 0.075, 0.075)); base.apply_translation((-0.025, 0, 0))
    dome = trimesh.creation.cylinder(radius=0.030, height=0.028, sections=48)
    dome.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (0, 1, 0))); dome.apply_translation((0.009, 0, 0))
    cap = trimesh.creation.icosphere(subdivisions=3, radius=0.030); cap.apply_scale((0.35, 1, 1)); cap.apply_translation((0.023, 0, 0))
    parts = [(base, DARK), (dome, WIN), (cap, WIN)]
    if ring:
        r = trimesh.creation.annulus(r_min=0.046, r_max=0.060, height=0.012, sections=64)
        r.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (0, 1, 0))); r.apply_translation((-0.040, 0, 0))
        parts.append((r, RING))
    rot = trimesh.transformations.rotation_matrix(math.radians(tilt_down), (0, 1, 0))
    out = []
    for m, c in parts:
        m = m.copy(); m.apply_transform(rot); m.apply_translation(pos); out.append((m, c))
    return out


def scene(mount=None, pose='ruhe'):
    body, ids, parts = welt.body()
    meshes = [(body, GREY), (welt.arm_mesh(welt.POSES[pose], 'rechts'), ARM), (welt.arm_mesh(welt.POSES[pose], 'links'), ARM)]
    if mount:
        pos, tilt = MOUNTS[mount]
        meshes += l2_housing(np.array(pos), tilt)
    return meshes


if __name__ == '__main__':
    out = sys.argv[1]
    names = [None] + list(MOUNTS)
    for i, m in enumerate(names):
        tag = 'heute' if m is None else m.split()[0]
        sc = scene(m)
        bild.render(sc, eye=(2.3, 1.1, 1.55), target=(0, 0, 0.68), path=f'{out}/ansicht_{tag}.png', size=(520, 760), fov=28)
        bild.render(sc, eye=(0.05, 3.2, 0.75), target=(0.05, 0, 0.68), path=f'{out}/seite_{tag}.png', size=(420, 760), fov=27)
        print(tag, flush=True)
