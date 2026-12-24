"""Tischkante beim Heranfahren: Abstand, Richtung und Höhe aus einer LiDAR-Punktwolke."""
import json, math, sys
import numpy as np
import welt, strahlen, abtastung as ab
from faelle import MOUNTS, robot_parts

ROBOT_FRONT = 0.20


def schaetzen(pts, rng):
    """Tischebene und Vorderkante. Gibt (Abstand der Kante vor der Mitte bei y=0, Drehung Grad, Höhe) oder None."""
    sel = pts[(pts[:, 2] > 0.4) & (pts[:, 2] < 1.3) & (pts[:, 0] > 0.12) & (np.abs(pts[:, 1]) < 0.7)]
    if len(sel) < 30:
        return None
    best = None
    for _ in range(150):                                   # waagerechte Ebene: die Höhe mit den meisten Punkten
        z0 = sel[rng.integers(len(sel)), 2]
        n = int((np.abs(sel[:, 2] - z0) < 0.015).sum())
        if best is None or n > best[0]:
            best = (n, z0)
    if best[0] < 20:
        return None
    band = sel[np.abs(sel[:, 2] - best[1]) < 0.03]
    z = float(np.median(band[np.abs(band[:, 2] - best[1]) < 0.015, 2]))
    zone = sel[(sel[:, 2] > z - 0.045) & (sel[:, 2] < z + 0.02)]      # Platte und ihre Stirnseite
    xs, ys = [], []
    for y0 in np.arange(-0.6, 0.6, 0.05):
        p = zone[(zone[:, 1] >= y0) & (zone[:, 1] < y0 + 0.05)]
        if len(p) < 3:
            continue
        lo = p[:, 0].min()
        near = p[p[:, 0] < lo + 0.02]
        xs.append(np.median(near[:, 0])); ys.append(y0 + 0.025)
    if len(xs) < 3:
        return None
    xs, ys = np.array(xs), np.array(ys)
    best = None
    for _ in range(100):                                   # robuste Gerade x = a + b y
        i, j = rng.choice(len(xs), 2, replace=False)
        if abs(ys[i] - ys[j]) < 1e-6:
            continue
        b = (xs[j] - xs[i]) / (ys[j] - ys[i]); a = xs[i] - b * ys[i]
        inl = np.abs(xs - (a + b * ys)) < 0.02
        if best is None or inl.sum() > best[0]:
            best = (inl.sum(), inl)
    inl = best[1]
    b, a = np.polyfit(ys[inl], xs[inl], 1) if inl.sum() >= 2 else (0.0, xs.mean())
    return a, math.degrees(math.atan(b)), z


if __name__ == '__main__':
    robot = strahlen.Szene(robot_parts())
    rng = np.random.default_rng(3)
    out = {}
    edges = [0.27, 0.35, 0.5, 0.75, 1.0, 1.5]          # Kante vor der Robotermitte; 0,25 bis 0,30 = Standplatz
    for mount in ('A Stirn 0,96 m', 'B Brust 0,85 m', 'C Kragen 0,45 m', 'D Deck 1,17 m'):
        pos, tilt = MOUNTS[mount]
        axis = np.array([math.cos(math.radians(tilt)), 0, -math.sin(math.radians(tilt))])
        for lidar in (ab.L2, ab.L1):
            for window in (0.1, 0.5):
                key = f'{lidar.name} {mount} {window}s'
                rows = []
                for e in edges:
                    errs = []
                    for yaw in ((0,) if e < 0.4 else (0, 10, -20)):          # schräg stünde der Tisch im Roboter
                        parts = ab.szene('tisch', e - ROBOT_FRONT, yaw_deg=yaw)
                        sz = strahlen.Zwei(robot, [(n, m) for n, m, _ in parts])
                        for _ in range(4):
                            pts, g, _ = ab.measure(sz, lidar, np.array(pos), axis, window, rng)
                            pts = pts[g >= len(robot.names)]       # Eigenfilter über das Körpermodell
                            r = schaetzen(pts, rng)
                            if r is None:
                                errs.append(None); continue
                            a, b, z = r
                            errs.append((a - e, -b - yaw, z - 0.75))      # Kante x = a + b y, Drehung = -atan(b)
                    ok = [x for x in errs if x is not None]
                    rows.append(dict(kante=e, gefunden=len(ok) / len(errs),
                                     abstand_mm=[round(abs(x[0]) * 1000, 1) for x in ok],
                                     richtung_grad=[round(abs(x[1]), 2) for x in ok],
                                     hoehe_mm=[round(x[2] * 1000, 1) for x in ok]))
                out[key] = rows
                worst = [max(r['abstand_mm']) if r['abstand_mm'] else None for r in rows]
                print(key, 'größter Abstandsfehler je Kante (mm):', worst, flush=True)
    json.dump(out, open(sys.argv[1], 'w'))
