"""From an L2 cloud to obstacles: without the robot itself and without the floor. No ROS here.

Everything works in base_footprint (x forward, y left, z up, origin on the floor).
"""

import math
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import product

import numpy as np

from .frames import SCAN_HEIGHT, Pose
from .scan import ScanView
from .shapes import Shape, Solids
from .zones import ARMS_END, ARMS_FRONT, AXLE, FRONT, HANDS, MIN_POINTS, REAR, SIDE, TAIL, body_ahead


@dataclass
class FilterLimits:
    """Provisional until commissioning stage D2 has measured noise and surfaces."""
    body_margin: float = 0.03       # m around the fixed body; hides obstacles closer than this
    arm_margin: float = 0.05        # m around the arm links: noise plus movement within one cloud
    min_height: float = 0.03        # m above the floor
    height_per_metre: float = 0.005  # m more per metre of distance, for the error of the floor's tilt
    max_height: float = 1.35        # m; the robot is 1.29 m high
    low_height: float = 0.08        # m; below it an obstacle needs several points close together
    low_points: int = 3
    max_range: float = 4.0          # m from the robot's centre, for obstacles only
    voxel: float = 0.05             # m
    floor_tilt_deg: float = 6.0     # largest tilt and height of the floor against the robot
    floor_offset: float = 0.03
    floor_noise: float = 0.02
    floor_points: int = 80
    memory: float = 2.5             # s an obstacle is kept; thin ones are missing in the clouds for up to 2.4 s
    # A beam that hits an edge with one part and what is behind it with the other may measure a point in the air. 0 switches these off.
    beside_body: float = 1.0        # degrees beside the fixed body; a ray that passes it closer does not count. There is one every 0.64
    lonely: int = 5                 # points of the memory in a cell and those around it that make an obstacle
    beside_arms: float = 0.02       # m beside arms and held object; what only rays closer than that have seen does not count, as long as arms
                                    # and object stay within the outline of the motion gate


@dataclass
class Result:
    obstacles: np.ndarray           # (n, 3) from the L2, z is the height above the floor; without what only rays right beside a hand have seen
    near: np.ndarray                # what stop zones and arms_free look at: the same and what the scan sees around the base, with an arm
                                    # beyond the outline of the motion gate also what only such rays have seen;
                                    # in a measured narrow door only what stands out, see standing_out
    clearing: np.ndarray            # (n, 3) everything seen that is not the robot, for ray tracing
    surroundings: np.ndarray        # the same with every point, for measuring; without those of rays right beside a hand that is ahead
    floor: tuple                    # (tilt forward in deg, tilt to the left in deg, height at the centre in m)
    floor_seen: bool
    floor_sure: bool                # False: the floor differs lastingly from the known one, do not use this
    arms_free: tuple                # (forward in m, turning left, turning right in rad) before an arm or the rear touches
    turns_seen: tuple               # (left, right) in rad: how far the L2 sees the way of the arms
    back: float                     # m free behind the base; NaN: nobody sees the rear at the moment
    alone: np.ndarray               # obstacles that stand out from everything the small LiDAR sees, for costmaps and planning
    may_vanish: tuple               # arms_free and m ahead of the body, only for what may go out of sight when it comes closer:
                                    # the small LiDAR does not see it. NaN: nobody knows at the moment
    counts: dict = field(default_factory=dict)


@lru_cache(maxsize=64)
def _together(shapes):
    """Solids of a tuple of shapes. The arms mostly stand still while the robot drives, and every cloud asks many questions about them."""
    return Solids(shapes)


def outside(points, shapes, margin):
    """Mask of the points that lie in none of the shapes."""
    keep = np.ones(len(points), bool)
    if not len(shapes) or not len(points):
        return keep
    all_of_them, (x, y, z) = _together(tuple(shapes)), points.T
    low, high = all_of_them.low - 2 * margin, all_of_them.high + 2 * margin
    around = np.flatnonzero((x >= low[0]) & (x <= high[0]) & (y >= low[1]) & (y <= high[1]) & (z >= low[2]) & (z <= high[2]))
    keep[around] = ~all_of_them.holds(points[around], margin)       # most points are nowhere near the robot
    return keep


def larger(shapes, eye, more):
    """The shapes with so much more around them, but never so much that they reach the L2: the tower front is right behind it."""
    found = []
    for s in shapes:
        if not s.inside(eye[None])[0]:
            around = min(more, 0.8 * float(s.distance(eye[None])[0]))
            found.append(Shape(s.kind, s.rotation, s.centre, s.size + around * (2 if s.kind == "box" else np.array([1, 2]))))
    return found


@lru_cache(maxsize=64)
def _larger_together(shapes, eye, more):
    """The same for the larger ones."""
    return Solids(larger(shapes, np.array(eye), more))


HALF_DEGREE = 0.5


