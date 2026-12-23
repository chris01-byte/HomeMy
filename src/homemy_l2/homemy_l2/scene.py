"""Simple surroundings for the synthetic L2: boxes on a floor.

Everything is in base_footprint: x forward, y left, z up, origin on the floor, metres.
A scene is any object with cast(origins, directions) -> distances (inf: nothing hit), so the
ray caster of tools/lidar_study fits as well.
"""

import numpy as np

from .frames import Pose  # noqa: F401  the scenes are used together with the pose


class Boxes:
    """Axis-aligned boxes (low corner, high corner) and an optional floor at z = 0."""

    def __init__(self, boxes=(), floor=True):
        self.boxes = [(np.array(lo, float), np.array(hi, float)) for lo, hi in boxes]
        self.floor = floor

    def cast(self, origins, directions):
        o, d = np.asarray(origins, float), np.asarray(directions, float)
        with np.errstate(divide="ignore", invalid="ignore"):
            inverse = 1.0 / d
            best = np.full(len(d), np.inf)
            if self.floor:
                t = -o[:, 2] * inverse[:, 2]
                best = np.where((d[:, 2] < 0) & (t > 0), t, best)
            for lo, hi in self.boxes:
                a, b = (lo - o) * inverse, (hi - o) * inverse
                near, far = np.fmin(a, b).max(axis=1), np.fmax(a, b).min(axis=1)
                t = np.where(near > 0, near, far)
                best = np.where((far >= near) & (t > 0) & (t < best), t, best)
        return best


def table(edge_x, height=0.75, thickness=0.03, width=1.2, depth=0.8):
    """Table top whose front edge stands edge_x in front of the robot centre, with four legs."""
    half, under = width / 2, height - thickness
    legs = [((x, y, 0.0), (x + 0.04, y + 0.04, under))
            for x in (edge_x + 0.10, edge_x + depth - 0.14) for y in (0.1 - half, half - 0.14)]
    return [((edge_x, -half, under), (edge_x + depth, half, height))] + legs


def narrow_door(ahead=0.35, width=0.68, handle=True):
    """A door whose leaf stands open by 90 degrees beside the way, to the left, with a handle 5.5 cm in front of it.

    The robot stands in the middle, square to the wall. The last box is the handle on the side of the way.
    """
    half, wall = width / 2, 0.10
    boxes = [((ahead, half, 0), (ahead + wall, 1.5, 2.5)), ((ahead, -1.5, 0), (ahead + wall, -half, 2.5)),
             ((ahead, -half, 2.0), (ahead + wall, half, 2.5)), ((ahead + wall, half, 0.01), (ahead + wall + 0.73, half + 0.04, 1.99))]
    end = ahead + wall + 0.73
    return boxes + ([((end - 0.18, half - 0.055, 1.04), (end - 0.05, half, 1.06))] if handle else [])


def outline_at(boxes, height, step=0.01):
    """(n, 2) points on the sides of all boxes at this height, as a level LiDAR sees them from everywhere."""
    found = []
    for (x0, y0, z0), (x1, y1, z1) in boxes:
        if z0 <= height <= z1:
            x, y = np.arange(x0, x1 + step / 2, step), np.arange(y0, y1 + step / 2, step)
            found += [np.column_stack([x, np.full(len(x), y0)]), np.column_stack([x, np.full(len(x), y1)]),
                      np.column_stack([np.full(len(y), x0), y]), np.column_stack([np.full(len(y), x1), y])]
    return np.vstack(found) if found else np.empty((0, 2))


def room(front=2.5, side=2.0, back=2.0, height=2.5):
    """Four walls around the robot."""
    return [((front, -side, 0), (front + 0.1, side, height)),
            ((-back - 0.1, -side, 0), (-back, side, height)),
            ((-back, side, 0), (front, side + 0.1, height)),
            ((-back, -side - 0.1, 0), (front, -side, height))]
