"""Kommt ein Arm dem Sensorgehäuse zu nahe? Zufällige Haltungen, feste Haltungen, Arbeitshaltungen am Tisch."""
import json, math, sys
import numpy as np
import welt
sys.path.insert(0, str(welt.ARM / 'roboterarm_nachmessen'))
from faelle import MOUNTS

MARGIN = 0.03
# Gehäuse je Einbauort als Quader im Roboterrahmen (von, bis), aus Lage der Optik und Rumpf
HOUSING = {
    'A Stirn 0,96 m':  ((0.130, -0.045, 0.915), (0.215, 0.045, 1.005)),
    'B Brust 0,85 m':  ((0.130, -0.045, 0.805), (0.215, 0.045, 0.895)),
    'C Kragen 0,45 m': ((0.150, -0.045, 0.405), (0.235, 0.045, 0.495)),
    'D Deck 1,17 m':   ((0.075, -0.045, 1.140), (0.170, 0.045, 1.225)),
}
NAMED = dict(welt.POSES, tragen_am_tisch=(-73, 78, 143, 112, 141, 40))


def arm_points(geo, q_deg, side):
    names = [f'arm_j{i}' for i in range(1, 7)]
    poses = geo.poses(dict(zip(names, np.radians(q_deg))))
    pts = [geo.points[l] @ r.T + t for l, (r, t) in poses.items() if l in geo.points]
    p = np.vstack(pts) + [0.0, -welt.SHOULDER_Y, welt.J1_HEIGHT]
    return p * [1, -1, 1] if side == 'links' else p


def hits(p, box, margin=MARGIN):
    lo, hi = np.array(box[0]) - margin, np.array(box[1]) + margin
    return bool(np.all((p >= lo) & (p <= hi), axis=1).any())


if __name__ == '__main__':
    geo = welt.arm_geometry()
    lim_lo = np.array([-120, 0, -30, -120, -10, -122]); lim_hi = np.array([10, 105, 150, 120, 200, 100])
    rng = np.random.default_rng(0)
    out = {}
    # feste Haltungen
    for name, q in NAMED.items():
        p = np.vstack([arm_points(geo, q, 'rechts'), arm_points(geo, q, 'links')])
        out.setdefault('fest', {})[name] = {m: hits(p, b) for m, b in HOUSING.items()}
    # zufällige Haltungen, ein Arm (der andere ist gespiegelt gleich)
    qs = rng.uniform(lim_lo, lim_hi, (20000, 6))
    count = {m: 0 for m in HOUSING}
    for q in qs:
        p = arm_points(geo, q, 'rechts')
        for m, b in HOUSING.items():
            count[m] += hits(p, b)
    out['zufall'] = {m: c / len(qs) for m, c in count.items()}
    # Arbeitshaltungen am Tisch: Suchblicke und Griffe aus dem Arm-Repo
    from roboterarm_nachmessen import kuenstlich, blick
    from roboterarm_planning import griff
    w = kuenstlich.World(); sc = w.scene
    work = []
    for hx in np.arange(0.06, 0.27, 0.05):
        for hy in np.arange(-0.22, 0.13, 0.05):
            x, y = sc.table_front_x + hx, hy
            q, _ = blick.find_view(w, [x, y, sc.table_top_z + 0.06], blick.FIRST_LOOK, extra=[blick.unknown_volume((x, y), sc.table_top_z)])
            if q is not None: work.append(('suchblick', np.degrees(q)))
            q2, _ = blick.find_view(w, [x, y, sc.table_top_z + 0.05], blick.SECOND_LOOK, start=q)
            if q2 is not None: work.append(('naeher', np.degrees(q2)))
            for g in griff.candidates((x, y), sc.table_top_z + 0.0575)[:7]:
                for target, tag in ((g.position, 'griff'), (g.pre, 'vorgriff')):
                    t = np.eye(4); t[:3, :3] = g.rotation; t[:3, 3] = target
                    qq = w.arm.ik(t, 'grasp', [np.radians(s) for s in blick.SEEDS_DEG])
                    if qq is not None: work.append((tag, np.degrees(qq)))
    n = {m: 0 for m in HOUSING}
    for tag, q in work:
        p = arm_points(geo, q, 'rechts')     # Arm-Rahmen = rechter Arm, Tisch vor ihm
        for m, b in HOUSING.items():
            n[m] += hits(p, b)
    out['arbeit'] = {m: dict(treffer=n[m], von=len(work)) for m in HOUSING}
    json.dump(out, open(sys.argv[1], 'w'), indent=1)
    print(json.dumps(out, indent=1))
