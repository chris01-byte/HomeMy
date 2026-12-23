"""The scan of the STL-27L as a second view: only one height, but all around the robot. No ROS here.

A scan replaces everything it can see at once. In its blind sectors, behind struts and webs of the base, and
behind other obstacles it sees nothing: what was there last is remembered until a ray passes its place.
"""

import math
from dataclasses import dataclass

import numpy as np

from .zones import MIN_POINTS

CELL = 0.03                     # m, one point per cell
SAME = 0.06                     # m along a ray: the same surface, several times the noise
BESIDE = 0.015                  # m beside a ray
WINDOW = 20                     # rays to each side that are looked at
STRAYS = 0.20                   # share of a neighbouring cell's rays below which a cell is only its noise
SCAN_AGE = 0.5                  # s; an older scan does not count at all


@dataclass
class Scan:
    stamp: float                # s
    ranges: np.ndarray          # m, one for every direction of a full turn; NaN: nothing known, inf: free
    angle_min: float            # rad, counter-clockwise from straight ahead
    increment: float
    position: tuple             # (x, y, z) of the scanner in base_footprint
    yaw: float = 0.0            # rad, of its straight ahead in base_footprint


class ScanView:
    """body: outline of the robot; nothing inside can be an obstacle."""

    def __init__(self, body, seen_from, far=1.7, memory=60.0, near=1.2):
        self.body, self.seen_from = body, seen_from
        self.far, self.memory, self.near = far, memory, near        # m, s, m from the robot's centre
        self.stamp, self.where, self.height = None, None, 0.0
        self.points, self.rays, self.at = np.empty((0, 3)), np.empty(0), np.empty(0)
        self.inside = 0                         # rays that ended inside the robot: the mask does not fit

    def fresh(self, stamp):
        return self.stamp is not None and abs(stamp - self.stamp) <= SCAN_AGE

    def update(self, scan, where=None):
        """where: (x, y, yaw) of the robot in a fixed frame at the time of the scan."""
        ranges = np.asarray(scan.ranges, float)
        angles = scan.yaw + scan.angle_min + scan.increment * np.arange(len(ranges))
        px, py, self.height = scan.position
        hit = np.isfinite(ranges) & (ranges > 0.02) & (ranges < self.far + 0.5)
        points = np.column_stack([px + ranges[hit] * np.cos(angles[hit]), py + ranges[hit] * np.sin(angles[hit]),
                                  np.full(hit.sum(), self.height)])
        own = np.zeros(len(points), bool)
        for shape in self.body:
            own |= shape.inside(points, 0.005)
        self.inside = int(own.sum())
        points = points[~own & (np.hypot(points[:, 0], points[:, 1]) < self.far)]
        points, rays = _cells(points)
        at = np.full(len(points), scan.stamp)
        if self.stamp is not None and 0 <= scan.stamp - self.stamp < self.memory and (where is None) == (self.where is None):
            old = self.seen_from(where, self.where, self.points)
            keep = (scan.stamp - self.at < self.memory) & (np.hypot(old[:, 0], old[:, 1]) < self.near)
            keep[keep] = ~self._seen(old[keep], ranges, scan, px, py)
            points, rays, at = np.vstack([points, old[keep]]), np.append(rays, self.rays[keep]), np.append(at, self.at[keep])
            points, rays, at = _best_of_cells(points, rays, at)
        self.stamp, self.where, self.points, self.rays, self.at = scan.stamp, where, points, rays, at

    @staticmethod
    def _seen(points, ranges, scan, px, py):
        """Which of the places does this scan see? It then knows better: the thing is measured again, or gone.

        Half hidden by a blind sector, a thing ends a few rays only. Then what is known of it is worth more.
        """
        x, y = points[:, 0] - px, points[:, 1] - py
        far = np.maximum(np.hypot(x, y), 0.02)
        middle = np.rint((np.arctan2(y, x) - scan.yaw - scan.angle_min) / scan.increment).astype(int)
        steps = np.arange(-WINDOW, WINDOW + 1)
        beside = np.abs(steps) * scan.increment <= np.maximum(BESIDE / far, scan.increment)[:, None]
        around, far = ranges[(middle[:, None] + steps) % len(ranges)], far[:, None]
        with np.errstate(invalid="ignore"):
            through = (beside & (around > far + SAME)).sum(axis=1)
            hidden = (beside & ~(around > far - SAME)).any(axis=1)          # NaN, or something nearer
        return (through >= 2) | ~hidden

    def obstacles(self, stamp, where=None):
        """(n, 3) points as seen from where the robot is now. Two rays make a sure obstacle, one alone may be noise."""
        if not self.fresh(stamp):
            return np.empty((0, 3))
        return np.repeat(self.seen_from(where, self.where, self.points), np.where(self.rays >= 2, MIN_POINTS, 1), axis=0)


def _numbers(points):
    key = np.floor(points[:, :2] / CELL).astype(np.int64) + (1 << 20)
    return (key[:, 0] << 21) | key[:, 1]


def _best_of_cells(points, rays, at):
    """Of every cell the point with the most rays, and when something was last seen in that cell."""
    order = np.argsort(-rays, kind="stable")
    _, first, index = np.unique(_numbers(points[order]), return_index=True, return_inverse=True)
    latest = np.full(len(first), -np.inf)
    np.maximum.at(latest, index, at[order])
    return points[order[first]], rays[order[first]], latest


def _cells(points):
    """(mean, number of rays) of every cell, but for cells that hold only the noise of a surface beside them."""
    if not len(points):
        return points, np.empty(0)
    known, index, counts = np.unique(_numbers(points), return_inverse=True, return_counts=True)
    best = np.zeros(len(known))
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            other = known + (x << 21) + y
            at = np.minimum(np.searchsorted(known, other), len(known) - 1)
            best = np.maximum(best, np.where(known[at] == other, counts[at], 0))
    mean, keep = np.column_stack([np.bincount(index, points[:, i]) / counts for i in range(3)]), counts >= STRAYS * best
    return mean[keep], counts[keep].astype(float)
