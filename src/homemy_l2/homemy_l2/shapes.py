"""Boxes and upright cylinders in any orientation: is a point inside, where does a ray hit."""

from dataclasses import dataclass

import numpy as np


@dataclass
class Shape:
    kind: str                   # 'box' (size x, y, z) or 'cylinder' (radius, length along z)
    rotation: np.ndarray
    centre: np.ndarray
    size: np.ndarray

    def inside(self, points, margin=0.0):
        local = (points - self.centre) @ self.rotation
        if self.kind == "box":
            return (np.abs(local) <= self.size / 2 + margin).all(axis=1)
        return ((np.hypot(local[:, 0], local[:, 1]) <= self.size[0] + margin)
                & (np.abs(local[:, 2]) <= self.size[1] / 2 + margin))

    def reach(self):
        """Radius of a ball around the centre that holds the shape."""
        return float(np.linalg.norm(self.size) / 2 if self.kind == "box"
                     else np.hypot(self.size[0], self.size[1] / 2))

    def cast(self, origins, directions):
        """Distance to the first hit from outside, inf without one."""
        o, d = (origins - self.centre) @ self.rotation, directions @ self.rotation
        half = self.size / 2 if self.kind == "box" else np.array([np.inf, np.inf, self.size[1] / 2])
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (-half - o) / d, (half - o) / d
            near, far = np.fmin(a, b), np.fmax(a, b)
            if self.kind == "box":
                near, far = near.max(axis=1), far.min(axis=1)
            else:
                qa = d[:, 0] ** 2 + d[:, 1] ** 2
                qb = o[:, 0] * d[:, 0] + o[:, 1] * d[:, 1]
                qc = o[:, 0] ** 2 + o[:, 1] ** 2 - self.size[0] ** 2
                root = np.sqrt(qb ** 2 - qa * qc)               # nan: passes beside the cylinder
                near = np.maximum(near[:, 2], np.where(qa > 0, (-qb - root) / qa, np.where(qc < 0, -np.inf, np.nan)))
                far = np.minimum(far[:, 2], np.where(qa > 0, (-qb + root) / qa, np.where(qc < 0, np.inf, np.nan)))
            return np.where((near <= far) & (near > 0), near, np.inf)


class Solids:
    """Several shapes plus an optional other scene, for the synthetic L2."""

    def __init__(self, shapes, others=None):
        self.shapes, self.others = list(shapes), others

    def cast(self, origins, directions):
        best = np.full(len(directions), np.inf) if self.others is None \
            else self.others.cast(origins, directions)
        for shape in self.shapes:
            best = np.minimum(best, shape.cast(origins, directions))
        return best
