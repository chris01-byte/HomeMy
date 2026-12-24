"""Front edge of a table from an L2 cloud without the robot. No ROS here.

The method comes from tools/lidar_study/kante.py: find the height of the table top, take the
front-most points in strips across, fit a line. Everything is in base_footprint.
"""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from .obstacles import _seen_from

ROUND = 1.5                     # m, radius below which an edge is not taken for a straight one
GAP = 0.3                       # s between two clouds that still belong together
APART = 0.25                    # m between strips of different things; one edge has gaps of up to 0.17 m (simulation)


@dataclass
class EdgeLimits:
    min_height: float = 0.55        # m, table tops to look for; chair seats lie below
    max_height: float = 0.94        # m, just below the L2: from there it sees only undersides
    max_distance: float = 2.0       # m ahead of the robot's centre
    half_width: float = 0.6         # m to each side
    strip: float = 0.05             # m
    min_strips: int = 6             # strips on the line: 30 cm of edge
    min_depth: float = 0.15         # m of table top behind the edge; the frame below a table lies closer
    max_depth: float = 0.40         # m behind the edge that count as table top; further back a wall may stand
    max_residual: float = 0.010     # m between the strips and the line
    max_angle_deg: float = 45.0
    free_half_width: float = 0.40   # m to each side in which nothing may stand in front of the edge
    flat: float = 0.70              # share of the points behind the edge that lie within 1.5 cm of one height
    noise: float = 0.008            # m, smallest error of one strip
    # Systematic part of the errors, from the simulation with the real surfaces
    distance_bias: float = 0.004    # m
    angle_bias_deg: float = 0.4
    height_bias: float = 0.002      # m


@dataclass
class Edge:
    distance: float                 # m ahead of the robot's centre, on its centre line
    angle: float                    # rad; 0: square in front, positive: the edge is turned to the left
    height: float                   # m, top of the table above the floor
    left: float                     # m, ends of the part that was seen
    right: float
    distance_error: float           # standard deviations
    angle_error: float
    height_error: float


class EdgeFinder:
    """The edge from the last clouds together: one alone shows too little of it while the robot drives."""

    def __init__(self, limits=None, clouds=2):
        self.limits, self.clouds = limits or EdgeLimits(), deque(maxlen=clouds)

    def add(self, stamp, points, where, view=None):
        """(edge or None, why) as seen from the robot now, or from another place and direction.

        where, view: (x, y, yaw) in the odometry frame, where None: unknown.
        """
        self.clouds.append((stamp, points, where))
        near = [old for old in self.clouds if old[2] is not None and 0 <= stamp - old[0] < GAP * self.clouds.maxlen]
        if len(near) < self.clouds.maxlen:
            return None, "waiting for clouds and odometry"
        return find_edge(np.vstack([_seen_from(view or where, then, points) for _, points, then in near]), self.limits)


def _top_height(z, half=0.015):
    """Centre of the 3 cm of height that hold most points, and their number."""
    z = np.sort(z)
    counts = np.searchsorted(z, z + 2 * half, side="right") - np.arange(len(z))
    i = int(np.argmax(counts))
    return float(np.median(z[i:i + counts[i]])), int(counts[i])


def _round(x, y):
    """Do the strips lie on a circle around a point behind them, such as the edge of a round table?"""
    on = np.ones(len(y), bool)
    for _ in range(3):
        if on.sum() < 8:
            return False
        rows = np.column_stack([2 * x, 2 * y, np.ones(len(y))])
        a, b, c = np.linalg.lstsq(rows[on], (x * x + y * y)[on], rcond=None)[0]
        radius = math.sqrt(max(0.0, c + a * a + b * b))
        off = np.abs(np.hypot(x - a, y - b) - radius)
        on = off < 0.03
    if on.sum() < 8:
        return False
    half = np.ptp(y[on]) / 2                    # the arc must stand out clearly from its chord
    return bool(radius < ROUND and a > x[on].mean() and half ** 2 / (2 * radius) > 0.04 and np.sqrt(np.mean(off[on] ** 2)) < 0.010)


def _line(x, y, allowed):
    """Strips on the straight line x = a + b y that holds most of them."""
    i, j = np.triu_indices(len(y), 1)
    b = (x[j] - x[i]) / (y[j] - y[i])
    a = x[i] - b * y[i]
    fits = np.abs(x[:, None] - a - y[:, None] * b) < allowed
    return fits[:, int(np.argmax(fits.sum(axis=0) - 1e-3 * np.abs(b)))]


