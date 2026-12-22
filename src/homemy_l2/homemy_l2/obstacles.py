"""From an L2 cloud to obstacles: without the robot itself and without the floor. No ROS here.

Everything works in base_footprint (x forward, y left, z up, origin on the floor).
"""

import math
from collections import deque
from dataclasses import dataclass, field
from itertools import product

import numpy as np

from .frames import SCAN_HEIGHT, Pose
from .shapes import Shape, Solids
from .zones import MIN_POINTS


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


@dataclass
class Result:
    obstacles: np.ndarray           # (n, 3), z is the height above the floor
    clearing: np.ndarray            # (n, 3) everything seen that is not the robot, for ray tracing
    surroundings: np.ndarray        # the same with every point, for measuring
    floor: tuple                    # (tilt forward in deg, tilt to the left in deg, height at the centre in m)
    floor_seen: bool
    floor_sure: bool                # False: the floor differs lastingly from the known one, do not use this
    arms_free: tuple                # (forward in m, turning left in rad, turning right in rad) before an arm touches
    turns_seen: tuple               # (left, right) in rad: how far the L2 sees the way of the arms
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
LOOK_ROUND = math.radians(76)       # more than a turn of 1 rad/s needs to stop
TURN_STEP = math.radians(4)


def arms_free(obstacles, moving):
    """How far the robot can drive forward or turn before an arm or a held object touches an obstacle.

    The stop zones of the collision monitor begin at the base, but arms and objects reach beyond it.
    Heights count: an arm may pass above a table. One point alone may be noise, as in the zones.
    """
    turns, ways = [LOOK_ROUND, LOOK_ROUND], np.full(len(obstacles), LOOK_AHEAD)      # way of every point
    r, angles = np.hypot(obstacles[:, 0], obstacles[:, 1]), np.arange(TURN_STEP, LOOK_ROUND + 1e-9, TURN_STEP)
    for s in moving:
        grown = Shape(s.kind, s.rotation, s.centre, s.size + REACH_MARGIN * (2 if s.kind == "box" else np.array([1, 2])))
        reach = grown.reach()
        level_with = np.abs(obstacles[:, 2] - s.centre[2]) < reach
        those = np.flatnonzero(level_with & (np.abs(obstacles[:, 1] - s.centre[1]) < reach)
                               & (obstacles[:, 0] > s.centre[0] - reach)
                               & (obstacles[:, 0] < s.centre[0] + reach + LOOK_AHEAD))
        ahead = obstacles[those]
        if len(ahead):
            way = grown.cast(ahead, np.tile([-1.0, 0.0, 0.0], (len(ahead), 1)))
            way[grown.inside(ahead)] = 0.0                  # from inside, cast gives the way out
            ways[those] = np.minimum(ways[those], way)
        around = obstacles[level_with & (np.abs(r - math.hypot(s.centre[0], s.centre[1])) < reach)]
        for i, side in enumerate((1, -1)):
            tried = angles[angles < turns[i] + 1e-6]
            if not len(around) or not len(tried):
                continue
            c, n = np.cos(side * tried)[:, None], np.sin(side * tried)[:, None]
            x, y = around[:, 0], around[:, 1]               # the obstacles as seen after turning
            seen = np.stack([c * x + n * y, c * y - n * x, np.broadcast_to(around[:, 2], (len(tried), len(x)))], axis=-1)
            hit = grown.inside(seen.reshape(-1, 3)).reshape(len(tried), -1).sum(axis=1) >= MIN_POINTS
            if hit.any():
                turns[i] = float(tried[np.argmax(hit)] - TURN_STEP)
    forward = float(np.partition(ways, MIN_POINTS - 1)[MIN_POINTS - 1]) if len(ways) >= MIN_POINTS else LOOK_AHEAD
    return forward, turns[0], turns[1]


