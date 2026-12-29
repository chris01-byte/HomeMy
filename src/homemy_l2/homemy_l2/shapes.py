"""Boxes and upright cylinders in any orientation: is a point inside, where does a ray hit."""

import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np


@dataclass(eq=False)
class Shape:
    """Nothing of it may change once it is made. Two of them are equal only if they are the same one, so they can be a key."""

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

    def distance(self, points):
        """Distance of every point to the surface, negative inside."""
        local = np.abs((points - self.centre) @ self.rotation)
        if self.kind == "box":
            over = local - self.size / 2
        else:
            over = np.column_stack([np.hypot(local[:, 0], local[:, 1]) - self.size[0], local[:, 2] - self.size[1] / 2])
        return np.linalg.norm(np.maximum(over, 0), axis=1) + np.minimum(over.max(axis=1), 0)

    @cached_property
    def reach(self):
        """Radius of a ball around the centre that holds the shape."""
        return math.hypot(*self.size) / 2 if self.kind == "box" else math.hypot(self.size[0], self.size[1] / 2)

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
    """Several shapes as a scene for the synthetic L2, optionally in front of another scene."""

    def __init__(self, shapes, others=None):
        self.shapes, self.others = shapes, others
        self.groups = []                                    # all shapes of a kind at once: much faster
        for kind in ("box", "cylinder"):
            some = [s for s in shapes if s.kind == kind]
            if some:
                size = np.array([s.size / 2 if kind == "box" else [s.size[0], s.size[0], s.size[1] / 2] for s in some])
                self.groups.append((kind, np.array([s.rotation for s in some]), np.array([s.centre for s in some]), size,
                                    np.array([s.reach for s in some]) ** 2 * (1 + 1e-9)))
        if len(shapes):                                     # a box around all of them
            self.low = np.min([s.centre - s.reach for s in shapes], axis=0)
            self.high = np.max([s.centre + s.reach for s in shapes], axis=0)

    def holds(self, points, margin=0.0):
        """Mask of the points that lie in one of the shapes, each of them larger by the margin on every side."""
        found = np.zeros(len(points), bool)
        for kind, rotation, centre, half, reach in self.groups:
            apart = (points * points).sum(axis=1)[:, None] - 2 * (points @ centre.T) + (centre * centre).sum(axis=1)
            point, shape = np.nonzero(apart <= (np.sqrt(reach) + 2 * margin) ** 2)
            local = np.abs(np.einsum("nj,njk->nk", points[point] - centre[shape], rotation[shape]))
            if kind == "cylinder":
                local[:, 0] = local[:, 1] = np.hypot(local[:, 0], local[:, 1])
            found[point[(local <= half[shape] + margin).all(axis=1)]] = True
        return found

    def cast(self, origins, directions):
        o, d = np.asarray(origins, float), np.asarray(directions, float)
        best = np.full(len(d), np.inf) if self.others is None else self.others.cast(o, d)
        length = (d * d).sum(axis=1)[:, None]
        for kind, rotation, centre, half, reach in self.groups:
            # Most rays pass most shapes by far: only those that come close enough to the centre are worth the rest.
            way = (d @ centre.T) - (d * o).sum(axis=1)[:, None]
            apart = (o * o).sum(axis=1)[:, None] - 2 * (o @ centre.T) + (centre * centre).sum(axis=1)
            ray, shape = np.nonzero(apart - way * way / length <= reach + 1e-9)
            local = np.einsum("nj,njk->nk", o[ray] - centre[shape], rotation[shape])
            along = np.einsum("nj,njk->nk", d[ray], rotation[shape])
            hits = np.full((len(d), len(centre)), np.inf)
            hits[ray, shape] = _hits(kind, local, along, half[shape])
            best = np.minimum(best, hits.min(axis=1))
        return best


def _hits(kind, o, d, half):
    """Distance of every ray to its shape, in the frame of that shape; the same rule as Shape.cast."""
    with np.errstate(divide="ignore", invalid="ignore"):
        a, b = (-half - o) / d, (half - o) / d
        near, far = np.fmin(a, b), np.fmax(a, b)
        if kind == "box":
            near, far = near.max(axis=1), far.min(axis=1)
        else:
            qa = d[:, 0] ** 2 + d[:, 1] ** 2
            qb = o[:, 0] * d[:, 0] + o[:, 1] * d[:, 1]
            qc = o[:, 0] ** 2 + o[:, 1] ** 2 - half[:, 0] ** 2
            root = np.sqrt(qb ** 2 - qa * qc)                   # nan: passes beside the cylinder
            near = np.maximum(near[:, 2], np.where(qa > 0, (-qb - root) / qa, np.where(qc < 0, -np.inf, np.nan)))
            far = np.minimum(far[:, 2], np.where(qa > 0, (-qb + root) / qa, np.where(qc < 0, np.inf, np.nan)))
        return np.where((near <= far) & (near > 0), near, np.inf)
