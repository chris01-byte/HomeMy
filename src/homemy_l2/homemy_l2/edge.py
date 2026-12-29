"""Front edge of a table from an L2 cloud without the robot. No ROS here.

The method comes from tools/lidar_study/kante.py: find the height of the table top, take the
front-most points in strips across, fit a line. Everything is in base_footprint.
"""

import math
from collections import deque
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from .frames import SCAN_HEIGHT, Pose
from .obstacles import _seen_from

# An edge is round if a circle of such a radius, m, holds so many times as many strips as the best straight line, and stands out so far
# from its chord, m. Of round tables 0.6 to 1.5 m wide the circle held 1.4 to 3.3 times as many, of straight ones 1.3 times at most
# (720 calculated views, 2026-12-29). The long side of an oval table looks like a circle of up to 2 m.
ROUND, MORE, BULGE = (0.20, 2.5), 1.4, 0.04
GAP = 0.3                       # s between two clouds that still belong together
REMEMBERED = 5.0                # s it knows where a round table was that it has seen
SAME = 0.04, math.radians(6)    # m and rad by which the edge at which the robot stands may look different now
SMALL = 0.3                     # share of the radius of a round table: so deep behind its edge its top has to show, if that is less than
                                # min_depth. Of one 0.6 to 0.9 m wide, 1.4 m away, two clouds showed it in 42 of 60 cases instead of 29
MOST = 6                        # clouds taken together while the robot stands or creeps
CREPT, STILL = (0.03, math.radians(1.0)), (0.003, math.radians(0.2))        # m and rad it may have moved between them, and what is none
APART = 0.25                    # m between strips of different things; one edge has gaps of up to 0.17 m (simulation)
JUTS_OUT = 0.05                 # m that a worktop juts out over the doors below it, and their handles
UPRIGHT = 0.04, 0.25            # m above a surface: what has points there stands on it or behind it
KNOWN = 0.07                    # m around the height that somebody has named: he knows it to 5 cm, and two boards are 26 cm apart
FRONT = -0.40, 0.45             # m around that height: the front of the shelf or cupboard, as it looks from afar
OPEN = 0.07, 0.19               # m above it: in any case between two boards, so there it must be free
FEW = 8, 0.06, 4                # points of a top, m behind the edge, and strips that are enough where somebody knows that there is
                                # one: a full shelf shows no more
EYE = tuple(Pose.mounted().position + SCAN_HEIGHT * Pose.mounted().rotation[:, 2])      # where the L2 looks from
# Seen steeply from above only the top shows, and its nearest points lie so many m behind the edge. Seen level the front face shows, and
# the edge is in the middle of its noise: m below the top, and m behind the very nearest point (calculated, 2026-12-27).
STEEP, LEVEL, FACE = 0.008, 0.7, (0.005, 0.035, 0.08)
ENDS = 0.012, 0.03, 0.13        # m around the height of a board that was measured: there it ends, and between these above it is free
# m before and behind the edge in which its rays are counted, how many must end behind it, and so few before it for each of those: then a
# shadow ends there, not the surface. Beside the shadow of a hand it was 0.6 to 1.8, in it 0 to 0.1 (calculated, 2026-12-29).
SHADOW = 0.05, 8, 0.15
LOW = 0.10                      # m below the L2: only on surfaces as low as that it looks for shadows
BESIDE, BEFORE = 0.05, 0.12     # m in front of a board closed doors beside it may stand; what stands further in front is in the way
BEFORE_ROUND = 0.05             # m, the same before a round table: it has no doors, and the leg of a chair there holds the base too early


@dataclass
class EdgeLimits:
    min_height: float = 0.55        # m, table tops to look for; chair seats lie below
    max_height: float = 0.94        # m, just below the L2: from there it sees only undersides
    max_distance: float = 2.0       # m ahead of the robot's centre
    half_width: float = 0.8         # m to each side; in front of a cupboard with an open door the board lies 20 to 80 cm aside
    strip: float = 0.05             # m
    min_strips: int = 6             # strips on the line: 30 cm of edge
    min_points: int = 20            # of the top, further behind the edge than min_depth
    min_depth: float = 0.15         # m of table top behind the edge; the frame below a table lies closer
    max_depth: float = 0.40         # m behind the edge that count as table top; further back a wall may stand
    max_residual: float = 0.010     # m between the strips and the line
    max_angle_deg: float = 45.0
    free_half_width: float = 0.40   # m to each side in which nothing may stand in front of the edge
    flat: float = 0.70              # share of the points behind the edge that lie within 1.5 cm of one height
    noise: float = 0.008            # m, smallest error of one strip from two clouds
    # Systematic part of the errors, from the simulation with the real surfaces
    distance_bias: float = 0.004    # m
    angle_bias_deg: float = 0.4
    height_bias: float = 0.002      # m
    known: tuple = None             # (m ahead, m to the left, radius) of a round table that was seen a moment ago; not a setting
    clouds: int = None              # so many together, None: two; not a setting


