"""Was sieht ein 4D-LiDAR an einem Einbauort? Gitter vor dem Roboter, Abschattung durch den eigenen Körper."""
import math
import numpy as np
import trimesh
import welt, strahlen

FOV = 96.0          # Grad um die Achse (90 + 6 im Negativwinkel-Modus)
BLIND = 0.05        # m
FRONT = 0.20        # vorderste Kante des Roboters (Sockel), m vor der Mitte


def axis_of(elev_deg, azim_deg=0.0):
    e, a = math.radians(elev_deg), math.radians(azim_deg)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def visible(sz, pos, axis, pts, fov=FOV):
    d = pts - pos
    dist = np.linalg.norm(d, axis=1)
    u = d / dist[:, None]
    in_fov = (u @ axis) >= math.cos(math.radians(fov)) - 1e-9
    t, _ = sz.cast(pos, u)
    free = t >= dist - 0.01
    return in_fov & free & (dist >= BLIND)


def halfwidth(z):
    """Fahrprofil: halbe Breite des Roboters mit hängenden Armen."""
    return np.where(z < 0.30, 0.25, np.where(z < 1.13, 0.31, 0.18))


def corridor(ys=(-0.31, -0.2, -0.1, 0.0, 0.1, 0.2, 0.31), zs=None, ds=None):
    zs = np.arange(0.02, 1.35, 0.02) if zs is None else zs
    ds = np.arange(0.0, 1.51, 0.02) if ds is None else ds
    Y, Z, D = np.meshgrid(ys, zs, ds, indexing='ij')
    keep = (np.abs(Y) <= halfwidth(Z) + 1e-9) & (Z <= 1.32)
    pts = np.column_stack([FRONT + D[keep], Y[keep], Z[keep]])
    return pts, Y[keep], Z[keep], D[keep]


def kennzahlen(sz, pos, axis, d_stop=0.20):
    pts, Y, Z, D = corridor()
    vis = visible(sz, pos, axis, pts)
    out = {}
    cells = {}
    for y, z, d, v in zip(Y, Z, D, vis):
        cells.setdefault((round(y, 3), round(z, 3)), []).append((d, v))
    seen_far = seen_stop = 0
    blind_cells = []
    for key, lst in cells.items():
        lst.sort()
        ds = np.array([a for a, _ in lst]); vs = np.array([b for _, b in lst])
        far = vs[(ds >= d_stop) & (ds <= 1.5)].any()
        at_stop = vs[np.argmin(np.abs(ds - d_stop))]
        seen_far += far; seen_stop += at_stop
        if not far:
            blind_cells.append(key)
    n = len(cells)
    out['erkannt_irgendwann'] = seen_far / n
    out['sichtbar_bei_stop'] = seen_stop / n
    out['blind'] = blind_cells
    # Boden vor dem Sockel: ab welchem Abstand sichtbar (schlechteste Spur)
    worst = 0.0
    for y in np.arange(-0.25, 0.26, 0.05):
        d = np.arange(0.0, 1.5, 0.01)
        p = np.column_stack([FRONT + d, np.full_like(d, y), np.full_like(d, 0.005)])
        v = visible(sz, pos, axis, p)
        first = d[np.argmax(v)] if v.any() else np.inf
        worst = max(worst, first)
    out['boden_ab'] = worst
    # Tischkante im Stand: Kante 0,25 bis 0,30 m vor der Mitte, 0,75 m hoch, quer 0,4 m
    yk = np.arange(-0.4, 0.41, 0.02)
    best = 0
    for xk in (0.25, 0.30):
        p = np.column_stack([np.full_like(yk, xk), yk, np.full_like(yk, 0.755)])
        best = max(best, visible(sz, pos, axis, p).mean())
    out['kante_im_stand'] = best
    return out
