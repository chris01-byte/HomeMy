"""Abtastmuster von Unitree L2 und L1 PM und Haushaltsszenen. Ohne ROS.

Beide drehen einen Kopf um ihre Achse und lenken den Strahl mit einem schnellen Spiegel in einer
Ebene durch die Achse ab: von einer Seite über die Achse zur anderen. Zahlen aus den Unterlagen von
Unitree: L2 5,55 Hz Kopf, 216 Hz Spiegel, 64 000 gültige Punkte/s, 96° um die Achse; L1 11 Hz,
180 Hz, 21 600 Punkte/s, 90°. Rauschen: Genauigkeit 2 cm, hier als 1 cm Standardabweichung.
"""
import math
from dataclasses import dataclass
import numpy as np
import trimesh


@dataclass(frozen=True)
class Lidar:
    name: str
    head_hz: float
    sweep_hz: float
    points_s: float
    fov: float
    sigma: float = 0.01
    blind: float = 0.05


L2 = Lidar('L2', 5.55, 216.0, 64000.0, 96.0)
L1 = Lidar('L1 PM', 11.0, 180.0, 21600.0, 90.0)


def frame(axis):
    a = np.asarray(axis, float); a /= np.linalg.norm(a)
    h = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
    x = np.cross(h, a); x /= np.linalg.norm(x)
    return x, np.cross(a, x), a


def rays(lidar, axis, seconds, t0=0.0, rng=None):
    """Richtungen aller Messungen in einem Zeitfenster, im Roboterrahmen."""
    rng = rng or np.random.default_rng()
    n_sweeps = max(1, int(round(lidar.sweep_hz * seconds)))
    per = int(round(lidar.points_s / lidar.sweep_hz))
    phase0 = rng.uniform(0, 2 * math.pi)
    t = t0 + np.arange(n_sweeps) / lidar.sweep_hz
    phi = phase0 + 2 * math.pi * lidar.head_hz * t
    beta = np.radians(np.linspace(-lidar.fov, lidar.fov, per, endpoint=False) + rng.uniform(0, 2 * lidar.fov / per))
    P, B = np.meshgrid(phi, beta, indexing='ij')
    x, y, z = frame(axis)
    d = (np.cos(B)[..., None] * z + np.sin(B)[..., None] * (np.cos(P)[..., None] * x + np.sin(P)[..., None] * y))
    return d.reshape(-1, 3)


def measure(sz, lidar, pos, axis, seconds, rng):
    """Punktwolke mit Rauschen und Treffer-Netz (Index in sz.names)."""
    d = rays(lidar, axis, seconds, rng=rng)
    t, g = sz.cast(pos, d)
    ok = np.isfinite(t) & (t >= lidar.blind)
    r = t[ok] + rng.normal(0, lidar.sigma, ok.sum())
    return pos + d[ok] * r[:, None], g[ok], t[ok]