@dataclass
class Edge:
    """A round one counts as a straight one that touches it square in front of the view: the whole table lies behind that line."""
    distance: float                 # m ahead of the robot's centre, on its centre line
    angle: float                    # rad; 0: square in front, positive: the edge is turned to the left
    height: float                   # m, top of the table above the floor
    left: float                     # m, ends of the part that was seen
    right: float
    distance_error: float           # standard deviations
    angle_error: float
    height_error: float
    top: bool = True                # False: only the front of something that ends at this height, see find_edge
    radius: float = 0.0             # m of a round table, 0: straight
    across: float = 0.0             # m to the left of the robot's centre line, there a round table comes nearest
    free: bool = True               # False: something stands in front of it. Only a round table is told of then, from another side it may go
    best: tuple = (0.0, None)       # m to the left, there a straight edge is known best, and m, its error there; None: distance_error

    def at(self, y):
        """m ahead, y m to the left of the robot's centre line."""
        return self.distance - math.tan(self.angle) * y

    def behind(self, x, y):
        """m that a point lies behind the edge itself, square to it."""
        if self.radius:
            return self.radius - np.hypot(x - self.distance - self.radius, y - self.across)
        return (x - self.distance + math.tan(self.angle) * y) * math.cos(self.angle)


class EdgeFinder:
    """The edge from the last clouds together: one alone shows too little of it.

    clouds: so many while the robot drives. While it stands or creeps up to MOST: in a full shelf two gave the direction of the edge
    only to 2.3 degrees, once 17 degrees wrong, six to 0.6 and 2.9 (calculated at 60 shelves and cupboards, 2026-12-27).
    height: m above the floor, only a surface of about this height; None: any. measured: the same, measured from further away.
    used: so many clouds the last answer comes from.
    since: when the oldest of the clouds was measured that the last answer comes from, None unless the robot stands.
    table: (when, x, y, radius) of the round table that was seen last, in the odometry frame. Its middle may lie up to 0.8 m beside the
    robot, and then only its side was in view, where nobody can tell how round it is. So the finder looks half a robot further towards
    it. And where chairs hide most of its edge, what is left has to fit the table that it knows.
    """

    def __init__(self, limits=None, clouds=2, from_afar=False, height=None):
        self.limits, self.few, self.clouds = limits or EdgeLimits(), clouds, deque(maxlen=max(MOST, clouds))
        self.from_afar, self.height, self.measured, self.since, self.used, self.table = from_afar, height, None, None, 0, None

    def forget(self):
        self.clouds.clear()
        self.table = None

    def add(self, stamp, points, where, view=None):
        """(edge or None, why) as seen from the robot now, or from another place and direction.

        where, view: (x, y, yaw) in the odometry frame, where None: unknown.
        """
        self.clouds.append((stamp, points, where))
        near, stands = [], True
        for at, points, then in reversed(self.clouds):
            if then is None or not 0 <= (near[-1][0] if near else stamp) - at < GAP:
                break
            moved = math.dist(then[:2], where[:2]), abs(math.remainder(then[2] - where[2], math.tau))
            if len(near) >= self.few and not (moved[0] < CREPT[0] and moved[1] < CREPT[1]):
                break
            near.append((at, points, then))
            stands = stands and moved[0] < STILL[0] and moved[1] < STILL[1]
        if len(near) < self.few:
            return None, "waiting for clouds and odometry"
        self.since, self.used, view = near[-1][0] if stands else None, len(near), view or where
        limits, aside, (c, s) = self.limits, 0.0, (math.cos(view[2]), math.sin(view[2]))
        if self.table and stamp - self.table[0] < REMEMBERED:
            (_, x, y, radius), most = self.table, limits.half_width - limits.free_half_width
            ahead, left = c * (x - view[0]) + s * (y - view[1]), c * (y - view[1]) - s * (x - view[0])
            aside = max(-most, min(most, left))
            limits = replace(limits, known=(ahead, left - aside, radius))
        limits, shift = replace(limits, clouds=len(near)), np.array([0.0, aside, 0.0])
        points = np.vstack([_seen_from(view, then, points) for _, points, then in near]) - shift
        eye = _seen_from(view, where, np.array([EYE]))[0] - shift
        edge, why = None, ""
        if self.measured is not None:
            edge = _edge_that_ends_at(points, self.measured, limits, eye, len(near), -aside)
        if edge is None:
            edge, why = find_edge(points, limits, self.from_afar, self.height, len(near), eye, -aside)
        if edge and edge.radius:
            ahead, left = edge.distance + edge.radius, edge.across + aside
            self.table = stamp, view[0] + c * ahead - s * left, view[1] + s * ahead + c * left, edge.radius
        if edge and aside:
            edge = replace(edge, distance=edge.at(-aside), left=edge.left + aside, right=edge.right + aside,
                           across=edge.across + aside if edge.radius else 0.0, best=(edge.best[0] + aside, edge.best[1]))
        return edge, why