def _longest_piece(y):
    """Of the strips on the line those that hang together: the front of a fridge may stand in line with the table."""
    y = np.sort(y)
    return max(np.split(y, np.flatnonzero(np.diff(y) > APART) + 1), key=len)


def find_edge(points, limits=None):
    """The edge of the table in front of the robot, or (None, why)."""
    limits = limits or EdgeLimits()
    first = None
    p = points[(points[:, 2] > limits.min_height) & (points[:, 2] < limits.max_height) & (points[:, 0] > 0.12)
               & (points[:, 0] < limits.max_distance) & (np.abs(points[:, 1]) < limits.half_width)]
    while len(p) >= 60:
        edge, why, height = _edge_at_best_height(p, limits)
        if edge:
            return (None, "something stands in front of the edge") if _blocked(points, edge, limits) else (edge, "")
        first = first or why
        p = p[p[:, 2] > height + 0.02]          # the front of a cupboard: its top is further up
    return None, first or "too few points at table height"


def _blocked(points, edge, limits):
    """An open drawer or a chair between the robot and the edge, at any height above the floor."""
    x = edge.distance - math.tan(edge.angle) * points[:, 1]
    return int(((points[:, 0] < x - 0.05) & (points[:, 0] > 0.25) & (np.abs(points[:, 1]) < limits.free_half_width)
                & (points[:, 2] > 0.05) & (points[:, 2] < 1.35)).sum()) >= 8


def _edge_at_best_height(p, limits):
    """(edge or None, why not, height that was tried)"""
    height, count = _top_height(p[:, 2])
    if count < 40:
        return None, "no table top", height
    top = np.abs(p[:, 2] - height) < 0.03
    zone = p[(p[:, 2] > height - 0.045) & (p[:, 2] < height + 0.02)]       # the top and its front face

    xs, ys = [], []
    for start in np.arange(-limits.half_width, limits.half_width - 1e-6, limits.strip):
        inside = (zone[:, 1] >= start) & (zone[:, 1] < start + limits.strip)
        x = zone[inside, 0]
        if len(x) < 3:
            continue
        near = x < x.min() + 0.02
        xs.append(np.median(x[near]))
        ys.append(np.mean(zone[inside, 1][near]))
    if len(xs) < limits.min_strips:
        return None, "too little of the edge in view", height
    x, y = np.array(xs), np.array(ys)
    if _round(x, y):
        return None, "the edge is round", height
    on = _line(x, y, 0.02)
    if on.sum() < limits.min_strips:
        return None, "no straight edge", height
    for _ in range(2):                                          # the second pass drops single outliers
        if on.sum() < limits.min_strips:
            return None, "the edge is not straight", height
        x, y = x[on], y[on]
        rows = np.column_stack([np.ones(len(y)), y])
        (a, b), *_ = np.linalg.lstsq(rows, x, rcond=None)
        off = np.abs(x - rows @ [a, b])
        on = off < 1.2 * limits.max_residual
    residual = float(np.sqrt(np.mean(off ** 2)))
    if residual > limits.max_residual:
        return None, "the edge is not straight", height
    if abs(math.degrees(math.atan(b))) > limits.max_angle_deg:
        return None, "the edge is turned too far", height

    behind = (p[:, 0] - a - b * p[:, 1]) * math.cos(math.atan(b))
    # Beside the edge and behind the table other things may be as high: a fridge, the wall.
    piece = _longest_piece(y)
    own = (p[:, 1] > piece[0] - limits.strip) & (p[:, 1] < piece[-1] + limits.strip) & (behind < limits.max_depth)
    if (top & own & (behind > limits.min_depth)).sum() < 20:
        return None, "no table top behind the edge", height             # a wall or the front of a cupboard
    # The first height may lie on the front face. Behind the edge there is only the top.
    surface = p[own & (behind > 0.03) & (np.abs(p[:, 2] - height) < 0.04), 2]
    level = np.abs(surface - np.median(surface)) < 0.015
    if level.mean() < limits.flat:
        return None, "the height is not clear", height
    surface = surface[level]
    height = float(np.median(surface))
    height_error = 1.25 * float(np.std(surface)) / math.sqrt(len(surface))
    error = max(residual, limits.noise)
    spread = np.linalg.inv(rows.T @ rows) * error ** 2
    angle_error = math.sqrt(spread[1, 1]) * math.cos(math.atan(b)) ** 2
    return Edge(float(a), math.atan(-b), height, float(piece[-1]), float(piece[0]),
                math.hypot(math.sqrt(spread[0, 0]), limits.distance_bias),
                math.hypot(angle_error, math.radians(limits.angle_bias_deg)),
                math.hypot(height_error, limits.height_bias)), "", height