REACHING_OUT = 0.40             # m from the robot's centre; what stays within turns inside the stop zones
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
        outer.append(corners[np.hypot(corners[:, 0], corners[:, 1]) > REACHING_OUT])
        arm += [s.centre[1] > 0] * len(outer[-1])
    outer = np.vstack(outer) if outer else np.empty((0, 3))
    if not len(outer):
        return LOOK_ROUND, LOOK_ROUND
    own = Solids([s for s in fixed if not s.inside(eye[None])[0]] + moving)
    angles = np.arange(TURN_STEP, LOOK_ROUND + 1e-9, TURN_STEP)
    found = []
    for side in (1, -1):
        c, n = np.cos(side * angles)[:, None], np.sin(side * angles)[:, None]
        x, y = outer[:, 0], outer[:, 1]
        way = np.stack([c * x - n * y, n * x + c * y, np.broadcast_to(outer[:, 2], (len(angles), len(x)))], axis=-1) - eye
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


class ObstacleFilter:
    """pose: where the L2 sits on the robot, for the part of the surroundings that the robot itself hides."""

    def __init__(self, robot, limits=None, seed=0, pose=None):
        self.robot, self.limits, self.pose = robot, limits or FilterLimits(), pose or Pose.mounted()
        self.rng = np.random.default_rng(seed)
        self.view = None, (0.0, 0.0)
        self.floor = None                           # smoothed plane
        self.other_floor = None                     # (since when, plane) of one that differs
        self.level = None                           # slope of a level floor as the IMU feels it
        self.holding = ()
        self.kept = deque()                         # (stamp, position of the robot, obstacles)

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

    def _remember(self, obstacles, stamp, where):
        """Obstacles of the last clouds, seen from where the robot is now."""
        if self.kept and not 0 <= stamp - self.kept[-1][0] < self.limits.memory:
            self.kept.clear()
        if where is None and self.kept:             # one missed lookup: the last known position
            where = self.kept[-1][1]
        elif where is not None:                     # points without a position would travel with the robot
            self.kept = deque(old for old in self.kept if old[1] is not None)
        self.kept.append((stamp, where, obstacles))
        while stamp - self.kept[0][0] > self.limits.memory:
            self.kept.popleft()
        return thin(np.vstack([_seen_from(where, *old) for _, *old in self.kept]), self.limits.voxel)

    def _forget_gripped(self, moving, holding, where):
        """What the gripper has just closed around was an obstacle a moment ago."""
        if tuple(holding) != self.holding:
            self.holding = tuple(holding)
            self.kept = deque((stamp, then, points[outside(_seen_from(where, then, points), moving, self.limits.arm_margin)])
                              for stamp, then, points in self.kept)

    def _seen_turns(self, moving, angles, lowered, holding):
        """The arms mostly stand still while the robot drives, so the last answer is kept."""
        pose = [round(math.degrees(q)) for arm in sorted(angles) for _, q in sorted(angles[arm].items())]
        key = pose, round(lowered, 2), sorted(holding)
        if self.view[0] != key:
            self.view = key, seen_turns(self.robot.fixed(), moving, self.pose)
        return self.view[1]

    def process(self, points, angles, lowered, holding=(), stamp=None, where=None):
        """points: (n, 3) in base_footprint as measured; the next three as in RobotModel.moving.

        stamp: s, None: nothing is remembered. where: (x, y, yaw) of the robot in a fixed frame at that
        time, None: it stands still.
        """
        limits = self.limits
        moving = self.robot.moving(angles, lowered, holding)
        off_body = outside(points, self.robot.fixed(), limits.body_margin)
        off_arms = outside(points, moving, limits.arm_margin)
        rest = points[off_body & off_arms]

        plane = fit_floor(rest, limits, self.rng)
        seen = plane is not None
        sure = self._steady_floor(plane, stamp)     # without a floor in view the last one stays
        plane = np.zeros(3) if self.floor is None else self.floor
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
        if stamp is not None:
            self._forget_gripped(moving, holding, where)
            obstacles = self._remember(obstacles, stamp, where)
        return Result(obstacles, thin(rest, limits.voxel), rest,
                      (math.degrees(math.atan(plane[0])), math.degrees(math.atan(plane[1])), float(plane[2])), seen, sure,
                      arms_free(obstacles, moving), self._seen_turns(moving, angles, lowered, holding),
                      {"points": len(points), "body": int((~off_body).sum()), "arms": int((off_body & ~off_arms).sum()),
                       "obstacles": len(candidates)})