def is_known(edge, where, surface):
    """Is this the edge to which the robot has driven? where: (x, y, yaw) of the robot, surface: (x, y) of a point on that edge, its height, and
    its direction, in the odometry frame.

    Where what the robot carries hid most of a board, the few strips that were left once made an edge that was 15 degrees askew and 7 cm too
    far away (calculated, 2026-12-29).
    """
    (x, y, yaw), (at_x, at_y, _, direction) = where, surface
    c, s = math.cos(yaw), math.sin(yaw)
    ahead, left = c * (at_x - x) + s * (at_y - y), c * (at_y - y) - s * (at_x - x)
    return abs(edge.at(left) - ahead) < SAME[0] and abs(math.remainder(edge.angle - direction + yaw, math.tau)) < SAME[1]


def _top_height(z, half=0.015):
    """Centre of the 3 cm of height that hold most points, and their number."""
    z = np.sort(z)
    counts = np.searchsorted(z, z + 2 * half, side="right") - np.arange(len(z))
    i = int(np.argmax(counts))
    return float(np.median(z[i:i + counts[i]])), int(counts[i])


def _line(x, y, allowed):
    """Strips on the straight line x = a + b y that holds most of them."""
    i, j = np.triu_indices(len(y), 1)
    b = (x[j] - x[i]) / (y[j] - y[i])
    a = x[i] - b * y[i]
    fits = np.abs(x[:, None] - a - y[:, None] * b) < allowed
    return fits[:, int(np.argmax(fits.sum(axis=0) - 1e-3 * np.abs(b)))]


def _circle(x, y, straight):
    """The _Round through strips that lie on a circle around a point behind them, None if they do not. straight: so many lie on a line.

    The circle through three strips that holds most of the others: neither a chair in front of it nor the wall behind it moves that one.
    """
    if len(y) < max(8, MORE * straight):
        return None
    i, j, k = _three_of(len(y))
    ax, ay, bx, by = x[i] - x[k], y[i] - y[k], x[j] - x[k], y[j] - y[k]
    with np.errstate(divide="ignore", invalid="ignore"):
        double, a, b = 2 * (ax * by - ay * bx), ax * ax + ay * ay, bx * bx + by * by
        middle, across = x[k] + (by * a - ay * b) / double, y[k] + (ax * b - bx * a) / double
        radius = np.hypot(x[k] - middle, y[k] - across)
        ok = (radius > ROUND[0]) & (radius < ROUND[1]) & (middle > np.maximum(np.maximum(x[i], x[j]), x[k]))
    if not ok.any():
        return None
    middle, across, radius = middle[ok], across[ok], radius[ok]
    fits = (np.abs(np.hypot(x[:, None] - middle, y[:, None] - across) - radius) < 0.02) & (x[:, None] < middle)
    on = fits[:, int(np.argmax(fits.sum(axis=0)))]
    for _ in range(3):
        if on.sum() < max(8, MORE * straight):
            return None
        rows = np.column_stack([2 * x, 2 * y, np.ones(len(y))])
        middle, across, c = np.linalg.lstsq(rows[on], (x * x + y * y)[on], rcond=None)[0]
        radius = math.sqrt(max(0.0, c + middle ** 2 + across ** 2))
        off = np.hypot(x - middle, y - across) - radius
        held, on = on, (np.abs(off) < 0.02) & (x < middle)
    residual = math.sqrt(np.mean(off[held] ** 2))
    if not ROUND[0] < radius < ROUND[1] or (np.ptp(y[held]) / 2) ** 2 / (2 * radius) < BULGE or residual > 0.012:
        return None
    rows = np.column_stack([(middle - x[held]) / radius, (across - y[held]) / radius, -np.ones(held.sum())])     # off by middle, across, radius
    return _Round(float(middle), float(across), float(radius), y[held], residual, np.linalg.inv(rows.T @ rows))


def _known_circle(x, y, straight, middle, across, radius):
    """The same for a round table that is known: as many strips as on a line are enough, and only its place is measured anew."""
    held = np.zeros(len(y), bool)
    for allowed in (0.05, 0.03, 0.02):
        away = np.hypot(x - middle, y - across)
        held = (np.abs(away - radius) < allowed) & (x < middle)
        if held.sum() < max(6, straight):
            return None
        rows = np.column_stack([(middle - x[held]) / away[held], (across - y[held]) / away[held]])     # so much nearer to it is a strip then
        moved, *_ = np.linalg.lstsq(rows, radius - away[held], rcond=None)
        middle, across = middle + moved[0], across + moved[1]
    off = np.hypot(x - middle, y - across)[held] - radius
    spread = np.zeros((3, 3))
    spread[:2, :2] = np.linalg.pinv(rows.T @ rows)
    return _Round(float(middle), float(across), radius, y[held], math.sqrt(np.mean(off ** 2)), spread)


@lru_cache(maxsize=None)
def _three_of(number):
    """Every three of so many strips that are not next to each other: (first, second, third) of each."""
    return np.array([(i, j, k) for i in range(number) for j in range(i + 2, number) for k in range(j + 2, number)]).T


def _longest_piece(y):
    """Of the strips on the line those that hang together: the front of a fridge may stand in line with the table."""
    y = np.sort(y)
    return max(np.split(y, np.flatnonzero(np.diff(y) > APART) + 1), key=len)


