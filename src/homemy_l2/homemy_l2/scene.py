"""Simple surroundings for the synthetic L2: boxes on a floor, and where the sensor sits.

Everything is in base_footprint: x forward, y left, z up, origin on the floor, metres.
A scene is any object with cast(origins, directions) -> distances (inf: nothing hit), so the
ray caster of tools/lidar_study fits as well.
"""

import math

import numpy as np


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


def room(front=2.5, side=2.0, back=2.0, height=2.5):
    """Four walls around the robot."""
    return [((front, -side, 0), (front + 0.1, side, height)),
            ((-back - 0.1, -side, 0), (-back, side, height)),
            ((-back, side, 0), (front, side + 0.1, height)),
            ((-back, -side - 0.1, 0), (front, -side, height))]


class Pose:
    """Pose of the L2 frame in base_footprint."""

    def __init__(self, rotation, position):
        self.rotation, self.position = np.asarray(rotation, float), np.asarray(position, float)

    def to_base(self, points):
        return np.asarray(points) @ self.rotation.T + self.position

    @classmethod
    def mounted(cls, scan_point=(0.155, 0.0, 0.95), tilt_deg=20.0, scan_height=0.0445):
        """L2 in the opening of the tower front, axis tilt_deg below the horizon, cable outlet downwards.

        scan_point is the optical centre; it sits scan_height above the mounting face.
        """
        c, s = math.cos(math.radians(tilt_deg)), math.sin(math.radians(tilt_deg))
        axis, away_from_cable = np.array([c, 0, -s]), np.array([s, 0, c])
        rotation = np.column_stack([away_from_cable, np.cross(axis, away_from_cable), axis])
        return cls(rotation, np.asarray(scan_point, float) - scan_height * axis)
