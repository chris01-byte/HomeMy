"""Rechenszene für die LiDAR-Studie: HomeMy-Körper aus der STEP, beide Arme, Sensoren. Ohne ROS.

Rahmen base_footprint (ROS): x vorn, y links, z oben, Ursprung auf dem Boden unter der Robotermitte. Meter.
STEP: x rechts, y vorn, z oben, Boden bei z = -42 mm.
"""
import json, math, os, sys
from pathlib import Path
import numpy as np
import trimesh

REPO = Path(__file__).resolve().parents[2]
# Netz aus step_lesen.py und das Arm-Repo; beide liegen nicht in diesem Ordner
HERE = Path(os.environ.get('LIDAR_STUDY_OUT', REPO / 'build' / 'lidar_study'))
ARM = Path(os.environ.get('ROBOTERARM_SRC', REPO.parent / 'roboterarm-robstride' / 'src'))
for p in ('roboterarm_planning', 'roboterarm_kalibrierung', 'roboterarm_description'):
    sys.path.insert(0, str(ARM / p))
FLOOR_STEP = -42.0
SHOULDER_Y = 0.260          # J1-Achse zur Robotermitte (Prüfszene)
J1_HEIGHT = 1.057           # J1-Fuß über dem Boden, Hub oben
POSES = {'ruhe': (0, 0, 0, 0, 0, 0), 'tragen': (0, 0, 0, 90, 90, 0), 'bereit': (0, 35, 0, 90, 90, -20),
         'kamera_vorn': (0, 0, 0, 0, 90, 0)}


def step_to_ros(v):
    v = np.asarray(v, float) / 1000.0
    return np.column_stack([v[:, 1], -v[:, 0], v[:, 2] - FLOOR_STEP / 1000.0])


def body(keep_old_arm=False):
    d = np.load(HERE / 'netz.npz')
    parts = {p['id']: p for p in json.load(open(HERE / 'teile.json'))}
    drop = [i for i, p in parts.items() if 'Arm_rechts_Entwurf' in p['pfad']] if not keep_old_arm else []
    keep = ~np.isin(d['id'], drop)
    m = trimesh.Trimesh(step_to_ros(d['v']), d['f'][keep], process=False)
    m.remove_unreferenced_vertices()
    return m, d['id'][keep], parts


_geo = None
def arm_geometry():
    global _geo
    if _geo is None:
        from roboterarm_kalibrierung import aufbau
        from roboterarm_planning.pruefung import ArmGeometry
        xml = aufbau.urdf()
        _geo = (ArmGeometry(xml, ARM / 'roboterarm_description' / 'meshes' / 'visual'), xml)
    return _geo[0]


_link_meshes = {}
def arm_mesh(q_deg, side='rechts', hub=0.0):
    """Arm in Stellung q (Grad) an der Schulter, rechts oder links (gespiegelt)."""
    geo = arm_geometry()
    names = [f'arm_j{i}' for i in range(1, 7)]
    poses = geo.poses(dict(zip(names, np.radians(q_deg))))
    parts = []
    for link, (r, t) in poses.items():
        stl = ARM / 'roboterarm_description' / 'meshes' / 'visual' / (link.replace('arm_', '') + '.stl')
        if not stl.exists():
            continue
        if stl not in _link_meshes:
            _link_meshes[stl] = trimesh.load(stl, force='mesh')
        m = _link_meshes[stl].copy()
        v = m.vertices @ r.T + t
        parts.append(trimesh.Trimesh(v, m.faces, process=False))
    arm = trimesh.util.concatenate(parts)
    v = arm.vertices + [0.0, -SHOULDER_Y, J1_HEIGHT - hub]
    faces = arm.faces
    if side == 'links':
        v = v * [1, -1, 1]
        faces = faces[:, ::-1]
    return trimesh.Trimesh(v, faces, process=False)


def robot(pose_r='ruhe', pose_l='ruhe', hub=0.0):
    b, _, _ = body()
    return trimesh.util.concatenate([b, arm_mesh(POSES.get(pose_r, pose_r), 'rechts', hub),
                                     arm_mesh(POSES.get(pose_l, pose_l), 'links', hub)])