def find_edge(points, limits=None, from_afar=False, height=None, clouds=2, eye=EYE, way=0.0):
    """The edge of the table in front of the robot, or (None, why).

    from_afar: for somebody who drives there. Also a round table with something in front of it (Edge.free is False then), and also the
    front of something that ends at table height, although nothing of its top is seen yet (Edge.top is False then). From 1 m away the
    L2 looks along a worktop of 0.92 m at less than 2 degrees and finds hardly a point on it. From half a metre it sees the top well.
    height: only a surface at about this height. A shelf has several, one above the other.
    clouds: from so many come these points. eye: from there the L2 has seen them. way: m to the left, there the robot drives.
    """
    limits = limits or EdgeLimits()
    if height is not None:
        limits = replace(limits, min_height=max(limits.min_height, height - KNOWN), max_height=min(limits.max_height, height + KNOWN),
                         min_points=FEW[0], min_depth=FEW[1], min_strips=FEW[2])
    front, first, fronts, tops = None, None, [], []
    rays, points = points, points[(points[:, 0] > 0.12) & (np.abs(points[:, 1]) < limits.half_width)]
    if height is not None:
        front, _ = _open_front(points, height, limits, eye)
        if front and front.top:                     # now that it knows the height exactly, it measures the edge at it
            edge = _edge_that_ends_at(rays, front.height, limits, eye, clouds, way)
            # A lid lies further behind than the front.
            if edge and all(abs(edge.at(y) - front.at(y)) < 0.03 for y in (edge.left, edge.right)):
                return replace(edge, height_error=front.height_error), ""
    p = points[(points[:, 2] > limits.min_height) & (points[:, 2] < limits.max_height) & (points[:, 0] < limits.max_distance)]
    while len(p) >= 60:
        edges, why, tried = _edges_at_best_height(p, limits, points, eye, clouds, rays)
        tops, fronts, first = tops + edges * (not why), fronts + edges * bool(why), first or why
        if tops and height is None:
            break
        # The front of a cupboard: its top is further up. Or most points lay on the wall, and a full shelf is further down.
        p = p[np.abs(p[:, 2] - tried) > 0.02]
    if tops and height is not None:
        tops = [edge for edge in tops if not _stands_on_a_board(points, edge, limits)]
        first = first or "only things that stand on something"
    if tops:            # in a shelf the lid of a box may show more points than the board, but the board begins first
        nearest = min(edge.distance for edge in tops)
        edge = min((edge for edge in tops if edge.distance < nearest + 0.02), key=lambda edge: edge.height)
        return _unless_blocked(points, edge, limits, clouds, way, from_afar)
    if from_afar and front:
        return _unless_blocked(points, front, limits, clouds, way, from_afar)
    if from_afar and fronts and height is None:
        front = _upper_end(points, min(fronts, key=lambda edge: edge.distance), limits)
        if front.height <= limits.max_height and not _blocked(points, front, limits, clouds, way):
            return front, ""
    return None, first or "too few points at table height"


def _edge_that_ends_at(points, height, limits, eye, clouds, way=0.0):
    """The edge of the surface whose height is known to a centimetre, None if there is none: its front ends there, and above it is open.

    Right in front of a cupboard its side hides the board but for 2 to 5 cm behind the edge. The robot stands up to 41 cm beside it, and
    gave up there in 4 of 14 cases, although it had seen the board well from half a metre (calculated, 2026-12-27).
    """
    limits, rays = replace(limits, min_strips=FEW[2]), points
    points = points[(points[:, 0] > 0.12) & (points[:, 0] < limits.max_distance) & (np.abs(points[:, 1]) < limits.half_width)]
    zone = points[(points[:, 2] > height - 0.045) & (points[:, 2] < height + ENDS[0])]
    x, y, *_ = _strips(zone, points, height, limits, eye, rays)
    shut = _shut(points, height, x, y, limits, clouds)
    ends = _in_strips(points, (height - ENDS[0], height + ENDS[0]), x - 0.025, x + 0.025, y, limits) >= 2
    line = _open_line(x, y, ~shut & ends, shut, limits)
    if line is None:
        return None
    edge = Edge(height=height, height_error=0.004, **line.found(limits))
    return None if _blocked(points, edge, limits, clouds, way) else edge


def _in_a_shadow(points, height, x, y, limits, eye, rays):
    """For every strip at (x, y): is it hidden where the surface begins there?

    What the robot carries stands between the L2 and the table. Behind its shadow the surface seemed to begin 2 to 3 cm further away, and
    from beside a cupboard that turned the edge by 3 degrees (calculated, 2026-12-29). Where it really begins, as many rays pass right in
    front of it and go on further down as end on it. Along a high worktop the L2 looks too flat to tell, and what is carried ends 0.82 m
    above the floor: it hides nothing there.
    """
    if eye[2] < height + LOW or not len(x):
        return np.zeros(len(x), bool)
    way, (near, many, few) = rays[rays[:, 2] < height - 0.005] - eye, SHADOW
    passed = eye + ((height - eye[2]) / way[:, 2])[:, None] * way               # there it crossed the height of the surface
    passed = passed[(passed[:, 0] > x.min() - near) & (passed[:, 0] < x.max())]
    before = _in_strips(passed, (height - 0.01, height + 0.01), x - near, x, y, limits)
    behind = _in_strips(points, (height - 0.015, height + 0.015), x, x + near, y, limits)
    return (behind >= many) & (before < few * behind)