class Horizon:
    """How far the L2 looks in every direction before it sees the fixed body of the robot, or passes it by less than ``beside`` degrees.

    A map of directions, made once: the body does not move against the L2. In metres around the body it would hide too much, for the
    tower front is only 2 cm behind the L2, and the rays that pass its edges graze it.
    """

    def __init__(self, shapes, pose, beside):
        self.pose, self.eye = pose, pose.position + SCAN_HEIGHT * pose.rotation[:, 2]
        off, around = np.radians(np.arange(0, 110, HALF_DEGREE)), np.radians(np.arange(0, 360, HALF_DEGREE))    # it sees up to 96
        n, m = len(off), len(around)
        a, b = np.meshgrid(off + math.radians(HALF_DEGREE / 2), around + math.radians(HALF_DEGREE / 2), indexing="ij")
        rays = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], axis=-1).reshape(-1, 3) @ pose.rotation.T
        own = Solids([s for s in shapes if not s.inside(self.eye[None])[0]])
        near = own.cast(np.broadcast_to(self.eye, rays.shape), rays).reshape(n, m)
        reach, self.far = int(math.ceil(beside / HALF_DEGREE)), near.copy()
        for i in range(-reach, reach + 1):                      # the nearest within that angle
            rows = np.clip(np.arange(n) + i, 0, n - 1)
            wide = math.sqrt(max(0.0, reach ** 2 - i ** 2)) / np.maximum(np.sin(off + math.radians(HALF_DEGREE / 2)), 0.05)
            for row in range(n):
                k = min(int(math.ceil(wide[row])), m // 2)
                line = near[rows[row]]
                self.far[row] = np.minimum(self.far[row], np.min([np.roll(line, j) for j in range(-k, k + 1)], axis=0))

    def clear(self, points):
        """Mask of the points before which there is nothing of the body."""
        way = (points - self.eye) @ self.pose.rotation
        r = np.linalg.norm(way, axis=1)
        i = (np.degrees(np.arccos(np.clip(way[:, 2] / r, -1, 1))) / HALF_DEGREE).astype(int)
        j = (np.degrees(np.arctan2(way[:, 1], way[:, 0])) % 360 / HALF_DEGREE).astype(int)
        return r < self.far[np.minimum(i, len(self.far) - 1), j % self.far.shape[1]]


RINGS = (0.55, 0.8, 1.2, 1.7, 2.5)     # m from the robot's centre
NEAR_RINGS = 3                          # the floor must begin within these; further away it could be anything flat
PRIOR_TILT, PRIOR_OFFSET, NOISE = math.radians(2.0), 0.01, 0.01
NEAR_AGE = 60.0                 # s
STANDING_AGE = 0.2                      # so many times as fast it grows old while the robot stands: 5 min in all
SEEN_THROUGH = 0.012                    # m beside a ray
WHOLE = 0.3                             # share of the most points that a cell has ever had; with fewer it holds hardly more than noise
LOW_AHEAD, LOW_CUT = 1.2, 0.04          # m
LOW_POINTS, LOW_SIGMAS = 8, 4.0         # points above that height, standard deviations above a carpet
NOISE_MOST = 0.04               # m; a sensor worse than this is not followed any further


def _narrow(xy):
    """Points along a line, such as the foot of a wall, do not make a floor."""
    return np.linalg.eigvalsh(np.cov(xy.T))[0] < 0.025 ** 2


def _least_squares(p):
    """Plane through p. A weak pull towards a flat floor keeps it steady with few points."""
    rows = np.vstack([np.column_stack([p[:, 0], p[:, 1], np.ones(len(p))]),
                      np.diag([NOISE / PRIOR_TILT, NOISE / PRIOR_TILT, NOISE / PRIOR_OFFSET])])
    return np.linalg.lstsq(rows, np.concatenate([p[:, 2], np.zeros(3)]), rcond=None)[0]


def fit_floor(points, limits, rng):
    """Plane z = a x + b y + c of the floor the robot stands on, or None.

    It starts right in front of the wheels and follows the floor outwards only as far as it really
    continues. A fit over everything at once would tilt towards a low platform and hide its edge.
    """
    slope, noise = math.tan(math.radians(limits.floor_tilt_deg)), limits.floor_noise
    r = np.hypot(points[:, 0], points[:, 1])
    near = (r < RINGS[-1]) & (np.abs(points[:, 2]) < limits.floor_offset + noise + slope * r)
    p, r = points[near], r[near]
    flat = np.column_stack([p[:, 0], p[:, 1], np.ones(len(p))])

    def allowed(planes):
        return (np.hypot(planes[:, 0], planes[:, 1]) <= slope) & (np.abs(planes[:, 2]) <= limits.floor_offset)

    first = next((i for i, ring in enumerate(RINGS[:NEAR_RINGS]) if (r < ring).sum() >= limits.floor_points), None)
    if first is None:
        return None
    start = np.flatnonzero(r < RINGS[first])
    three = start[rng.integers(len(start), size=(150, 3))]
    three = three[np.abs(np.linalg.det(flat[three])) > 1e-3]
    planes = np.vstack([np.linalg.solve(flat[three], p[three, 2][..., None])[..., 0], np.zeros(3)])
    planes = planes[allowed(planes)]
    fits = np.abs(p[start, 2][:, None] - flat[start] @ planes.T) < noise
    plane = planes[np.argmax(fits.sum(axis=0))]
    for i, ring in enumerate(RINGS[first:]):
        residual = np.abs(p[:, 2] - flat @ plane)
        added = r < ring if i == 0 else (r < ring) & (r >= RINGS[first + i - 1])
        if i and added.any() and (residual[added] < noise).mean() < 0.5:
            break                                       # the floor does not continue here
        for _ in range(2):
            close = (r < ring) & (np.abs(p[:, 2] - flat @ plane) < noise)
            if close.sum() < limits.floor_points / 2 or _narrow(p[close, :2]):
                return None
            plane = _least_squares(p[close])
    return plane if allowed(plane[None])[0] else None


def level(points, plane):
    """Turn and shift the points so that the plane becomes z = 0."""
    a, b, c = plane
    n = np.array([-a, -b, 1.0]) / math.sqrt(a * a + b * b + 1)
    x = np.array([1.0, 0, 0]) - n[0] * n
    x /= np.linalg.norm(x)
    return (points - [0, 0, c]) @ np.column_stack([x, np.cross(n, x), n])


def codes(points, size):
    """One number for the cell of every point; one step in x, y, or z further it is 1 << 42, 1 << 21, or 1 more."""
    code = np.zeros(len(points), np.int64)
    for column in points.T:
        code = (code << 21) | np.floor(column / size).astype(np.int64) + (1 << 20)
    return code


def cells(points, size):
    """Number of the cell of every point, counted from 0, and how many points each cell has."""
    _, index, counts = np.unique(codes(points, size), return_inverse=True, return_counts=True)
    return index, counts


def thin(points, size):
    """Keep the point nearest to the robot in every cell."""
    if not len(points):
        return points
    order = np.argsort(np.hypot(points[:, 0], points[:, 1]), kind="stable")
    return points[np.sort(order[np.unique(codes(points[order], size), return_index=True)[1]])]


SPREAD = slice(3, 6)            # columns of the weights of a cell: sums of x², xy, and y² of its points about their mean, less their noise
COLUMNS = 7                     # points, how many of them stood out, how many came by rays that pass the arms, SPREAD, halves put together


def _apart(weights, by):
    """What so many points at this distance (x, y) from the mean add to its SPREAD."""
    return weights[:, None] * np.column_stack([by[:, 0] ** 2, by[:, 0] * by[:, 1], by[:, 1] ** 2])


def condense(points, weights, size):
    """(points, weights): the weighted mean of every cell and how many points it stands for.

    weights: one for every point, or columns of which the first is that one and the others are only added up.
    """
    if not len(points):
        return points, weights
    index, _ = cells(points, size)
    columns = weights.reshape(len(points), -1).T
    total = np.stack([np.bincount(index, column) for column in columns], axis=-1)
    means = np.column_stack([np.bincount(index, columns[0] * points[:, i]) / total[:, 0] for i in range(3)])
    if len(columns) == COLUMNS:
        total[:, SPREAD] += np.column_stack([np.bincount(index, c) for c in _apart(columns[0], points - means[index]).T])
    return means, total.reshape(-1, *weights.shape[1:])


def halves_together(points, weights, size):
    """(points, weights) with one mean for the two halves of a surface that lies on the border of two cells.

    The nearer half holds only what was measured too near. Beside a wall at 3.4 cm its mean lay at 2.8 cm, and an arm, which is to keep 3 cm,
    was not let past, in none of 100 clouds (synthetic L2, noise 1 cm, 2026-12-30). Two neighbours are such halves if their means are less than
    half a cell apart across the border: where a surface goes on through a cell, its mean lies in the middle.

    What holds only the stray points of a surface beside it goes, unless it is the smaller half of one. That has to be found out before: a table
    top is as high as such a border, its two halves became one below it, and nothing at the height of the stray points in front of its edge
    told that they were none. The robot stopped hard, 4 cm too early (ROS test, 2026-12-30).

    weights: as for condense. The last column becomes 1 for them, for they still are two points: one alone would not hold the robot.
    """
    if not len(points):
        return points, weights
    code, sound = codes(points, size), np.empty(len(points), bool)
    order, _, _, good = _in_order(points, weights, size)
    sound[order] = good
    for axis, step in enumerate((1 << 42, 1 << 21, 1)):
        order = np.argsort(code)
        beyond = order[np.minimum(np.searchsorted(code, code + step, sorter=order), len(code) - 1)]
        one = np.flatnonzero((code[beyond] == code + step) & (points[beyond, axis] - points[:, axis] < size / 2) & (sound | sound[beyond]))
        other, points, weights = beyond[one], points.copy(), weights.copy()
        both = weights[one] + weights[other]
        if both.shape[1] == COLUMNS:
            both[:, SPREAD] += _apart(weights[one, 0] * weights[other, 0] / both[:, 0], points[other] - points[one])
        points[one] += (points[other] - points[one]) * (weights[other, 0] / both[:, 0])[:, None]
        weights[one] = both
        weights[one, -1] = 1.0
        sound[one] = True
        stays = np.ones(len(points), bool)
        stays[other] = False
        points, weights, code, sound = points[stays], weights[stays], code[stays], sound[stays]
    return points[sound], weights[sound]


def _where_they_begin(points, index, counts, share=0.05):
    """x at which the points of every cell begin, seen from the robot: only this share of them is nearer, by noise.

    The mean lies up to 2.5 cm behind the edge of a thing that fills the cell. For the end of a door handle that was the
    difference between inside and outside the stop zone (simulation, 2026-12-24).
    """
    order = np.argsort(index + np.abs(points[:, 0]) / 10.0)         # by cell, and in each cell the nearest first
    return points[order[np.cumsum(counts) - counts + (share * (counts - 1)).astype(int)], 0]


def _around(found, counts, along, aside, height, others=None):
    """For every cell the sum and the greatest of the counts within this distance in x, y, and z, and the sum of others if there are any.

    Row for row: all pairs at once took 40 ms when somebody had walked away close to the robot and left 2 000 cells.
    """
    total, most, order = np.zeros(len(found)), np.zeros(len(found)), np.argsort(found[:, 2])
    (x, y, z), counts, more = found[order].T, counts[order], None if others is None else (np.zeros(len(found)), others[order])
    for begin in range(0, len(z), 64):
        some = slice(begin, begin + 64)
        low, high = np.searchsorted(z, z[some][[0, -1]] + [-height, height], side="left")
        near = ((np.abs(x[some, None] - x[low:high]) < along) & (np.abs(y[some, None] - y[low:high]) < aside)
                & (np.abs(z[some, None] - z[low:high]) < height))
        total[order[some]], most[order[some]] = near @ counts[low:high], (near * counts[low:high]).max(axis=1)
        if more:
            more[0][order[some]] = near @ more[1][low:high]
    return (total, most, more[0]) if more else (total, most)


def _latest_in_cells_of(points, others, times, size):
    """For every point the last of the times of those others that share a cell with it in one of two shifted grids, -inf without any."""
    latest = np.full(len(points), -math.inf)
    for shift in (0.0, size / 2):
        there, index = np.unique(codes(others + shift, size), return_inverse=True)
        last = np.full(len(there) + 1, -math.inf)
        np.maximum.at(last, index, times)
        mine = codes(points + shift, size)
        at = np.searchsorted(there, mine)
        at[np.append(there, -1)[at] != mine] = len(there)
        latest = np.maximum(latest, last[at])
    return latest


def _ends(points, counts, cell, size):
    """(which, points): of every cell the one with the most counts, and where what the points show ends there, the one that lies furthest out
    along it. Across it all lie where their mean does.

    They are the means of what was seen of a place from here and there. Such a mean lies up to 2.5 cm from the end of an edge, and each time
    somewhere else. One mean of all of them went away from the corner of a plate the more of it an arm hid, and the arm came as close as
    6 mm (virtual drive, 2026-12-30). Those furthest out to every side were the ones that had been measured nearest to the robot, too.
    """
    most = np.zeros(cell.max() + 1)
    np.maximum.at(most, cell, counts)
    good = np.flatnonzero(counts >= WHOLE * most[cell])
    cell, weight, total = cell[good], counts[good], np.bincount(cell[good], counts[good])

    def mean(values):
        return (np.bincount(cell, weight * values) / total)[cell]

    x, y, z = points[good].T
    middle_x, middle_y = mean(x), mean(y)
    x, y = x - middle_x, y - middle_y
    course = 0.5 * np.arctan2(2 * mean(x * y), mean(x * x - y * y))
    out, found = x * np.cos(course) + y * np.sin(course), []
    taken, along = np.unique(codes(points, size)), size * np.column_stack([np.cos(course), np.sin(course), np.zeros(len(course))])
    for key, onward in ((weight, 0.0), (out, 1.0), (-out, -1.0)):
        order = np.lexsort((key, cell))
        last = order[np.flatnonzero(np.diff(cell[order], append=-1))]                           # the last one of every cell
        found.append(last[~np.isin(codes(points[good[last]] + onward * along[last], size), taken)] if onward else last)
    found = np.unique(np.concatenate(found))
    return good[found], np.column_stack([middle_x + out * np.cos(course), middle_y + out * np.sin(course), z])[found]


def _seen_through(rays, spots, enough):
    """How many rays pass every spot closer than SEEN_THROUGH and end more than ``enough`` behind it, less three for each that ends there.

    rays: to the measured points, spots: to the places, both from the L2. Beside a thin post many rays pass, but some still end on it.
    Row for row, with the rays that are about as steep: every ray with every place took 9 ms beside a rack in a narrow hall.
    """
    r, d, found = np.linalg.norm(rays, axis=1), np.linalg.norm(spots, axis=1), np.zeros(len(spots))
    steep, level = rays[:, 2] / r, spots[:, 2] / np.maximum(d, 1e-9)
    order, rows = np.argsort(steep), np.argsort(level)
    steep, r, way = steep[order], r[order].astype(np.float32), (rays[order] / r[order, None]).astype(np.float32)
    least, spots = np.sqrt(np.maximum(d ** 2 - SEEN_THROUGH ** 2, 0)).astype(np.float32), spots.astype(np.float32)
    for begin in range(0, len(rows), 64):
        some = rows[begin:begin + 64]
        apart = 2 * SEEN_THROUGH / max(float(d[some].min()), SEEN_THROUGH)          # so much steeper or flatter it may be at most
        low, high = np.searchsorted(steep, [level[some[0]] - apart, level[some[-1]] + apart])
        along = way[low:high] @ spots[some].T
        meets, which = np.nonzero(along > least[some])
        further = r[low:high][meets] - along[meets, which]
        found[some] = np.bincount(which, (further > enough) - 3.0 * (np.abs(further) <= enough), len(some))
    return found


AROUND = np.array([(x << 42) + (y << 21) + z for x, y, z in product((-1, 0, 1), repeat=3)])     # a cell and the 26 around it
STRAYS = 0.20                   # share of a neighbouring cell's points below which a cell is only its noise


STANDS_OUT = 0.03               # m; a door handle stands out by 5 cm, the averaged surface behind it scatters by less than 1 cm


NEAR_THE_ROBOT = 1.5            # m
SURE = 3                        # measured points in a cell that let it count alone, where a handle fills only one or two
STOOD_OUT = 0.25                # share of the points of a remembered cell that stood out when they were measured
# Single points of the last clouds, 7.5 cm along the way, 10 cm aside, and 4 cm in height around a cell: a handle has 116 to
# 290 there, the noise of a leaf right beside the L2 up to 11 (synthetic L2, noise 1 cm, 2.5 s). Without the limit aside a
# cabinet on the left outweighed a handle on the right, and the noise of a whole wall ahead added up (2026-12-26).
SURE_OUT, OUT_AROUND = 25, (0.075, 0.10, 0.04)
OUT_REACH = 0.9                 # m from the robot's centre: so far what it cannot see now is remembered. It goes back up to 0.6 m, and what
                                # lay more than 25 cm behind an arm for a moment used to be forgotten (home w3_6, 2026-12-30)
RIGHT_BEHIND = 0.20             # m to each side: the straight part of the rear edge and most of its round corners
TOLD_APART = 1.0                # s without position or scan in which nobody says what only the L2 sees; then it is everything


@lru_cache
def _disc(by, cell):
    """The cells around one whose middle is no further away than ``by``."""
    reach = int(by / cell)
    return reach, np.array([(i, j) for i, j in product(range(-reach, reach + 1), repeat=2) if math.hypot(i, j) * cell <= by]).T


class Covered:
    """What the surfaces ((n, 2), seen from above) cover when each of them is grown by ``by``. For many questions about the same ones."""

    def __init__(self, surfaces, by, cell):
        self.cell, (reach, (i, j)) = cell, _disc(by, cell)
        self.low = surfaces.min(axis=0) - (reach + 1) * cell
        self.size = ((surfaces.max(axis=0) - self.low) / cell).astype(int) + reach + 2
        there, self.grown = np.zeros((2, self.size[0] * self.size[1]), bool)
        there[np.ravel_multi_index(((surfaces - self.low) / cell).astype(int).T, self.size)] = True
        self.grown[(np.flatnonzero(there)[:, None] + (i * self.size[1] + j)).ravel()] = True

    def leaves_out(self, points):
        """Mask of the points outside of all that."""
        out, p = np.ones(len(points), bool), np.floor((points[:, :2] - self.low) / self.cell).astype(int)
        inside = ((p >= 0) & (p < self.size)).all(axis=1)
        out[inside] = ~self.grown[p[inside, 0] * self.size[1] + p[inside, 1]]
        return out


def standing_out(points, surfaces, by=STANDS_OUT, cell=0.01):
    """Mask of the points further than ``by`` from everything in ``surfaces`` ((n, 2), seen from above), or from a Covered.

    Walls, posts, and leaves are where the small LiDAR says, to half a centimetre; the L2 smears them by up to 4 cm while
    the robot turns, and in a costmap that closes a narrow door. What it alone can see are parts that stand out above or
    below the plane of the small LiDAR: a table top, a drawer, a door handle.
    """
    if isinstance(surfaces, Covered):
        return surfaces.leaves_out(points)
    if not len(points) or not len(surfaces):
        return np.ones(len(points), bool)
    # Thousands of points against thousands, eight times a second: a grid from above, every surface grown by ``by``.
    return Covered(surfaces, by, cell).leaves_out(points)


def _in_order(points, weights, size):
    """(order, codes, counts, which of them hold more than the stray points of a well visible surface right beside them), the last three in
    that order: so one search after the other is much faster."""
    code = codes(points, size)
    order = np.argsort(code)
    code, counts = code[order], weights.reshape(len(points), -1)[order, 0]
    best = counts.copy()
    for step in (1, 1 << 21, 1 << 42, (1 << 42) + (1 << 21), (1 << 42) - (1 << 21)):        # above, and beside at the same height
        at = np.minimum(np.searchsorted(code, code + step), len(code) - 1)
        one = np.flatnonzero(code[at] == code + step)
        other = at[one]
        best[one] = np.maximum(best[one], counts[other])
        best[other] = np.maximum(best[other], counts[one])          # not in one line: most cells are both one and other
    return order, code, counts, counts >= STRAYS * best


def without_strays(points, weights, size, least=0):
    """Drops cells that hold only the stray points of a well visible surface right beside them, or less than ``least`` with those around.

    Even a pole of 2 cm gets 8 points in 2.5 s from 3 m away, over a height of 15 cm. Points with no more than a few around them are in
    the air: with two rays beside every edge that may end there, a home had 398 of their cells in free space, and 3 are left (2026-12-28).
    """
    if not len(points):
        return points, weights
    order, code, counts, good = _in_order(points, weights, size)
    weak = np.flatnonzero(good & (counts < least))                  # most cells have enough points of their own
    if len(weak):
        wanted = code[weak] + AROUND[:, None]
        at = np.minimum(np.searchsorted(code, wanted), len(code) - 1)
        good[weak] = (counts[at] * (code[at] == wanted)).sum(axis=0) >= least
    keep = np.empty(len(points), bool)
    keep[order] = good
    return points[keep], weights[keep]


def _flat(points):
    """Points of which nobody knows how far their surface goes on around them, as arms_free takes them."""
    return np.hstack([points, np.zeros((len(points), 3))])


FURTHEST = 0.025                # m that a surface that goes through a cell of 5 cm reaches beyond its mean
SPOTS = np.array([(0, 0), (-1, 0), (-0.5, 0), (0.5, 0), (1, 0), (0, -1), (0, 1), (-0.7, -0.7), (-0.7, 0.7), (0.7, -0.7), (0.7, 0.7)])


def _scatter(weights, noise):
    """(n, 3) x², xy, and y² of the points of every cell in m², less what its few points leave in doubt: so a wall is no nearer than it is."""
    spread = weights[:, SPREAD] / weights[:, :1]
    spread[:, [0, 2]] -= (noise ** 2 * np.sqrt(2 / weights[:, 0]))[:, None]
    return spread


def surfaces_of(spread):
    """(n, 11, 2): the mean of every place and spots around it, as far as its surface goes on, x and y in m from the mean.

    The mean of a cell lies up to 2.5 cm from the end of an edge: an arm that was to keep 4 cm came as close as 2.5 (virtual drive, 2026-12-30).
    spread: (n, 3) x², xy, and y² in m². Points that fill a line from one end to the other scatter by 0.29 of its length.
    """
    xx, xy, yy = spread.T
    course, middle, apart = 0.5 * np.arctan2(2 * xy, xx - yy), (xx + yy) / 2, np.hypot((xx - yy) / 2, xy)
    along, across = (np.minimum(2 * np.sqrt(np.maximum(square, 0)), FURTHEST) for square in (middle + apart, middle - apart))
    c, s = np.cos(course), np.sin(course)
    return SPOTS @ np.stack([np.column_stack([along * c, along * s]), np.column_stack([-across * s, across * c])], axis=1)


def _halves(shapes):
    """(n, 3): m from the centre to the ends of every shape along x, y, and z."""
    size = np.array([s.size / 2 if s.kind == "box" else (s.size[0], s.size[0], s.size[1] / 2) for s in shapes]).reshape(-1, 3, 1)
    return (np.abs(np.array([s.rotation for s in shapes]).reshape(-1, 3, 3)) @ size)[:, :, 0]


def _turned_by(points, turns):
    """Points (..., 3) as the robot sees them after it has turned by these angles, rad to the left."""
    c, s, u, y = np.cos(turns), np.sin(turns), points[..., 0] - AXLE, points[..., 1]
    x = AXLE + c * u + s * y
    return np.stack([x, c * y - s * u, np.broadcast_to(points[..., 2], x.shape)], axis=-1)


def _way(shape, points):
    return shape.distance(points.reshape(-1, 3)).reshape(points.shape[:-1])


def _to_the_surface(shape, places, surfaces, turns):
    """m from the shape to the surface at every place, after one turn for each. surfaces: as from surfaces_of."""
    spots = np.concatenate([places[:, None, :2] + surfaces, np.broadcast_to(places[:, None, 2:], (*surfaces.shape[:2], 1))], axis=-1)
    return _way(shape, _turned_by(spots, turns[:, None])).min(axis=1)


def _first_touch(shape, places, surfaces, further, times, room, turns):
    """Which is the first of these turns after which two places are nearer to the shape than their room? As many as there are if none.

    further: m that the surface at a place goes on beyond its mean. Only where that decides it is looked at more closely.
    times: for so many places each of them counts.
    """
    def first(near):
        return int(np.argmax(np.append(near @ times >= MIN_POINTS, True)))
    way = _way(shape, _turned_by(places, turns[:, None]))
    near = way < room
    until = first(near)
    turn, place = np.nonzero(~near[:until] & (way[:until] < room + further))
    if len(place):
        near[turn, place] = _to_the_surface(shape, places[place], surfaces[place], turns[turn]) < room[place]
        until = min(until, first(near[:until]))
    return until


REACH_MARGIN = 0.03             # m around arms and held object when looking ahead
TURN_MARGIN = 0.04              # m around them and around the base when turning: no closer (owner, 2026-12-30)
HAND_MARGIN = 0.05              # m, the same around a hand or an object ahead of the hanging arms. It hides a part of what is beside it, and the
                                # mean of the rest lies up to 1 cm further out
LOOK_AHEAD = 0.8                # m
LOOK_ROUND = math.radians(76)       # more than a turn of 1 rad/s needs to stop
TURN_STEP, TURN_FINE = math.radians(4), math.radians(0.5)
REACHES_OUT = 0.42              # m from the axle; further out a step of 4 degrees could pass over something that an arm grazes


def arms_free(obstacles, moving, body=()):
    """How far the robot can drive forward or turn before an arm, a held object or its rear comes too near to an obstacle: nearer than the
    margins above, or when it turns nearer than it is already.

    The stop zones of the collision monitor begin at the base, but arms and objects reach beyond it. And
    the robot turns around its wheel axle: the rear swings out to the other side, further than the zones.
    Heights count: an arm may pass above a table. One point alone may be noise, as in the zones.
    body: outline of the fixed body; only turning needs it.
    obstacles: (n, 3), or (n, 6) with how far the points of each place scatter: x², xy, and y² in m². Only turning looks at that.
    """
    turns, parts = [LOOK_ROUND, LOOK_ROUND], [*moving, *body]
    if not len(obstacles) or not parts:
        return LOOK_AHEAD, *turns
    centre, half = np.array([s.centre for s in parts])[:, :, None], _halves(parts)[:, :, None]
    held, low, high = np.arange(len(parts))[:, None] < len(moving), centre - half - REACH_MARGIN, centre + half + REACH_MARGIN
    # Seen from the axle each part reaches so far around its centre, and what turning can bring near it lies in that ring.
    margin = np.where(held & (centre[:, 0] > ARMS_END), HAND_MARGIN, TURN_MARGIN)
    at, wide = np.hypot(centre[:, 0] - AXLE, centre[:, 1]), np.hypot(half[:, 0], half[:, 1])
    reach = wide + margin + FURTHEST
    x, y = obstacles[:, 0], obstacles[:, 1]
    obstacles = obstacles[(np.hypot(x - AXLE, y) < (at + reach).max()) | (np.abs(y) < np.abs([low[:, 1], high[:, 1]]).max())
                          & (x < high[:, 0].max() + LOOK_AHEAD)]
    if not len(obstacles):
        return LOOK_AHEAD, *turns
    new = np.flatnonzero(np.append(True, (obstacles[1:] != obstacles[:-1]).any(axis=1)))        # what counts twice stands there twice
    obstacles, times = obstacles[new], np.diff(np.append(new, len(obstacles)))
    obstacles, spread = obstacles[:, :3], obstacles[:, 3:] if obstacles.shape[1] > 3 else np.zeros((len(obstacles), 3))
    ways = np.full(len(obstacles), LOOK_AHEAD)              # one for every point
    x, y, z = obstacles.T
    level_with = np.abs(z - centre[:, 2]) - half[:, 2]
    ahead = (held & (level_with < REACH_MARGIN) & (y > low[:, 1]) & (y < high[:, 1]) & (x > low[:, 0]) & (x < high[:, 0] + LOOK_AHEAD))
    for i in np.flatnonzero(ahead.any(axis=1)):
        s, those = parts[i], np.flatnonzero(ahead[i])
        grown = Shape(s.kind, s.rotation, s.centre, s.size + REACH_MARGIN * (2 if s.kind == "box" else np.array([1, 2])))
        way = grown.cast(obstacles[those], np.tile([-1.0, 0.0, 0.0], (len(those), 1)))
        way[grown.inside(obstacles[those])] = 0.0           # from inside, cast gives the way out
        ways[those] = np.minimum(ways[those], way)

    r, bearing = np.hypot(x - AXLE, y), np.arctan2(y, x - AXLE)
    meets = (level_with < margin) & (np.abs(r - at) < reach)
    close = np.flatnonzero(meets.any(axis=0))
    surfaces, further = np.zeros((len(obstacles), len(SPOTS), 2)), np.zeros(len(obstacles))
    surfaces[close] = surfaces_of(spread[close])
    further[close] = np.sqrt((surfaces[close] ** 2).sum(axis=2).max(axis=1))
    for i in np.flatnonzero(meets.any(axis=1)):
        s, around = parts[i], np.flatnonzero(meets[i])
        # How far an obstacle lies beyond the part on the way to the left; the part is that wide, seen from the axle.
        beyond = (bearing[around] - math.atan2(s.centre[1], s.centre[0] - AXLE) + math.pi) % (2 * math.pi) - math.pi
        aside = math.asin(reach[i, 0] / at[i, 0]) + 1e-6 if reach[i, 0] < at[i, 0] else math.inf
        step = TURN_STEP if at[i, 0] + wide[i, 0] < REACHES_OUT else TURN_STEP / 2
        for k, side in enumerate((1, -1)):
            met = around[(side * beyond > -aside) & (side * beyond < turns[k] + step + aside)]
            if not len(met):
                continue
            tried = np.arange(step, turns[k] + step - 1e-6, step)
            now = s.distance(obstacles[met])
            near = np.flatnonzero(now < margin[i, 0] + further[met])
            if len(near):
                now[near] = _to_the_surface(s, obstacles[met[near]], surfaces[met[near]], np.zeros(len(near)))
            # From what is nearer than the margin already it may turn away.
            there = obstacles[met], surfaces[met], further[met], times[met], np.minimum(margin[i, 0], now - 1e-3)
            found = _first_touch(s, *there, side * tried)
            if found < len(tried):                                      # between the last step and this one, to half a degree
                finer = np.append(tried[found] - step + TURN_FINE * np.arange(1, round(step / TURN_FINE)), tried[found])
                turns[k] = min(turns[k], float(finer[_first_touch(s, *there, side * finer[:-1])] - TURN_FINE))
    ways = np.repeat(ways, times)
    forward = float(np.partition(ways, MIN_POINTS - 1)[MIN_POINTS - 1]) if len(ways) >= MIN_POINTS else LOOK_AHEAD
    return forward, turns[0], turns[1]


CORNER = 0.10                   # m, radius of the rear corners of the base (CAD, robot_model.CORNERS)
ROOM_BESIDE = 0.03              # m that TAIL is wider than the base
BACK_STEPS = 0.005              # m, how finely a bent way back is looked at
SHARPEST = 4.0                  # rad per m: 0.2 rad/s at 0.05 m/s. A command that begins to roll while it turns already is not looked at as sharper


def _rear_edge(beside):
    """x of the rear end of the robot so far beside its middle: base with round corners, further out the arms."""
    inwards = np.clip(beside - (TAIL - ROOM_BESIDE - CORNER), 0.0, CORNER)
    return np.where(beside < TAIL, REAR + CORNER - np.sqrt(CORNER ** 2 - inwards ** 2), -ARMS_END)


def back_free(obstacles, bend=0.0):
    """How far the robot can go back, m. Up to a height of 0.35 m only the base counts, above it the arms.

    The arms end 14 cm ahead of the rear: a door handle behind one of them is so much further away. The corners of the
    base are round: beside them something may stand further ahead than the rear edge and still be in the way.

    bend: rad that it turns to the left on each metre of that way. The handle of a pram was 5 cm behind an arm, and the way on which
    door_path steered the robot led past it. It was held there for good (whole software, home w2_4, 2026-12-30).
    """
    x, y, wide = obstacles[:, 0], obstacles[:, 1], np.where(obstacles[:, 2] < 0.35, TAIL, SIDE + 0.03)
    way = _rear_edge(np.abs(y)) - x
    if abs(bend) < 1e-3:
        way = way[(way > 0) & (np.abs(y) < wide)]
        return float(min(LOOK_AHEAD, np.partition(way, MIN_POINTS - 1)[MIN_POINTS - 1])) if len(way) >= MIN_POINTS else LOOK_AHEAD
    bend = max(-SHARPEST, min(SHARPEST, bend))
    behind = (way > 0) & (x > -1.0)                         # what is beside it already the turn has to clear, see arms_free
    x, y, wide = x[behind, None] - AXLE, y[behind, None], wide[behind, None]
    gone = np.arange(0.0, LOOK_AHEAD / 2, BACK_STEPS)
    turned = bend * gone
    x, y = x + np.sin(turned) / bend, y + (1 - np.cos(turned)) / bend       # seen from the axle, which has rolled back on a circle
    x, y = x * np.cos(turned) + y * np.sin(turned) + AXLE, np.abs(y * np.cos(turned) - x * np.sin(turned))
    hits = np.flatnonzero(((x > _rear_edge(y)) & (x < np.where(y < TAIL, FRONT, ARMS_END)) & (y < wide)).sum(axis=0) >= MIN_POINTS)
    return float(gone[max(0, hits[0] - 1)]) if len(hits) else LOOK_AHEAD


# m that arms and hands may reach further than the outline of the motion gate and count as inside. As far as that the gate itself still
# takes an arm for one that hangs or carries (arm_poses in homemy_description/config/geometry.yaml).
ROOM_OF_THE_GATE = 0.03


def beyond_the_outline(moving, hands=False):
    """Does an arm or a held object reach beyond the outline that the motion gate guards with the small LiDAR?

    That is base and hanging arms. hands: ahead of each arm it also has a hand that carries something, and the gate says so.
    """
    ahead, inner = HANDS
    for s, half in zip(moving, _halves(moving)):
        front = ahead if hands and abs(s.centre[1]) - half[1] > inner - ROOM_OF_THE_GATE else FRONT
        if s.centre[0] + half[0] > front + ROOM_OF_THE_GATE or abs(s.centre[1]) + half[1] > SIDE + ROOM_OF_THE_GATE:
            return True
    return False


REACHING_OUT = 0.40             # m from the axle; what stays within turns inside the stop zones
VIEW = math.radians(94)         # from the axis of the L2 in wide-angle mode
FLOOR_JUMP = 0.02               # m from one cloud to the next, within 0.6 m
FLOOR_START = 0.036             # m within 0.6 m: 2 degrees and 15 mm, the tolerance of the mount (calibrate.py)
FLOOR_DOUBT = 2.5               # s of a floor that differs until the obstacles are no longer trusted
FLOOR_ADOPT = 10.0              # s until such a floor is taken over without an IMU that could decide
LEVEL_ERROR = math.tan(math.radians(1.5))       # allowed between a floor and the direction of gravity
SEEN_SHARE = 0.5                # of the outer corners of arm and object that must be visible at an angle


def seen_turns(fixed, moving, pose):
    """How far to the left and right the L2 sees the way of the arms (rad): up to there, "free" means free.

    Beside the robot its own tower and arms hide the obstacles, although an arm in front would reach them.
    """
    eye, axis = pose.position + SCAN_HEIGHT * pose.rotation[:, 2], pose.rotation[:, 2]
    outer, arm = [], []                             # corners, and on which side of the robot their arm is
    for s in moving:
        half = s.size / 2 if s.kind == "box" else np.array([s.size[0], s.size[0], s.size[1] / 2])
        corners = s.centre + (np.array(list(product((-1, 1), repeat=3))) * half) @ s.rotation.T
        outer.append(corners[np.hypot(corners[:, 0] - AXLE, corners[:, 1]) > REACHING_OUT])
        arm += [s.centre[1] > 0] * len(outer[-1])
    outer = np.vstack(outer) if outer else np.empty((0, 3))
    if not len(outer):
        return LOOK_ROUND, LOOK_ROUND
    own = Solids([s for s in fixed if not s.inside(eye[None])[0]] + moving)
    angles = np.arange(TURN_STEP, LOOK_ROUND + 1e-9, TURN_STEP)
    found = []
    for side in (1, -1):
        c, n = np.cos(side * angles)[:, None], np.sin(side * angles)[:, None]
        x, y = outer[:, 0] - AXLE, outer[:, 1]
        way = np.stack([AXLE + c * x - n * y, n * x + c * y, np.broadcast_to(outer[:, 2], (len(angles), len(x)))], axis=-1) - eye
        far = np.linalg.norm(way, axis=2)
        rays = way / far[..., None]
        hidden = own.cast(np.broadcast_to(eye, (rays[..., 0].size, 3)), rays.reshape(-1, 3)).reshape(far.shape) < far
        seen = ~hidden & (rays @ axis > math.cos(VIEW))
        limits = []
        for one in {*arm}:                          # each arm on its own: the other one may be in full view
            enough = np.append(seen[:, np.array(arm) == one].mean(axis=1) >= SEEN_SHARE, False)
            begin = int(np.argmax(enough))          # right beside the arm it hides the view itself
            end = begin + int(np.argmin(enough[begin:]))
            limits.append(float(angles[end - 1]) if end > begin else 0.0)
        found.append(min(limits))
    return tuple(found)


BEHIND = 0.065                  # m, so far beside the line from the L2 past something an arm counts as behind it: 4 cm and half a cell


def turns_behind(places, moving, eye):
    """How far to the left and right (rad) until a hand or a raised arm comes behind something that the L2 sees, or further than it is already.

    Of a thing in front of the robot the L2 sees only the front. A thick post stood between both raised arms, and one of them swung against
    its side: 2 of 320 random drives (2026-12-30). Hanging arms never get there. In plan view, for what is as high as that arm.
    """
    free = [LOOK_ROUND, LOOK_ROUND]
    ahead = [s for s in moving if s.centre[0] > ARMS_END]
    if not ahead or not len(places):
        return tuple(free)
    turns = np.append(0.0, np.arange(TURN_STEP / 2, LOOK_ROUND + 1e-9, TURN_STEP / 2))
    for arm in ([s for s in ahead if s.centre[1] > 0], [s for s in ahead if s.centre[1] <= 0]):
        if not arm:
            continue
        ends = np.vstack([s.centre + s.size[[0, 1, 2] if s.kind == "box" else [0, 0, 1]] * (0.5 if s.kind == "box" else [1, 1, 0.5])
                          * np.array(list(product((-1, 1), repeat=3))) @ s.rotation.T for s in arm])
        around = np.arange(8) * math.pi / 4
        outer = ends[np.unique(np.argmax(ends[:, :2] @ [np.cos(around), np.sin(around)], axis=0)), :2] - eye[:2]
        some = ((places[:, 2] > ends[:, 2].min() - TURN_MARGIN) & (places[:, 2] < ends[:, 2].max() + TURN_MARGIN)
                & (np.hypot(places[:, 0] - AXLE, places[:, 1]) < np.linalg.norm(outer, axis=1).max() + eye[0] - AXLE))
        if not some.any():
            continue
        for k, side in enumerate((1, -1)):
            way = _turned_by(places[some], side * turns[:, None])[..., :2] - eye[:2]
            far = np.linalg.norm(way, axis=2)[..., None]
            along, beside = way @ outer.T / far, np.abs(way[..., :1] * outer[:, 1] - way[..., 1:] * outer[:, 0]) / far
            behind = along > far + 0.02
            room = np.where(behind[0], np.minimum(BEHIND, beside[0] - 1e-3), BEHIND)
            hit = (behind & (beside < room)).any(axis=2).sum(axis=1) >= MIN_POINTS
            free[k] = min(free[k], float(turns[max(0, int(np.argmax(hit)) - 1)]) if hit.any() else LOOK_ROUND)
    return tuple(free)


def _height(plane):
    """Largest height of the plane (difference) within 0.6 m around the robot's centre."""
    return abs(plane[2]) + 0.6 * math.hypot(plane[0], plane[1])


def _seen_from(where, then, points):
    """Points seen from the robot at an earlier position (x, y, yaw), from where it is now."""
    if where is None or then is None or where == then:
        return points
    c, s = math.cos(then[2] - where[2]), math.sin(then[2] - where[2])
    dx, dy = then[0] - where[0], then[1] - where[1]
    cw, sw = math.cos(where[2]), math.sin(where[2])
    return points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [cw * dx + sw * dy, cw * dy - sw * dx, 0]


def _spread_turned(weights, by):
    """The weights of cells seen from the robot after it has turned to the right by this angle, rad."""
    if not by or weights.shape[1:] != (COLUMNS,):
        return weights
    (xx, xy, yy), c, s, weights = weights[:, SPREAD].T, math.cos(by), math.sin(by), weights.copy()
    weights[:, SPREAD] = np.column_stack([c * c * xx - 2 * c * s * xy + s * s * yy, c * s * (xx - yy) + (c * c - s * s) * xy,
                                          s * s * xx + 2 * c * s * xy + c * c * yy])
    return weights


def _yaw_between(then, where):
    return 0.0 if where is None or then is None else then[2] - where[2]


def horizon(robot, pose, beside, known={}):
    """One for every robot and mount: it takes half a second, and every test has a new filter."""
    key = id(robot.body), beside, *pose.rotation.ravel(), *pose.position
    if key not in known:
        known[key] = robot.body, Horizon(robot.fixed(), pose, beside)       # with the body, so that its id stays its own
    return known[key][1]


class ObstacleFilter:
    """pose: where the L2 sits on the robot, for the part of the surroundings that the robot itself hides."""

    def __init__(self, robot, limits=None, seed=0, pose=None):
        self.robot, self.limits, self.pose = robot, limits or FilterLimits(), pose or Pose.mounted()
        self.outline, self.watch_rear = robot.outline(), True
        self.horizon = horizon(robot, self.pose, self.limits.beside_body)
        self.rng = np.random.default_rng(seed)
        self.view = None, (0.0, 0.0)
        self.floor = None                           # smoothed plane
        self.other_floor = None                     # (since when, plane) of one that differs
        self.level = None                           # slope of a level floor as the IMU feels it
        self.holding, self.standing = (), {}        # names of arms, and how each object stands in its gripper
        self.arms = None, None, None                # (joints and what is held, where they are, shapes)
        self.ahead = None, None                     # those shapes, and what the arms hold ahead of the robot, a little larger
        self.asked = None, np.empty(0, np.int64), np.empty(0, bool)     # (pose of the arms, cells, does the L2 see them past the robot)
        self.place = None                           # last known position of the robot
        self.noise = NOISE                          # m along the ray, measured at the floor
        self.forget()

    def forget(self):
        """Everything it remembers may be somewhere else: the robot has been moved, and the odometry does not know."""
        self.scan = ScanView(self.outline, _seen_from)      # of the scanner in the base
        self.kept = deque()                         # (stamp, position of the robot, obstacles, weights)
        self.low = deque()                          # the same with every point near the floor ahead
        self.out = None, np.empty((0, 3)), np.empty(0), np.empty(0, bool)      # what stands out: (position of the robot, points, seen at,
                                                    # by a ray that passes the arms at some distance)
        self.near = None                            # (position, points, weights, last seen, rays seen through, last seen by a ray that
                                                    # passes the arms at some distance)
        self.told_apart = -math.inf                 # when it last knew what only the L2 sees
        self.looked = None, None                    # time and position of the last cloud

    def _steady_floor(self, plane, stamp):
        """Is the known floor still right? Updates it with the measured plane, None: no floor in view.

        The floor does not jump. A plane that does is a low platform in front of the wheels, or the robot
        stands tilted on something. The IMU of the L2 tells them apart: a tilted robot feels it.
        A plane closer to a flat floor under the wheels always wins, so that a wrong start is corrected.
        """
        if plane is None:
            pass
        elif self.floor is None and stamp is not None and _height(plane) > FLOOR_START:
            self.floor, self.other_floor = np.zeros(3), (stamp, plane)      # switched on in front of a platform?
        elif self.floor is None or _height(plane) < _height(self.floor) - 0.01:
            self.floor, self.other_floor = plane, None
        elif _height(plane - self.floor) < FLOOR_JUMP:
            self.floor, self.other_floor = self.floor + 0.3 * (plane - self.floor), None
        elif stamp is not None:
            if self.other_floor is None or _height(plane - self.other_floor[1]) > FLOOR_JUMP \
                    or stamp < self.other_floor[0]:
                self.other_floor = stamp, plane
            elif stamp - self.other_floor[0] > (FLOOR_DOUBT if self._is_level(plane) else FLOOR_ADOPT) \
                    and not (self._is_level(self.floor) and not self._is_level(plane)):
                self.floor, self.other_floor = plane, None
        return (self.other_floor is None or stamp is None or stamp - self.other_floor[0] < FLOOR_DOUBT
                or self._is_level(self.floor))

    def on_gravity(self, up, share=0.01):
        """up: direction away from the earth in base_footprint, from the IMU; averaged over some 0.4 s."""
        slope = -np.array(up[:2]) / up[2]
        self.level = slope if self.level is None else self.level + share * (slope - self.level)

    def _is_level(self, plane):
        """Can this be the floor under the wheels? Only the IMU knows; without it the answer is no."""
        return (self.level is not None and np.hypot(*(plane[:2] - self.level)) < LEVEL_ERROR
                and abs(plane[2]) < FLOOR_JUMP)

    def _measure_noise(self, points, plane):
        """Range noise from the floor close by; every filter threshold follows it.

        Only points below the floor count: no carpet, platform or shoe can put any there.
        """
        p = points[np.hypot(points[:, 0], points[:, 1]) < 1.5]
        error = p[:, 2] - p[:, :2] @ plane[:2] - plane[2]
        eye = self.pose.position + SCAN_HEIGHT * self.pose.rotation[:, 2]
        error = (error * np.linalg.norm(p - eye, axis=1) / (eye[2] - p[:, 2]))[(error < 0) & (error > -0.12)]
        if len(error) >= 100:
            sigma = 1.4826 * float(np.median(-error))
            self.noise += 0.1 * (min(max(sigma, NOISE / 2), NOISE_MOST) - self.noise)

    def _not_own(self, points, shapes, margin):
        """Mask without points whose ray hits the robot itself: noise carried them out of its margin."""
        keep = np.ones(len(points), bool)
        near = np.flatnonzero(~outside(points, shapes, margin + 4 * self.noise))
        if len(near):
            eye = self.horizon.eye
            way = points[near] - eye
            far = np.linalg.norm(way, axis=1)
            ray, eyes, spread = way / far[:, None], np.broadcast_to(eye, way.shape), 4 * self.noise
            # Where the ray really hits the robot, nothing behind it can be seen.
            own = far > _larger_together(tuple(shapes), tuple(eye), 0.0).cast(eyes, ray) - spread
            # Where it only passes close by, noise carries a point no further than its spread along the ray.
            grown = _larger_together(tuple(shapes), tuple(eye), margin / 2)     # half: a whole margin would hide things before the base
            before = points[near] - np.minimum(spread, 0.9 * far)[:, None] * ray
            own |= (grown.cast(before, ray) < 2 * spread) | grown.holds(before)
            keep[near] = ~own
        return keep

    def _past_the_robot(self, points, moving):
        """Mask of the points before which there is nothing of the robot itself, neither body nor arms."""
        past = self.horizon.clear(points)
        way = points[past] - self.horizon.eye
        far = np.linalg.norm(way, axis=1)
        past[past] = _together(tuple(moving)).cast(np.broadcast_to(self.horizon.eye, way.shape), way / far[:, None]) > far
        return past

    def _arms(self, angles, lowered, holding):
        """RobotModel.moving, the same shapes until a joint has moved by a milliradian or the lift by a millimetre."""
        joints = [(arm, joint) for arm in sorted(angles) for joint in sorted(angles[arm])]
        at = [angles[arm][joint] for arm, joint in joints] + [lowered]
        what, before, shapes = self.arms
        if what != (joints, holding) or max(abs(a - b) for a, b in zip(at, before)) > 1e-3:
            shapes = self.robot.moving(angles, lowered, holding)
            self.arms = (joints, holding), at, shapes
        return shapes

    def _clear_of_the_arms(self, points, moving, reach=OUT_REACH):
        """Mask of the points whose rays pass a hand and what it holds at some distance, and of all that lie further away than reach.

        Past hanging arms the L2 does not look.
        """
        clear, eye = np.ones(len(points), bool), self.horizon.eye
        if self.ahead[0] is not moving:
            some = larger(moving, eye, self.limits.beside_arms)
            some = [s for s, half in zip(some, _halves(some)) if s.centre[0] + half[0] > ARMS_FRONT + 0.05]
            self.ahead = moving, Solids(some) if some and self.limits.beside_arms else None
        near = np.flatnonzero(np.hypot(points[:, 0], points[:, 1]) < reach) if self.ahead[1] else ()
        if len(near):
            way = points[near] - eye
            far = np.linalg.norm(way, axis=1)
            clear[near] = self.ahead[1].cast(np.broadcast_to(eye, way.shape), way / far[:, None]) > far
        return clear

    def _remember(self, obstacles, weights, stamp, where, lost):
        """(obstacles, weights) of this cloud and the last ones, seen from where the robot is now."""
        if self.kept and stamp < self.kept[-1][0]:  # the clock was set back
            self.kept.clear()
            self.near = None
        if where is not None:                       # points without a position would travel with the robot
            self.kept = deque(old for old in self.kept if old[1] is not None)
        if not lost:
            self.kept.append((stamp, where, obstacles, weights))
        while self.kept and stamp - self.kept[0][0] > self.limits.memory:
            self.kept.popleft()
        now = [(obstacles, weights)] if lost else []
        parts = [(_seen_from(where, then, points), _spread_turned(known, _yaw_between(then, where))) for _, then, points, known in self.kept] + now
        return np.vstack([points for points, _ in parts]), np.concatenate([known for _, known in parts])

    def _can_see(self, points, moving):
        """Mask of the places where the L2 would see an obstacle: not masked, not behind the robot itself, not even with a part of the cell.

        A post behind a held bottle stood at the edge of its shadow. The middle of the cell was in view, the post was not, and so it was
        forgotten, and the robot drove on until 4 mm before it (virtual drive, 2026-12-28). Every cell is asked once, for the arms mostly
        stand still while the robot drives: at a table 9 600 remembered points lay in 180 of them, and point by point that took 60 ms.
        """
        fixed, limits, pose = self.robot.fixed(), self.limits, np.array([np.append(s.centre, s.rotation) for s in moving])
        before, asked, answers = self.asked
        if before is None or before.shape != pose.shape or (np.abs(before - pose) > 0.005).any():
            before, asked, answers = pose, asked[:0], answers[:0]
        wanted, one, cell = np.unique(codes(points, limits.voxel), return_index=True, return_inverse=True)
        new = ~np.isin(wanted, asked)
        if new.any():
            middles, half = (np.floor(points[one[new]] / limits.voxel) + 0.5) * limits.voxel, limits.voxel / 2 * np.eye(3)
            places = np.concatenate([middles, *(middles + side for side in (*half, *-half))])
            asked = np.concatenate([asked, wanted[new]])
            answers = np.concatenate([answers, self._past_the_robot(places, moving).reshape(7, -1).all(axis=0)])
            order = np.argsort(asked)
            asked, answers = asked[order], answers[order]
        self.asked = before, asked, answers
        seen = answers[np.searchsorted(asked, wanted)][cell]
        for shapes, margin in ((fixed, limits.body_margin), (moving, limits.arm_margin)):
            seen[seen] = outside(points[seen], shapes, margin)
            seen[seen] = self._not_own(points[seen], shapes, margin)
        return seen

    def _grow_old_slowly(self, stamp, where):
        """While the robot stands, what it cannot see any more is remembered for up to 5 min instead of one.

        It had stood in a door for more than a minute. The table top beside its arm was forgotten, and the arm touched it when the
        robot turned (simulated homes from others, 2026-12-29). In motion the minute stays: wheels slip, and what is then remembered
        in the wrong place holds the robot.
        """
        (before, there), self.looked = self.looked, (stamp, where)
        if before is None or not 0.0 < stamp - before < 1.0:
            return
        if where != there and (where is None or there is None or np.abs(np.subtract(where, there)).max() > 0.002):
            return
        younger = (1.0 - STANDING_AGE) * (stamp - before)
        if self.near:
            then, points, weights, last, through, clear = self.near
            self.near = then, points, weights, last + younger, through, clear + younger
        then, known, seen, sound = self.out
        self.out = then, known, seen + younger * (stamp - seen >= self.limits.memory), sound       # what is in view is not older than that

    def _keep_near(self, stamp, where, present, moving, rays, lost):
        """(points, weights) of the last result around the robot that vanished from a place it cannot see, and when a ray that passes
        the arms at some distance has last seen something at each present point.

        Arms and body hide what is right beside them. Time alone does not remove such an obstacle: a ray has
        to pass through its place, or the robot has to move so that it can see the place again. A longer edge goes out of sight bit by
        bit, and what is still seen of a cell says nothing about its hidden part. While that replaced it, a robot that drove slowly past
        a board knew nothing of it beside its arm, turned, and came as close as 8 mm (virtual drive, 2026-12-29).
        """
        if not self.near:
            return (np.empty((0, 3)), np.empty((0, COLUMNS))), np.full(len(present), -math.inf)
        then, points, weights, last, through, clear = self.near
        points, weights = _seen_from(where, then, points), _spread_turned(weights, _yaw_between(then, where))
        some = (stamp - last < NEAR_AGE) & (np.hypot(points[:, 0], points[:, 1]) < OUT_REACH)
        seen_clear = _latest_in_cells_of(present, points[some], clear[some], self.limits.voxel)
        some[some] = outside(points[some], self.robot.fixed() + moving, 0.0)            # the arm is there now
        some[some] = ~self._can_see(points[some], moving)
        points, weights, last, through, clear = points[some], weights[some], last[some], through[some], clear[some]
        if lost:                                    # nobody knows from where these rays look
            return (points, weights), seen_clear
        if len(points):
            eye = self.pose.position + SCAN_HEIGHT * self.pose.rotation[:, 2]
            through += _seen_through(rays - eye, points - eye, 3.5 * self.noise + 0.01)
            stays = through < MIN_POINTS
            points, weights, last, through, clear = (points[stays], weights[stays], last[stays], np.maximum(through[stays], -6.0),
                                                     clear[stays])
        if len(points):
            here, room = (0.0, 0.0, 0.0), _seen_from((0.0, 0.0, 0.0), where, points)
            cell, counts = cells(room, self.limits.voxel)
            order, first = np.argsort(cell, kind="stable"), np.cumsum(counts) - counts
            some, room = _ends(room, weights[:, 0], cell, self.limits.voxel)
            last, clear = (np.maximum.reduceat(times[order], first)[cell[some]] for times in (last, clear))
            points, weights, through = _seen_from(where, here, room), weights[some], through[some]
        self.near = where, points, weights, last, through, clear
        return (points, weights), seen_clear

    def _note_near(self, obstacles, weights, seen_clear, stamp, where):
        """Remembers the present result for the moment when parts of it go out of sight.

        Not what only rays right beside a hand have met: that is mostly a point in the air, and once the hand hid it nothing could show any
        more that nothing is there. Three of those held the robot at a cupboard until the end (virtual drive, 2026-12-30).
        """
        known = self.near if self.near else (where, np.empty((0, 3)), np.empty((0, COLUMNS)), *[np.empty(0)] * 3)
        close = (np.hypot(obstacles[:, 0], obstacles[:, 1]) < OUT_REACH) & np.isfinite(seen_clear)
        n = int(close.sum())
        self.near = (where, np.vstack([known[1], obstacles[close]]), np.concatenate([known[2], weights[close]]),
                     np.concatenate([known[3], np.full(n, stamp)]), np.concatenate([known[4], np.zeros(n)]),
                     np.concatenate([known[5], seen_clear[close]]))

    def _low_ahead(self, points, stamp, where, lost):
        """Low things ahead that drown in the noise of a single cloud.

        Over all remembered clouds clearly more points of such a cell lie above 4 cm than the noise puts
        there over a carpet of 2 cm, which counts as floor.
        """
        near = ((points[:, 0] > FRONT) & (points[:, 0] < FRONT + LOW_AHEAD) & (np.abs(points[:, 1]) < 0.45)
                & (np.abs(points[:, 2]) < 0.05 + 3 * self.noise))
        if self.low and not 0 <= stamp - self.low[-1][0] < self.limits.memory:
            self.low.clear()
        now = [points[near]] if lost else []
        if not lost:
            self.low.append((stamp, where, points[near]))
        while self.low and stamp - self.low[0][0] > self.limits.memory:
            self.low.popleft()
        if 3 * self.noise <= 1.2 * self.limits.min_height:              # one cloud is enough
            return np.empty((0, 3))
        p = np.vstack([_seen_from(where, *old) for _, *old in self.low] + now)
        if not len(p):
            return p
        carpet = 0.5 * math.erfc((LOW_CUT - 0.02) / (0.85 * self.noise) / math.sqrt(2))     # seen from above at a slant
        size, found = self.limits.voxel, []
        for shift in ((0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5)):              # one of the grids fits a small thing best
            index, counts = cells(p[:, :2] + np.array(shift) * size, size)
            above = np.bincount(index, p[:, 2] > LOW_CUT)
            clear = carpet + LOW_SIGMAS * np.sqrt(carpet * (1 - carpet) / counts)
            those = np.flatnonzero((above >= LOW_POINTS) & (above > clear * counts))
            found.append(np.column_stack([np.bincount(index, p[:, i]) / counts for i in range(3)])[those])
        return np.vstack(found)

    def _every_point_out(self, points, clear, surfaces, moving, stamp, where):
        """(n, 3) cells of what stands out close to the robot, judged point by point before anything is averaged, and a mask
        of those that the L2 has seen within the last 2.5 s.

        The mean of a cell of 5 cm that a door handle fills lies only 3 cm in front of the leaf, and so the handle counted
        as leaf: just when it was in front of an arm. And beside the arms the L2 sees nothing, its view ends 94 degrees
        from its axis: when the robot had stopped in front of the handle, it was forgotten after 2.5 s, and the robot went
        on against it (simulation, 2026-12-24). A cloud holds only 2 to 7 points of a handle, so those of the last clouds
        count together, and those that lie where the L2 cannot see stay. A handle does not walk away.

        clear: mask of the points whose rays pass the arms at some distance. The others count only together with one of these, and are
        forgotten after 2.5 s: in the shadow of a hand they would add up while the robot stands.
        """
        close = np.flatnonzero(np.hypot(points[:, 0], points[:, 1]) < OUT_REACH)
        close = close[standing_out(points[close], surfaces, max(STANDS_OUT, 3 * self.noise), cell=0.005)]
        near, (then, known, seen, sound) = points[close], self.out
        if stamp is None or len(seen) and not 0 <= stamp - seen.max() < NEAR_AGE:
            known, seen, sound = known[:0], seen[:0], sound[:0]
        where = then if where is None else where
        known = _seen_from(where, then, known)
        free = outside(known, self.robot.fixed() + moving, 0.0)                         # where the robot is now, nothing is
        known, seen, sound = known[free], seen[free], sound[free]
        age = np.zeros(len(seen)) if stamp is None else stamp - seen
        stays = (age < self.limits.memory) | sound & (age < NEAR_AGE) & (np.hypot(known[:, 0], known[:, 1]) < OUT_REACH)
        old = np.flatnonzero(stays & (age >= self.limits.memory))
        if len(old):
            eye, axis = self.pose.position + SCAN_HEIGHT * self.pose.rotation[:, 2], self.pose.rotation[:, 2]
            way = known[old] - eye
            in_view = way @ axis > math.cos(VIEW) * np.linalg.norm(way, axis=1)
            in_view[in_view] = self._can_see(known[old[in_view]], moving)
            stays[old[in_view]] = False
        known = np.vstack([known[stays], near])
        self.out = (where, known, np.concatenate([seen[stays], np.full(len(near), 0.0 if stamp is None else stamp)]),
                    np.concatenate([sound[stays], clear[close]]))
        if not len(known):
            return known, np.zeros(0, bool)
        index, points_in_it = cells(known, self.limits.voxel)
        found = np.column_stack([np.bincount(index, column) / points_in_it for column in known.T])
        total, most, sound = _around(found, points_in_it, *OUT_AROUND, others=np.bincount(index, self.out[3]))
        present = np.bincount(index, np.concatenate([age[stays] < self.limits.memory, np.ones(len(near), bool)])) > 0
        found[:, 0] = _where_they_begin(known, index, points_in_it)
        # Right beside a handle the noise of the leaf would borrow its points: such a cell is much weaker than the handle's.
        sure = (total >= SURE_OUT) & (points_in_it >= STRAYS * most) & (sound >= 1)
        return found[sure], present[sure]

    def _out_in_a_door(self, obstacles, stood_out, measured, close, every_point):
        """What stands out from posts and leaf, so that two points of it are enough for the stop zones."""
        out = stood_out & standing_out(obstacles[:, :3], close, cell=0.005)
        return np.vstack([obstacles[out], np.repeat(obstacles[out & (measured >= SURE)], MIN_POINTS - 1, axis=0),
                          np.repeat(_flat(every_point), MIN_POINTS, axis=0)])

    def _forget_gripped(self, moving, holding, where):
        """What the gripper has just closed around was an obstacle a moment ago."""
        if tuple(holding) != self.holding:
            self.holding = tuple(holding)
            free = [outside(_seen_from(where, then, points), moving, self.limits.arm_margin) for _, then, points, _ in self.kept]
            self.kept = deque((stamp, then, points[keep], weights[keep])
                              for keep, (stamp, then, points, weights) in zip(free, self.kept))
            if self.near:
                then, points, *rest = self.near
                keep = outside(_seen_from(where, then, points), moving, self.limits.arm_margin)
                self.near = then, points[keep], *(part[keep] for part in rest)
            then, points, *rest = self.out          # forgotten here, it held the robot in a door for 60 s (2026-12-26)
            keep = outside(_seen_from(where, then, points), moving, self.limits.arm_margin)
            self.out = then, points[keep], *(part[keep] for part in rest)

    def _seen_turns(self, moving, angles, lowered, holding):
        """The arms mostly stand still while the robot drives, so the last answer is kept."""
        pose = [round(math.degrees(q)) for arm in sorted(angles) for _, q in sorted(angles[arm].items())]
        key = pose, round(lowered, 2), sorted((name, *np.round(up, 1)) for name, up in self.standing.items())
        if self.view[0] != key:
            self.view = key, seen_turns(self.robot.fixed(), moving, self.pose)
        return self.view[1]

    def process(self, points, angles, lowered, holding=(), stamp=None, where=None, surfaces=None, in_a_door=False, hidden_too=False,
                hands=False):
        """points: (n, 3) in base_footprint as measured; the next three as in RobotModel.moving.

        surfaces: (n, 2) what the small LiDAR sees, more exactly than the L2; None without it.
        in_a_door: a narrow one, on the measured line. There the motion gate guards the surfaces to half a centimetre with
        the small LiDAR, and the L2, which stops at 2 cm, guards only what stands out from them.
        hidden_too: the same beside furniture. There it also guards what the small LiDAR has seen and cannot see now.
        hands: the outline that the motion gate guards has a hand that carries something ahead of each arm.
        stamp: s, None: nothing is remembered. where: (x, y, yaw) of the robot in a fixed frame at that
        time, None: it stands still.

        If the position is missing only now and then, this cloud counts but is not remembered. It used to be kept at the
        last known position: posts of a narrow door then stood beside the arms, which hid them, and the robot waited in
        the door until they were forgotten after 60 s (simulation, 2026-12-24).
        """
        limits = self.limits
        lost = where is None and self.place is not None
        self.place = where = self.place if lost else where
        if stamp is not None:
            self._grow_old_slowly(stamp, where)
        # When a gripper closes, the object still stands on its surface, upright. After a restart nobody knows that any more, but the arm
        # carries upright. Without this a bottle that was gripped from 20 degrees above was an obstacle right in front of the robot.
        self.standing = {name: self.standing[name] if name in self.standing else self.robot.up_in_the_gripper(angles[name]) for name in holding}
        moving = self._arms(angles, lowered, self.standing)
        off_body = outside(points, self.robot.fixed(), limits.body_margin)
        off_arms = outside(points, moving, limits.arm_margin)
        rest = points[off_body & off_arms]
        rest = rest[self._not_own(rest, self.robot.fixed(), limits.body_margin)]
        rest = rest[self._not_own(rest, moving, limits.arm_margin)]
        # A beam that hits the edge of the tower with one part and the post of a door beside it with the other measures something in
        # between, right beside the robot. In a narrow door two such points were enough to stop it (simulation, 2026-12-27). Beside the
        # arms that made no difference, but what was dropped there was missing: the bottle touched a post and a board (2026-12-28).
        rest = rest[self.horizon.clear(rest)]

        plane = fit_floor(rest, limits, self.rng)
        seen = plane is not None
        before = self.floor
        sure = self._steady_floor(plane, stamp)     # without a floor in view the last one stays
        if before is not None and _height(self.floor - before) > FLOOR_JUMP / 2:
            self.kept.clear()                       # their heights belong to another floor
            self.low.clear()
            self.near = None
        if seen and self.other_floor is None:
            self._measure_noise(rest, self.floor)
        plane = np.zeros(3) if self.floor is None else self.floor
        rest = level(rest, plane)
        # The clearing cloud keeps far points: a ray must pass over a table that is gone to erase it.
        r = np.hypot(rest[:, 0], rest[:, 1])
        least = max(limits.min_height, 3 * self.noise)
        lowest = least + limits.height_per_metre * r
        candidates = rest[(rest[:, 2] >= lowest) & (rest[:, 2] <= limits.max_height) & (r <= limits.max_range)]
        if len(candidates):
            index, _ = cells(candidates[:, :2], 2 * limits.voxel)
            low = candidates[:, 2] < (top := max(limits.low_height, least + 0.05))
            counts = np.bincount(index, candidates[:, 2] < top + 0.15)     # a table top above does not count
            candidates = candidates[~low | (counts[index] >= limits.low_points)]
        clear = self._clear_of_the_arms(candidates, moving)
        ray = candidates - self.horizon.eye
        ray /= np.maximum(np.linalg.norm(ray, axis=1), 1e-9)[:, None]
        obstacles, weights = condense(candidates, np.column_stack([np.ones((len(candidates), 2)), clear, _apart(
            np.full(len(candidates), -self.noise ** 2), ray), np.zeros(len(candidates))]), limits.voxel)
        if surfaces is not None and stamp is not None:
            # The last 3 s do not show what a strut hides while the robot stands. Posts then stood out from nothing, and
            # the robot could not go back (simulation, 2026-12-24).
            surfaces = np.vstack([surfaces, self.scan.places(stamp, where)[:, :2]])
        covered = Covered(surfaces, STANDS_OUT, 0.01) if surfaces is not None and len(surfaces) else surfaces
        # How many points, how many of them stood out when they were measured, and how many came by rays that pass the arms at some
        # distance. Without a single one of those it is a beam that hit a hand with one part and the leaf of a door with the other: a
        # mug in the hand made such points 5 to 8 cm in front of the leaf, and they held the robot there for minutes (whole software,
        # 2026-12-29). What really stands there was seen before the hand came so close. With raised arms it is not left out: only the L2
        # guards them, and one of them grazed the edge of a table then (1 of 320 random drives). Later the odometry may be wrong: on the
        # threshold of a door the robot turned by some degrees and the wheels did not notice. The remembered posts then stood
        # out from the real ones, and held it for 60 s (simulation, 2026-12-25).
        weights[:, 1] *= 1.0 if surfaces is None else standing_out(obstacles, covered)
        if stamp is not None:
            self._forget_gripped(moving, holding, where)
            obstacles, weights = halves_together(*condense(*self._remember(obstacles, weights, stamp, where, lost), limits.voxel), limits.voxel)
            obstacles, weights = without_strays(obstacles, weights, limits.voxel, limits.lonely)
            if limits.memory:
                near, seen_clear = self._keep_near(stamp, where, obstacles, moving, points, lost)
                # What such a ray has seen once goes on counting while the robot stands and only rays right beside the hand still meet it.
                seen_clear[weights[:, 2] >= 1] = stamp
                weights[:, 2] = np.maximum(weights[:, 2], stamp - seen_clear < NEAR_AGE)
                if not lost:
                    self._note_near(obstacles, weights, seen_clear, stamp, where)
                obstacles, weights = condense(*(np.concatenate(both) for both in zip((obstacles, weights), near)), limits.voxel)
        obstacles, weights = without_strays(obstacles, weights, limits.voxel)
        obstacles, weights = (np.repeat(part, 1 + (weights[:, -1] > 0), axis=0) for part in (obstacles, weights))       # both halves
        if stamp is not None:
            if limits.memory:
                # Beside an arm that turns there are often only one or two cells, now and then in reach together. So each counts alone.
                well_seen = near[1][:, 0] >= SURE_OUT
                obstacles, weights = (np.vstack([now, np.repeat(then[well_seen], MIN_POINTS, axis=0)])
                                      for now, then in zip((obstacles, weights), near))
            low = self._low_ahead(rest, stamp, where, lost)
            obstacles = np.vstack([obstacles, np.repeat(low, MIN_POINTS, axis=0)])      # sure enough to count alone
        weights = np.vstack([weights, np.ones((len(obstacles) - len(weights), 1)) * [1, 1, 1, 0, 0, 0, 0]])
        patches = np.hstack([obstacles, _scatter(weights, self.noise)])
        confirmed = weights[:, 2] >= 1
        stood_out = (weights[:, 1] >= STOOD_OUT * weights[:, 0]) & confirmed
        known = not beyond_the_outline(moving, hands)           # what reaches further nobody else guards, neither in a door nor elsewhere
        alone, guarded = obstacles, patches[confirmed] if known else patches
        in_a_door = in_a_door and surfaces is not None and not lost and known
        if surfaces is not None:
            alone = obstacles[stood_out & standing_out(obstacles, covered)]
            close = surfaces[np.hypot(surfaces[:, 0], surfaces[:, 1]) < NEAR_THE_ROBOT]
            if not lost:
                every_point, present = self._every_point_out(candidates, clear, close, moving, stamp, where)
                # Before a door as well: with averages alone a handle showed up in every other cloud, and the robot knew
                # of it only when it was right beside it (simulation, 2026-12-24).
                alone = np.vstack([alone, every_point[present]])
                standing = self._out_in_a_door(patches, stood_out, weights[:, 0], close, every_point)
            if in_a_door:
                guarded = standing
        scanned = around = np.empty((0, 3))
        seen_behind, back = self.watch_rear and stamp is not None and self.scan.fresh(stamp), math.nan
        if seen_behind:
            scanned = self.scan.obstacles(stamp, where)
            counts = outside(scanned, moving, limits.arm_margin)                        # a hand low enough to be scanned
            both = counts                           # the motion gate guards posts and leaf; right behind the base counts twice
            if in_a_door:
                both = counts & ((scanned[:, 0] < REAR) & (np.abs(scanned[:, 1]) < RIGHT_BEHIND) | self.scan.hidden(stamp) & hidden_too)
            scanned, around = scanned[counts], scanned[both]
        near = np.vstack([guarded, _flat(around)])
        if seen_behind:
            back = back_free(near)

        nothing = LOOK_AHEAD, LOOK_ROUND, LOOK_ROUND, math.inf

        def free_way(points):
            return (*arms_free(points, moving, self.outline), body_ahead(points[:, :3])) if len(points) else nothing

        # Posts and walls do not go out of sight: the small LiDAR goes on seeing them, and the motion gate guards them. When
        # the word of door_path paused for 0.4 s, the posts were there for the stop latch and then gone again. It took that
        # for something hidden and went 12 cm back each time, until it knew no way any more (simulation, 2026-12-26).
        free = may_vanish = free_way(near)
        if stamp is not None and known:
            if surfaces is not None and not lost:
                # Close must be what stands out and the average of all, too: right ahead the L2 measures so densely that the
                # noise of a wall leaves points 4 to 8 cm in front of it, and they come and go.
                self.told_apart, may_vanish = stamp, free_way(standing)
                if may_vanish != nothing:
                    everything = free_way(np.vstack([patches, _flat(scanned)])) if in_a_door else free
                    may_vanish = tuple(map(max, everything, may_vanish))
            elif 0 <= stamp - self.told_apart < TOLD_APART:
                may_vanish = (math.nan,) * 4
        return Result(obstacles[confirmed], near[:, :3], thin(rest, limits.voxel), rest[self._clear_of_the_arms(rest, moving, math.inf)],
                      (math.degrees(math.atan(plane[0])), math.degrees(math.atan(plane[1])), float(plane[2])), seen, sure,
                      free[:3], tuple(map(min, self._seen_turns(moving, angles, lowered, holding), turns_behind(near[:, :3], moving, self.horizon.eye))),
                      back, alone, may_vanish,
                      {"points": len(points), "body": int((~off_body).sum()), "arms": int((off_body & ~off_arms).sum()),
                       "obstacles": len(candidates)})
