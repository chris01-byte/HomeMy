"""Große Ansichten für den Bericht: heute, A, A mit Visierband, B, C, D."""
import math, sys
import numpy as np
import trimesh
import welt, bild
from ansichten import l2_housing, GREY, ARM, DARK, OAK
from faelle import MOUNTS


def visier(z0=0.905, z1=1.012):
    """Dunkles Band quer über die Front des Turms, 4 mm vor der Hülle."""
    b = trimesh.creation.box((0.006, 0.352, z1 - z0)); b.apply_translation((0.141, 0, (z0 + z1) / 2))
    return [(b, (0.16, 0.17, 0.19))]


def scene(variant):
    body, ids, parts = welt.body()
    m = [(body, GREY), (welt.arm_mesh(welt.POSES['ruhe'], 'rechts'), ARM), (welt.arm_mesh(welt.POSES['ruhe'], 'links'), ARM)]
    if variant == 'heute':
        return m
    if variant == 'A_visier':
        pos, tilt = MOUNTS['A Stirn 0,96 m']
        return m + visier() + l2_housing(np.array(pos) + [-0.012, 0, 0], tilt, ring=False)
    key = {'A': 'A Stirn 0,96 m', 'B': 'B Brust 0,85 m', 'C': 'C Kragen 0,45 m', 'D': 'D Deck 1,17 m'}[variant]
    pos, tilt = MOUNTS[key]
    return m + l2_housing(np.array(pos), tilt)


if __name__ == '__main__':
    out = sys.argv[1]
    for v in ('heute', 'A', 'A_visier', 'B', 'C', 'D'):
        sc = scene(v)
        a = math.radians(25)
        eye = (2.2 * math.cos(a), 2.2 * math.sin(a), 1.60)
        bild.render(sc, eye=eye, target=(0, 0, 0.70), path=f'{out}/gross_{v}.png', size=(760, 1000), fov=34)
        bild.render(sc, eye=(0.55, 0.0, 1.02), target=(0, 0, 0.95), path=f'{out}/nah_{v}.png', size=(700, 520), fov=40) if v.startswith('A') else None
        print(v, flush=True)