def _in_strips(points, heights, low, high, y, limits):
    """For every strip at y: how many points it has between these heights and between x = low and high."""
    q = points[(points[:, 2] > heights[0]) & (points[:, 2] < heights[1])]
    same = np.floor(q[:, 1] / limits.strip)[:, None] == np.floor(y / limits.strip)
    return (same & (q[:, 0][:, None] > low) & (q[:, 0][:, None] < high)).sum(axis=0)


def _looked_in(points, heights, x, y, limits, eye):
    """For every strip at (x, y): how many rays went in there between these heights and ended further behind."""
    if not len(x):
        return np.zeros(0, int)
    ray = points[points[:, 0] > max(eye[0] + 0.1, x.min() + 0.06)] - eye
    first, last = (eye[2] + (at - eye[0]) / ray[:, 0] * ray[:, 2] for at in (x.min(), x.max()))
    ray = ray[(np.maximum(first, last) > heights[0]) & (np.minimum(first, last) < heights[1])]      # the others matter for no strip
    share = (x - eye[0]) / ray[:, 0][:, None]               # of every ray up to the front of every strip
    across, up = eye[1] + share * ray[:, 1][:, None], eye[2] + share * ray[:, 2][:, None]
    return ((ray[:, 0][:, None] > x - eye[0] + 0.06) & (np.abs(across - y) < limits.strip / 2) & (up > heights[0]) & (up < heights[1])).sum(axis=0)


def _open_line(x, y, open_, shut, limits, alone=True):
    """The _Line or _Round through the strips of a board above which it is open, None: there is none.

    Closed doors beside it are parallel and stand some centimetres in front. They tell the direction better than a few strips can, and
    where things leave only two strips free, they may tell it alone.
    """
    line = next(iter(_front_lines(x[open_], y[open_], limits)[0]), None)
    if isinstance(line, _Round):
        return line
    if line:
        on = open_ & (np.abs(line.off(x, y)) < 0.01)
        return _beside((x[on], y[on]), x[shut], y[shut], limits) if on.sum() >= limits.min_strips else line
    for door in _front_lines(x[shut], y[shut], limits)[0] if alone else ():
        if isinstance(door, _Round):
            continue
        off = door.off(x, y)
        near = np.flatnonzero(open_ & (off > -0.01) & (off < BESIDE))
        near = near[np.abs(off[near] - np.median(off[near])) < 0.01] if len(near) else near
        if len(near) >= 2:
            return _through([(x[near], y[near]), (door.a + door.b * door.y, door.y)], limits)[0]
    return None


def _stands_on_a_board(points, edge, limits):
    """Is it a box with a lid? Then right below its edge something begins that stands out in front of it, and under a board nothing."""
    x, y, z = points.T
    before = edge.at(y) - x
    below = (z < edge.height - 0.05) & (z > edge.height - 0.16) & (y > edge.right) & (y < edge.left)
    strips = np.unique(np.floor(y[below & (before > 0.025) & (before < BEFORE)] / limits.strip))
    return len(strips) >= 0.5 * (edge.left - edge.right) / limits.strip


def _open_front(points, height, limits, eye):
    """(front of the table, shelf, or cupboard in which there is a surface of this height, ""), or (None, why).

    Just below the L2 a board shows hardly a point of its top from 1 m away, and the boards above it hide where its front ends.
    But they all end in one plane, as far as it matters from there, and above the board it must be open: a closed door is none.
    """
    near = points[points[:, 0] < limits.max_distance]
    zone = near[(near[:, 2] > height + FRONT[0]) & (near[:, 2] < height + FRONT[1])]
    x, y, *_ = _strips(zone, points, height, limits, eye)
    # A worktop juts out over its doors. Among all the points of those its own front looks like noise.
    just_there = near[(near[:, 2] > limits.min_height) & (near[:, 2] < limits.max_height)]
    for its_x, its_y in zip(*_strips(just_there, points, height, limits, eye)[:2]):
        same = np.floor(y / limits.strip) == np.floor(its_y / limits.strip)
        x[same] = np.minimum(x[same], its_x)
    over = height + OPEN[0], height + OPEN[1]
    ended, went_in = _in_strips(points, over, x - np.inf, x + 0.05, y, limits), _looked_in(points, over, x, y, limits, eye)
    shut = went_in == 0
    line = _open_line(x, y, (went_in > 1) & (went_in > ended / 2), shut, limits, alone=False)
    if line is None:
        return None, "it is closed above that height" if shut.sum() > len(x) / 2 else "no straight edge"
    on = (went_in > 1) & (np.abs(line.off(x, y)) < 0.02)
    exactly = _height_behind(x[on], y[on], points, limits)
    if exactly is None:
        return Edge(height=height, height_error=0.05, top=False, **line.found(limits)), ""
    return Edge(height=exactly[0], height_error=exactly[1], **line.found(limits)), ""


