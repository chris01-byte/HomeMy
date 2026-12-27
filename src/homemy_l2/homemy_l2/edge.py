"""Front edge of a table from an L2 cloud without the robot. No ROS here.

The method comes from tools/lidar_study/kante.py: find the height of the table top, take the
front-most points in strips across, fit a line. Everything is in base_footprint.
"""

import math
from collections import deque
from dataclasses import dataclass, replace

import numpy as np

from .obstacles import _seen_from

ROUND = 1.5                     # m, radius below which an edge is not taken for a straight one
GAP = 0.3                       # s between two clouds that still belong together
APART = 0.25                    # m between strips of different things; one edge has gaps of up to 0.17 m (simulation)
JUTS_OUT = 0.05                 # m that a worktop juts out over the doors below it, and their handles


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
    top: bool = True                # False: only the front of something that ends at this height, see find_edge


class EdgeFinder:
    """The edge from the last clouds together: one alone shows too little of it while the robot drives."""

    def __init__(self, limits=None, clouds=2, from_afar=False):
        self.limits, self.clouds, self.from_afar = limits or EdgeLimits(), deque(maxlen=clouds), from_afar

    def add(self, stamp, points, where, view=None):
        """(edge or None, why) as seen from the robot now, or from another place and direction.

        where, view: (x, y, yaw) in the odometry frame, where None: unknown.
        """
        self.clouds.append((stamp, points, where))
        near = [old for old in self.clouds if old[2] is not None and 0 <= stamp - old[0] < GAP * self.clouds.maxlen]
        if len(near) < self.clouds.maxlen:
            return None, "waiting for clouds and odometry"
        points = np.vstack([_seen_from(view or where, then, points) for _, points, then in near])
        return find_edge(points, self.limits, self.from_afar)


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


def find_edge(points, limits=None, from_afar=False):
    """The edge of the table in front of the robot, or (None, why).

    from_afar: also the front of something that ends at table height, although nothing of its top is seen yet (Edge.top is
    False then). From 1 m away the L2 looks along a worktop of 0.92 m at less than 2 degrees and finds hardly a point on it.
    From half a metre it sees the top well.
    """
    limits = limits or EdgeLimits()
    first, fronts = None, []
    p = points[(points[:, 2] > limits.min_height) & (points[:, 2] < limits.max_height) & (points[:, 0] > 0.12)
               & (points[:, 0] < limits.max_distance) & (np.abs(points[:, 1]) < limits.half_width)]
    while len(p) >= 60:
        edge, why, height = _edge_at_best_height(p, limits)
        if edge and edge.top:
            return (None, "something stands in front of the edge") if _blocked(points, edge, limits) else (edge, "")
        fronts += [edge] if edge else []
        first = first or why
        p = p[p[:, 2] > height + 0.02]          # the front of a cupboard: its top is further up
    if from_afar and fronts:
        front = _upper_end(points, min(fronts, key=lambda edge: edge.distance), limits)
        if front.height <= limits.max_height and not _blocked(points, front, limits):
            return front, ""
    return None, first or "too few points at table height"


def _upper_end(points, front, limits):
    """The same front where it ends: soon if it is that of a worktop, further up if it is a fridge or a wall.

    The worktop itself is the nearest there, some centimetres in front of the doors.
    """
    x, y, z = points.T
    behind = (x - front.distance + math.tan(front.angle) * y) * math.cos(front.angle)
    on = ((behind > -JUTS_OUT - 0.02) & (behind < 0.03) & (y > front.right - limits.strip) & (y < front.left + limits.strip)
          & (z > front.height - 0.05) & (z < 1.35))
    if not on.any():
        return replace(front, height=math.inf)
    behind, z, strips = behind[on], z[on], np.floor(y[on] / limits.strip).astype(int)
    ends = sorted(z[strips == strip].max() for strip in np.unique(strips))
    end = float(ends[len(ends) // 2])           # one of them, not the middle between two: there may be no point
    juts_out = float(np.median(behind[(z > end - 0.03) & (z < end + 0.01)]))
    return replace(front, distance=front.distance + juts_out / math.cos(front.angle), height=end, height_error=0.01)


def _blocked(points, edge, limits):
    """An open drawer or a chair between the robot and the edge, at any height above the floor."""
    x = edge.distance - math.tan(edge.angle) * points[:, 1]
    return int(((points[:, 0] < x - 0.05) & (points[:, 0] > 0.25) & (np.abs(points[:, 1]) < limits.free_half_width)
                & (points[:, 2] > 0.05) & (points[:, 2] < 1.35)).sum()) >= 8


def _edge_at_best_height(p, limits):
    """(edge or None, why not, height that was tried); with an edge and a reason: only its front was seen (Edge.top)"""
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
    error = max(residual, limits.noise)
    spread = np.linalg.inv(rows.T @ rows) * error ** 2
    angle_error = math.sqrt(spread[1, 1]) * math.cos(math.atan(b)) ** 2
    line = dict(distance=float(a), angle=math.atan(-b), left=float(piece[-1]), right=float(piece[0]),
                distance_error=math.hypot(math.sqrt(spread[0, 0]), limits.distance_bias),
                angle_error=math.hypot(angle_error, math.radians(limits.angle_bias_deg)))
    if (top & own & (behind > limits.min_depth)).sum() < 20:            # a wall, the front of a cupboard, or too far away
        return Edge(height=height, height_error=0.02, top=False, **line), "no table top behind the edge", height
    # The first height may lie on the front face. Behind the edge there is only the top.
    surface = p[own & (behind > 0.03) & (np.abs(p[:, 2] - height) < 0.04), 2]
    level = np.abs(surface - np.median(surface)) < 0.015
    if level.mean() < limits.flat:
        return None, "the height is not clear", height
    surface = surface[level]
    height = float(np.median(surface))
    height_error = 1.25 * float(np.std(surface)) / math.sqrt(len(surface))
    return Edge(height=height, height_error=math.hypot(height_error, limits.height_bias), **line), "", height
