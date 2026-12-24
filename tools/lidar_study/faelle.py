"""Haushaltsfälle gegen Einbauorte: ab welchem Abstand sieht der Roboter, woran er anstoßen würde?"""
import json, math, sys
import numpy as np
import trimesh
import welt, strahlen, abtastung as ab

MOUNTS = {   # Name: Lage der Optik (x, y, z), Neigung der Achse nach unten in Grad
    'A Stirn 0,96 m':  ((0.180, 0.0, 0.96), 20),
    'B Brust 0,85 m':  ((0.180, 0.0, 0.85), 15),
    'C Kragen 0,45 m': ((0.200, 0.0, 0.45), -10),
    'D Deck 1,17 m':   ((0.120, 0.0, 1.17), 35),
}
FAELLE = ['tisch', 'arbeitsplatte', 'wandregal', 'haengeschrank', 'schublade', 'stuhl', 'schuh', 'kabel']
DS = np.round(np.arange(0.0, 2.01, 0.05), 3)


def robot_parts(pose='ruhe', hub=0.0):
    body, _, _ = welt.body()
    return [('koerper', body), ('arm_r', welt.arm_mesh(welt.POSES[pose], 'rechts', hub)),
            ('arm_l', welt.arm_mesh(welt.POSES[pose], 'links', hub))]


def lidar_counts(robot, lidar, pos, tilt, fall, window=0.1, runs=3, seed=0, min_z=0.03):
    rng = np.random.default_rng(seed)
    out = []
    axis = np.array([math.cos(math.radians(tilt)), 0.0, -math.sin(math.radians(tilt))])
    for d in DS:
        parts = ab.szene(fall, d)
        sz = strahlen.Zwei(robot, [(n, m) for n, m, _ in parts])
        important = {len(robot.names) + i for i, (_, _, w) in enumerate(parts) if w}
        counts = []
        for _ in range(runs):
            pts, g, _ = ab.measure(sz, lidar, np.array(pos), axis, window, rng)
            # zählt nur, was sich messbar vom Boden abhebt: Rauschen 1 cm, also mehr als 3 cm hoch
            counts.append(int((np.isin(g, list(important)) & (pts[:, 2] > min_z)).sum()))
        out.append(min(counts))
    return out


def stl_sees(fall, d, h=0.15):
    """STL-27L: trifft seine Ebene den wichtigen Teil?"""
    for n, m, w in ab.szene(fall, d):
        if w and m.bounds[0][2] <= h <= m.bounds[1][2]:
            return True
    return False


def oak_sees(robot, fall, d, tilt=20.0, hfov=80.0, vfov=55.0, near=0.35, far=4.0, cam=(0.02, 0.0, 1.24)):
    parts = ab.szene(fall, d)
    sz = strahlen.Zwei(robot, [(n, m) for n, m, _ in parts])
    cam = np.array(cam)
    for i, (n, m, w) in enumerate(parts):
        if not w:
            continue
        p, _ = trimesh.sample.sample_surface(m, 3000, seed=1)
        v = p - cam
        dist = np.linalg.norm(v, axis=1); u = v / dist[:, None]
        t = math.radians(tilt)
        fwd = np.array([math.cos(t), 0, -math.sin(t)]); up = np.array([math.sin(t), 0, math.cos(t)]); left = np.array([0, 1.0, 0])
        a_h = np.degrees(np.arctan2(u @ left, u @ fwd)); a_v = np.degrees(np.arctan2(u @ up, u @ fwd))
        inside = (np.abs(a_h) <= hfov / 2) & (np.abs(a_v) <= vfov / 2) & (dist >= near) & (dist <= far) & ((u @ fwd) > 0)
        if not inside.any():
            continue
        th, g = sz.cast(cam, u[inside])
        if (np.abs(th - dist[inside]) < 0.01).sum() >= 20:
            return True
    return False


if __name__ == '__main__':
    res = {}
    for pose in ('ruhe', 'tragen'):
        robot = strahlen.Szene(robot_parts(pose))
        for fall in FAELLE:
            r = res.setdefault(pose, {}).setdefault(fall, {})
            if pose == 'ruhe':
                r['STL-27L'] = [stl_sees(fall, d) for d in DS]
                r['OAK'] = [oak_sees(robot, fall, d) for d in DS]
            for name, (pos, tilt) in MOUNTS.items():
                for lidar in (ab.L2, ab.L1):
                    for window in (0.1, 0.3):
                        r[f'{lidar.name} {name} {window}s'] = lidar_counts(robot, lidar, pos, tilt, fall, window)
            print(pose, fall, 'fertig', flush=True)
    json.dump(dict(ds=DS.tolist(), res=res), open(sys.argv[1], 'w'))