def _height_behind(x, y, points, limits):
    """(height of the surface behind the strips at (x, y), its error), or None if too little of it shows.

    From beside a cupboard hardly a strip shows three points of the board, but together they do. The lid of a box on it may show more,
    but the board begins right at the front, and it is the lower one. Within 4 cm it is the one that goes on furthest behind the front:
    the noise of the front face looks like a surface as well.
    """
    q = points[(points[:, 2] > limits.min_height - 0.05) & (points[:, 2] < limits.max_height + UPRIGHT[1])]
    row, column = np.nonzero(np.floor(q[:, 1] / limits.strip)[:, None] == np.floor(y / limits.strip))
    behind, z = q[row, 0] - x[column], q[row, 2]
    some = (behind > 0.015) & (behind < limits.max_depth)
    column, behind, z = column[some], behind[some], z[some]
    left, found = (z > limits.min_height) & (z < limits.max_height), []
    while left.sum() >= FEW[0]:
        height, _ = _top_height(z[left])
        first, upright = np.full(len(x), np.inf), (z > height + UPRIGHT[0]) & (z < height + UPRIGHT[1])
        np.minimum.at(first, column[upright], behind[upright])                  # the first thing that stands there
        near = (np.abs(z - height) < 0.04) & (behind < first[column])
        if near.sum() >= FEW[0]:
            level = near & (np.abs(z - np.median(z[near])) < 0.015)
            if level.sum() >= max(FEW[0], limits.flat * near.sum()):
                begins = np.full(len(x), np.inf)
                np.minimum.at(begins, column[level], behind[level])
                error = 1.25 * float(np.std(z[level])) / math.sqrt(level.sum())
                found.append((np.median(begins[np.isfinite(begins)]) > 0.035, float(np.median(z[level])), math.hypot(error, limits.height_bias),
                              (behind[level] > 0.04).sum()))
        left &= np.abs(z - height) > 0.02
    if not found:
        return None
    begins, lowest, *_ = min(found)
    return max((one for one in found if one[0] == begins and one[1] < lowest + 0.04), key=lambda one: one[3])[1:3]


class _Line(NamedTuple):
    """The front x = a + b y through the strips at y."""
    a: float
    b: float
    y: np.ndarray
    spread: np.ndarray              # variances and covariance of a and b

    def off(self, x, y):
        """m behind it, straight ahead."""
        return x - self.a - self.b * y

    def found(self, limits):
        """What an Edge says about it."""
        piece, angle_error = _longest_piece(self.y), math.sqrt(self.spread[1, 1]) * math.cos(math.atan(self.b)) ** 2
        (aa, ab), (_, bb) = self.spread
        best = min(max(-ab / bb, self.y.min()), self.y.max())
        return dict(distance=self.a, angle=math.atan(-self.b), left=float(piece[-1]), right=float(piece[0]),
                    distance_error=math.hypot(math.sqrt(aa), limits.distance_bias),
                    angle_error=math.hypot(angle_error, math.radians(limits.angle_bias_deg)),
                    best=(float(best), math.hypot(math.sqrt(aa + 2 * best * ab + best ** 2 * bb), limits.distance_bias)))


class _Round(NamedTuple):
    """The front of a round table through the strips at y: a circle around (middle, across)."""
    middle: float
    across: float
    radius: float
    y: np.ndarray
    residual: float
    spread: np.ndarray              # of middle, across and radius, for strips that are 1 m wrong

    def off(self, x, y):
        """m behind it, square to it: where it goes back the strips are as wrong in this direction, not straight ahead."""
        return self.radius - np.hypot(x - self.middle, y - self.across)

    def found(self, limits):
        """What an Edge says about it: the straight line that touches it square in front."""
        nearest, piece = np.array([1.0, 0.0, -1.0]), _longest_piece(self.y)
        error = math.sqrt(nearest @ self.spread @ nearest) * max(self.residual, limits.noise)
        return dict(distance=self.middle - self.radius, angle=0.0, left=float(piece[-1]), right=float(piece[0]), radius=self.radius,
                    across=self.across, distance_error=math.hypot(error, limits.distance_bias), angle_error=math.radians(limits.angle_bias_deg))


