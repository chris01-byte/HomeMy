"""From an L2 cloud to obstacles: without the robot itself and without the floor. No ROS here.

Everything works in base_footprint (x forward, y left, z up, origin on the floor).
"""

import math
from dataclasses import dataclass, field

import numpy as np

from .shapes import Shape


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


@dataclass
class Result:
    obstacles: np.ndarray           # (n, 3), z is the height above the floor
    clearing: np.ndarray            # (n, 3) everything seen that is not the robot, for ray tracing
    surroundings: np.ndarray        # the same with every point, for measuring
    floor: tuple                    # (tilt forward in deg, tilt to the left in deg, height at the centre in m)
    floor_seen: bool
    arms_free: tuple                # (forward in m, turning left in rad, turning right in rad) before an arm touches
    counts: dict = field(default_factory=dict)


def outside(points, shapes, margin):
    """Mask of the points that lie in none of the shapes."""
    keep = np.ones(len(points), bool)
    for shape in shapes:
        near = np.flatnonzero(keep & (np.abs(points - shape.centre) <= shape.reach() + 2 * margin).all(axis=1))
        keep[near[shape.inside(points[near], margin)]] = False
    return keep


RINGS = (0.55, 0.8, 1.2, 1.7, 2.5)     # m from the robot's centre
NEAR_RINGS = 3                          # the floor must begin within these; further away it could be anything flat
PRIOR_TILT, PRIOR_OFFSET, NOISE = math.radians(2.0), 0.01, 0.01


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


def cells(points, size):
    """Number of the cell of every point, and how many points each cell has."""
    key = np.floor(points / size).astype(np.int64) + (1 << 20)
    code = np.zeros(len(points), np.int64)
    for column in key.T:
        code = (code << 21) | column
    _, index, counts = np.unique(code, return_inverse=True, return_counts=True)
    return index, counts


def thin(points, size):
    """Keep the point nearest to the robot in every cell."""
    if not len(points):
        return points
    order = np.argsort(np.hypot(points[:, 0], points[:, 1]), kind="stable")
    index, _ = cells(points[order], size)
    return points[np.sort(order[np.unique(index, return_index=True)[1]])]


REACH_MARGIN = 0.03             # m around arms and held object when looking ahead
LOOK_AHEAD = 0.8                # m
LOOK_ROUND = math.radians(60)
TURN_STEP = math.radians(4)


def arms_free(obstacles, moving):
    """How far the robot can drive forward or turn before an arm or a held object touches an obstacle.

    The stop zones of the collision monitor begin at the base, but arms and objects reach beyond it.
    Heights count: an arm may pass above a table.
    """
    forward, turns = LOOK_AHEAD, [LOOK_ROUND, LOOK_ROUND]
    r, angles = np.hypot(obstacles[:, 0], obstacles[:, 1]), np.arange(TURN_STEP, LOOK_ROUND + 1e-9, TURN_STEP)
    for s in moving:
        grown = Shape(s.kind, s.rotation, s.centre, s.size + REACH_MARGIN * (2 if s.kind == "box" else np.array([1, 2])))
        reach = grown.reach()
        level_with = np.abs(obstacles[:, 2] - s.centre[2]) < reach
        ahead = obstacles[level_with & (np.abs(obstacles[:, 1] - s.centre[1]) < reach)
                          & (obstacles[:, 0] > s.centre[0] - reach) & (obstacles[:, 0] < s.centre[0] + reach + LOOK_AHEAD)]
        if len(ahead):
            way = grown.cast(ahead, np.tile([-1.0, 0.0, 0.0], (len(ahead), 1)))
            way[grown.inside(ahead)] = 0.0                  # from inside, cast gives the way out
            forward = min(forward, float(way.min()))
        around = obstacles[level_with & (np.abs(r - math.hypot(s.centre[0], s.centre[1])) < reach)]
        for i, side in enumerate((1, -1)):
            tried = angles[angles < turns[i] + 1e-6]
            if not len(around) or not len(tried):
                continue
            c, n = np.cos(side * tried)[:, None], np.sin(side * tried)[:, None]
            x, y = around[:, 0], around[:, 1]               # the obstacles as seen after turning
            seen = np.stack([c * x + n * y, c * y - n * x, np.broadcast_to(around[:, 2], (len(tried), len(x)))], axis=-1)
            hit = grown.inside(seen.reshape(-1, 3)).reshape(len(tried), -1).any(axis=1)
            if hit.any():
                turns[i] = float(tried[np.argmax(hit)] - TURN_STEP)
    return forward, turns[0], turns[1]


class ObstacleFilter:
    def __init__(self, robot, limits=None, seed=0):
        self.robot, self.limits = robot, limits or FilterLimits()
        self.rng = np.random.default_rng(seed)

    def process(self, points, angles, lowered, holding=()):
        """points: (n, 3) in base_footprint as measured; the rest as in RobotModel.moving."""
        limits = self.limits
        moving = self.robot.moving(angles, lowered, holding)
        off_body = outside(points, self.robot.fixed(), limits.body_margin)
        off_arms = outside(points, moving, limits.arm_margin)
        rest = points[off_body & off_arms]

        plane = fit_floor(rest, limits, self.rng)
        seen = plane is not None
        plane = plane if seen else np.zeros(3)      # flat floor under the wheels: rather too many obstacles
        rest = level(rest, plane)
        # The clearing cloud keeps far points: a ray must pass over a table that is gone to erase it.
        r = np.hypot(rest[:, 0], rest[:, 1])
        lowest = limits.min_height + limits.height_per_metre * r
        candidates = rest[(rest[:, 2] >= lowest) & (rest[:, 2] <= limits.max_height) & (r <= limits.max_range)]
        if len(candidates):
            index, counts = cells(candidates[:, :2], 2 * limits.voxel)
            low = candidates[:, 2] < limits.low_height
            candidates = candidates[~low | (counts[index] >= limits.low_points)]
        obstacles = thin(candidates, limits.voxel)
        return Result(obstacles, thin(rest, limits.voxel), rest,
                      (math.degrees(math.atan(plane[0])), math.degrees(math.atan(plane[1])), float(plane[2])), seen,
                      arms_free(obstacles, moving),
                      {"points": len(points), "body": int((~off_body).sum()), "arms": int((off_body & ~off_arms).sum()),
                       "obstacles": len(candidates)})