# ---- Haushaltsszenen im Roboterrahmen: Gegenstand d m vor der Sockelkante (x = 0,20 m)
def box(lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    b = trimesh.creation.box(extents=hi - lo)
    b.apply_translation((lo + hi) / 2)
    return b


def szene(name, d, yaw_deg=0.0, front=0.20):
    """Liste (Teilname, Netz, wichtig). wichtig: der Teil, an dem der Roboter anstoßen würde."""
    x0 = front + d
    parts = []
    if name == 'tisch':                 # Platte 0,75 m, 3 cm, 10 cm Überstand vor den Beinen, Zarge
        parts += [('platte_kante', box((x0, -0.6, 0.72), (x0 + 0.05, 0.6, 0.75)), True),
                  ('platte', box((x0 + 0.05, -0.6, 0.72), (x0 + 0.8, 0.6, 0.75)), False)]
        for bx in (x0 + 0.10, x0 + 0.66):
            for by in (-0.5, 0.46):
                parts.append(('bein', box((bx, by, 0.0), (bx + 0.04, by + 0.04, 0.72)), False))
        parts.append(('zarge', box((x0 + 0.10, -0.5, 0.64), (x0 + 0.12, 0.5, 0.72)), False))
    elif name == 'arbeitsplatte':        # Unterschrank, Sockel 10 cm hoch 6 cm zurück, Platte 0,90 m, 3 cm Überstand
        parts += [('platte_kante', box((x0, -0.8, 0.86), (x0 + 0.05, 0.8, 0.90)), True),
                  ('platte', box((x0 + 0.05, -0.8, 0.86), (x0 + 0.63, 0.8, 0.90)), False),
                  ('front', box((x0 + 0.03, -0.8, 0.10), (x0 + 0.60, 0.8, 0.86)), True),
                  ('sockel', box((x0 + 0.09, -0.8, 0.0), (x0 + 0.60, 0.8, 0.10)), False)]
    elif name == 'wandregal':           # Wand, Brett in 1,00 m, 25 cm tief; unten nur die Wand
        parts += [('brett_kante', box((x0, -0.5, 0.98), (x0 + 0.05, 0.5, 1.00)), True),
                  ('brett', box((x0 + 0.05, -0.5, 0.98), (x0 + 0.25, 0.5, 1.00)), False),
                  ('wand', box((x0 + 0.25, -1.0, 0.0), (x0 + 0.27, 1.0, 2.0)), False)]
    elif name == 'haengeschrank':       # Unterkante 1,20 m, 35 cm tief, vor einer Wand
        parts += [('schrank_kante', box((x0, -0.5, 1.20), (x0 + 0.05, 0.5, 1.90)), True),
                  ('schrank', box((x0 + 0.05, -0.5, 1.20), (x0 + 0.35, 0.5, 1.90)), False),
                  ('wand', box((x0 + 0.35, -1.0, 0.0), (x0 + 0.37, 1.0, 2.2)), False)]
    elif name == 'schublade':           # offene Schublade 0,80 m hoch, 40 cm heraus, Schrank dahinter
        parts += [('schublade_kante', box((x0, -0.25, 0.70), (x0 + 0.05, 0.25, 0.80)), True),
                  ('schublade', box((x0 + 0.05, -0.25, 0.70), (x0 + 0.40, 0.25, 0.80)), False),
                  ('schrank', box((x0 + 0.40, -0.6, 0.0), (x0 + 0.95, 0.6, 0.90)), False)]
    elif name == 'stuhl':               # Sitz 0,45 m, dünne Beine
        parts += [('sitz_kante', box((x0, -0.21, 0.42), (x0 + 0.05, 0.21, 0.45)), True),
                  ('sitz', box((x0 + 0.05, -0.21, 0.42), (x0 + 0.42, 0.21, 0.45)), False),
                  ('lehne', box((x0 + 0.40, -0.21, 0.45), (x0 + 0.42, 0.21, 0.90)), False)]
        for bx in (x0 + 0.01, x0 + 0.39):
            for by in (-0.2, 0.18):
                parts.append(('bein', box((bx, by, 0.0), (bx + 0.02, by + 0.02, 0.42)), False))
    elif name == 'schuh':               # unter der Ebene des STL-27L
        parts += [('schuh', box((x0, -0.05, 0.0), (x0 + 0.28, 0.05, 0.10)), True)]
    elif name == 'kabel':
        c = trimesh.creation.cylinder(radius=0.005, height=1.2, sections=12)
        c.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (1, 0, 0)))
        c.apply_translation((x0, 0, 0.005))
        parts += [('kabel', c, True)]
    else:
        raise ValueError(name)
    parts.append(('boden', box((-3, -3, -0.01), (5, 3, 0.0)), False))
    if yaw_deg:
        rot = trimesh.transformations.rotation_matrix(math.radians(yaw_deg), (0, 0, 1), (x0, 0, 0))
        for _, m, _ in parts[:-1]:
            m.apply_transform(rot)
    return parts