def _strips(zone, points, height, limits, eye, rays=None):
    """(x of what is nearest, y, where the surface ends, does one of this height begin there) for every strip across.

    rays: where all rays ended, also those that went far aside. With them the height is known to a centimetre, so that the front face below it
    can be told from doors further down, and the surface itself from the end of a shadow on it.

    The surface ends where the first upright thing begins: the back of a shelf, the wall, a bottle. Its points lie at every
    height, also at this one. In a shelf they were half of all, and its height never became clear (calculated, 2026-12-27).
    """
    starts = np.arange(-limits.half_width, limits.half_width + limits.strip / 2, limits.strip)
    found, sorted_across = [], []
    for q in (zone, points[(points[:, 2] > height + UPRIGHT[0]) & (points[:, 2] < height + UPRIGHT[1])]):
        q = q[np.argsort(q[:, 1])]
        sorted_across += [q, np.searchsorted(q[:, 1], starts)]
    zone, begin, above, begin_above = sorted_across
    for i in range(len(starts) - 1):
        q = zone[begin[i]:begin[i + 1]]
        if len(q) < 3:
            continue
        q = q[np.argsort(q[:, 0])]
        first = np.searchsorted(q[:, 0], q[0, 0] + 0.03) // 10              # the nearest tenth may be noise
        near = slice(first, np.searchsorted(q[:, 0], q[first, 0] + 0.02))
        x, across = _middle(q[near, 0]), float(np.mean(q[near, 1]))
        level = max(0.0, x - eye[0]) / math.dist((x, across, height), eye)
        face = q[(q[:, 2] < height - FACE[0]) & (q[:, 2] > height - FACE[1]) & (q[:, 0] < q[0, 0] + FACE[2]), 0]
        x = _middle(face) if rays is not None and level > LEVEL and len(face) >= 5 else x - STEEP * (1 - level)
        upright = above[begin_above[i]:begin_above[i + 1], 0]
        ends = min(x + limits.max_depth, upright.min(initial=math.inf, where=upright > x + 0.03))
        top = (np.abs(q[:, 2] - height) < 0.015) & (q[:, 0] > x + 0.03) & (q[:, 0] < ends)
        found.append((x, across, ends, top.sum() >= 3))
    x, y, ends, top = np.array(found, float).reshape(-1, 4).T
    seen = ~_in_a_shadow(points, height, x, y, limits, eye, rays) if rays is not None else np.ones(len(x), bool)
    return x[seen], y[seen], ends[seen], top[seen] > 0


