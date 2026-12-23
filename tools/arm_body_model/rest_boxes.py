"""Boxes around each link of both arms hanging in rest, for hardware/arm-body-model/homemy.yaml.

Robot frame (base_footprint), lift at the top, metres. Each box is the link's visual mesh from the
arm repository, enlarged by a margin on every side. Prints YAML lines for the `koerper` list.

    python3 tools/arm_body_model/rest_boxes.py [margin_m]

Needs trimesh and the arm repository next to this one (see tools/lidar_study/welt.py).
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lidar_study'))
import welt  # noqa: E402

MARGIN = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010


def main():
    geo = welt.arm_geometry()
    poses = geo.poses({f'arm_j{i}': 0.0 for i in range(1, 7)})
    for side in ('rechts', 'links'):
        for link, (r, t) in poses.items():
            stl = welt.ARM / 'roboterarm_description' / 'meshes' / 'visual' / (link.replace('arm_', '') + '.stl')
            if not stl.exists():
                continue
            v = trimesh.load(stl, force='mesh').vertices @ r.T + t + [0.0, -welt.SHOULDER_Y, welt.J1_HEIGHT]
            if side == 'links':
                v = v * [1, -1, 1]
            lo, hi = v.min(axis=0) - MARGIN, v.max(axis=0) + MARGIN
            name = f"arm_{side}_{link.replace('arm_', '')}"
            print(f'  - {{name: {name}, von: [{lo[0]:.3f}, {lo[1]:.3f}, {lo[2]:.3f}], '
                  f'bis: [{hi[0]:.3f}, {hi[1]:.3f}, {hi[2]:.3f}], mit_hub: true, gehoert_zu: {side}}}')


if __name__ == '__main__':
    main()