def _middle(values):
    """The median of sorted numbers. np.median took half of the time here."""
    return float(values[len(values) // 2] + values[(len(values) - 1) // 2]) / 2


def _front_lines(x, y, limits):
    """([_Line or _Round, ...] through strips, "" or why there are no more). That of most strips comes first.

    Of a shelf 60 cm wide the wall behind it shows more strips than its boards.
    """
    if len(x) < limits.min_strips:
        return [], "too little of the edge in view"
    lines = []
    while len(x) >= limits.min_strips:
        line, why = _front_line(x, y, limits)
        if line is None:
            return lines, why
        lines.append(line)
        others = np.abs(line.off(x, y)) > 0.03
        x, y = x[others], y[others]
    return lines, ""


def _front_line(x, y, limits):
    """(the _Line or _Round that holds most of these strips, ""), or (None, why)."""
    on = _line(x, y, 0.02)
    if circle := _circle(x, y, on.sum()) or limits.known and _known_circle(x, y, on.sum(), *limits.known):
        return circle, ""
    if on.sum() < limits.min_strips:
        return None, "no straight edge"
    for _ in range(2):                                          # the second pass drops single outliers
        if on.sum() < limits.min_strips:
            return None, "the edge is not straight"
        x, y = x[on], y[on]
        line, off = _through([(x, y)], limits)
        on = np.abs(off) < 1.2 * limits.max_residual
    if np.sqrt(np.mean(off ** 2)) > limits.max_residual:
        return None, "the edge is not straight"
    if abs(math.degrees(math.atan(line.b))) > limits.max_angle_deg:
        return None, "the edge is turned too far"
    return line, ""


def _through(groups, limits):
    """(the _Line through the first of these groups of strips (x, y), what is left): all are parallel, each at its own distance.

    From more clouds a strip is known better. Before 120 shelves six of them gave the direction to 0.5 degrees, and it was said to be known
    to 1.2: too little for the arm at every fourth. Doors beside a board are not that parallel (calculated, 2026-12-29).
    """
    x, y = (np.concatenate(column) for column in zip(*groups))
    rows = np.column_stack([y] + [np.repeat(np.arange(len(groups)) == i, [len(g[0]) for g in groups]) for i in range(len(groups))]).astype(float)
    found, *_ = np.linalg.lstsq(rows, x, rcond=None)
    (b, a), off = found[:2], x - rows @ found
    noise = limits.noise * (math.sqrt(2 / max(2, limits.clouds or 2)) if len(groups) == 1 else 1.0)
    spread = np.linalg.inv(rows.T @ rows)[1::-1, 1::-1] * max(float(np.sqrt(np.mean(off ** 2))), noise) ** 2
    return _Line(float(a), float(b), groups[0][1], spread), off


def _beside(on, x, y, limits):
    """The line through the strips (x, y) of a board, its direction measured better by closed doors beside it.

    x, y: strips without a surface behind them. The doors are parallel, but some centimetres in front. One line through both kinds
    was up to 17 degrees askew (calculated, 2026-12-27).
    """
    line, _ = _through([on], limits)
    off, groups = line.off(x, y), [on]
    for side in (y > line.y.max(), y < line.y.min()):
        near = np.flatnonzero(side & (np.abs(off) < BESIDE))
        if len(near) >= 3:
            near = near[np.abs(off[near] - np.median(off[near])) < 0.01]
        if len(near) >= 3:
            groups.append((x[near], y[near]))
    return _through(groups, limits)[0] if len(groups) > 1 else line


def _upper_end(points, front, limits):
    """The same front where it ends: soon if it is that of a worktop, further up if it is a fridge or a wall.

    The worktop itself is the nearest there, some centimetres in front of the doors.
    """
    x, y, z = points.T
    behind = front.behind(x, y)
    on = ((behind > -JUTS_OUT - 0.02) & (behind < 0.03) & (y > front.right - limits.strip) & (y < front.left + limits.strip)
          & (z > front.height - 0.05) & (z < 1.35))
    if not on.any():
        return replace(front, height=math.inf)
    behind, z, strips = behind[on], z[on], np.floor(y[on] / limits.strip).astype(int)
    ends = sorted(z[strips == strip].max() for strip in np.unique(strips))
    end = float(ends[len(ends) // 2])           # one of them, not the middle between two: there may be no point
    juts_out = float(np.median(behind[(z > end - 0.03) & (z < end + 0.01)]))
    return replace(front, distance=front.distance + juts_out / math.cos(front.angle), height=end, height_error=0.01,
                   radius=front.radius and front.radius - juts_out)


def _blocked(points, edge, limits, clouds, way):
    """An open drawer or a chair between the robot and the edge, at any height above the floor.

    Closed doors beside a board stand up to 4 cm in front of its edge, their handles 7 cm.
    """
    before = BEFORE_ROUND if edge.radius else BEFORE
    return int(((points[:, 0] < edge.at(points[:, 1]) - before) & (points[:, 0] > 0.25) & (np.abs(points[:, 1] - way) < limits.free_half_width)
                & (points[:, 2] > 0.05) & (points[:, 2] < 1.35)).sum()) >= 4 * clouds


def _unless_blocked(points, edge, limits, clouds, way, from_afar):
    if not _blocked(points, edge, limits, clouds, way):
        return edge, ""
    return (replace(edge, free=False), "") if from_afar and edge.radius else (None, "something stands in front of the edge")


def _shut(points, height, x, y, limits, clouds):
    """For every strip whose front is at (x, y): does something rise right there above a surface of this height? Then it does not begin there."""
    return _in_strips(points, (height + ENDS[1], height + ENDS[2]), x - np.inf, x + 0.025, y, limits) >= max(2, clouds / 2)


def _edges_at_best_height(p, limits, points, eye, clouds, rays):
    """([edge], "", height that was tried), or without a table top: ([front, ...], why not, height), see Edge.top.

    p: the points at table height, points: all of them, rays: also those far aside.
    """
    height, count = _top_height(p[:, 2])
    if count < 40:
        return [], "no table top", height
    zone = p[(p[:, 2] > height - 0.045) & (p[:, 2] < height + 0.02)]       # the top and its front face
    x, y, ends, top = _strips(zone, points, height, limits, eye, rays)
    # The backs of two chairs beside the place are as high as the table, and it shows behind them. The robot took them for its edge, then
    # its true edge again, and wandered about in front of a round table for minutes (calculated, 2026-12-29).
    top &= ~_shut(points, height, x, y, limits, clouds)
    lines, why = _front_lines(x[top], y[top], limits)
    for line in lines:
        on = np.isin(y, line.y) | (np.abs(line.off(x, y)) < 0.01)       # too full or too far aside to show a top, but in line
        others = ~on & ~top
        line = line._replace(y=y[on]) if isinstance(line, _Round) else _beside((x[on], y[on]), x[others], y[others], limits)
        edge, why = _table_behind(line, points, ends[on], height, limits)
        if edge:
            return [edge], "", height
    fronts, other = _front_lines(x, y, limits)
    if top.sum() < limits.min_strips:
        why = "no table top behind the edge" if fronts else other
    return [Edge(height=height, height_error=0.02, top=False, **front.found(limits)) for front in fronts], why, height


def _table_behind(line, points, ends, height, limits):
    """(Edge of the table that begins at this _Line or _Round, ""), or (None, why not). ends: x where it ends, for every strip of it."""
    piece = _longest_piece(line.y)          # beside the edge other things may be as high
    limit = np.full(int(round(2 * limits.half_width / limits.strip)) + 1, -np.inf)
    limit[((line.y + limits.half_width) / limits.strip).astype(int)] = np.where((line.y >= piece[0]) & (line.y <= piece[-1]), ends, -np.inf)
    p = points[np.abs(points[:, 2] - height) < 0.04]        # also below the lowest height that counts: a door ends there, too
    own = p[p[:, 0] < limit[((p[:, 1] + limits.half_width) / limits.strip).astype(int)]]
    edge = Edge(height=height, height_error=0.0, **line.found(limits))
    behind = edge.behind(own[:, 0], own[:, 1])
    deep = min(limits.min_depth, SMALL * edge.radius) if edge.radius else limits.min_depth
    if ((np.abs(own[:, 2] - height) < 0.03) & (behind > deep)).sum() < limits.min_points:   # or too far away
        return None, "no table top behind the edge"
    # The first height may lie on the front face. Behind the edge there is only the top.
    surface = own[behind > 0.03, 2]
    level = np.abs(surface - np.median(surface)) < 0.015
    if level.mean() < limits.flat:
        return None, "the height is not clear"
    surface = surface[level]
    height = float(np.median(surface))
    height_error = 1.25 * float(np.std(surface)) / math.sqrt(len(surface))
    return replace(edge, height=height, height_error=math.hypot(height_error, limits.height_bias)), ""
