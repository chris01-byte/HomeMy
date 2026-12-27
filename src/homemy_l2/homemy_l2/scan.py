"""The scan of the STL-27L as a second view: only one height, but all around the robot. No ROS here.

ScanView: what is around the robot now. A scan replaces everything it can see at once. In its blind sectors, behind
struts and webs of the base, and behind other obstacles it sees nothing: what was there last is remembered until a ray
passes its place. PlaneMemory: every surface that it has seen in the last seconds, to tell what only the L2 sees.
Newcomers: who has stepped beside the robot since it came to a table.
"""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from .zones import MIN_POINTS

CELL = 0.03                     # m, one point per cell
SAME = 0.06                     # m along a ray: the same surface, several times the noise
BESIDE = 0.015                  # m beside a ray
WINDOW = 20                     # rays to each side that are looked at
STRAYS = 0.20                   # share of a neighbouring cell's rays below which a cell is only its noise
SCAN_AGE = 0.5                  # s; an older scan does not count at all
PLANE_MEMORY = 3.0              # s of scans: struts hide parts of a post, and the robot moves past at 0.05 m/s
PLANE_PAUSE = 0.25              # s between two of them
PLANE_BEAMS = 1100              # of each: more cost time and show nothing new at 3 cm
PLANE_REACH = 4.5               # m; a little more than max_range of the filter

STEPS, KEPT = (0.03, math.radians(6)), 80       # m or rad between two scans of a way to a table that are kept, and how many
PLACE, AROUND = 0.05, ((-1.8, 0.5), 2.0)        # m: size of the places around the robot, from behind it to ahead, and to each side
PAST = (0.04, 0.10), 0.12, 2    # m beside a place, the more the further it is (one tenth), and m behind it a scan must have looked past
                                # it, and so many scans: nothing stood there. The wheels count up to 3 % wrong on the way
BASE = (-0.24, 0.24), 0.34      # m; what ends in there is the robot's own base, or a hand that hangs low with the lift down
SWEPT = (-0.20, 0.20), 0.25     # m; where the base itself has been nothing stood
LEG, GOES = 0.10, 0.25          # m: a blind sector as wide as this hides a leg, two legs are at least as far from each other, and so far a
                                # foot goes on between two scans
APART, STANCE = 0.05, (0.35, 0.20)      # m between two legs, at least; from one middle to the other, at most; and usually
THICK = 0.08                    # m; so far a leg goes on in the blind sector out of which its edge looks. A few cm more are in space.PERSON
HOLD, AGAIN = 60.0, 1.0         # s somebody is believed to stand in there, and m from there he comes out again
RAYS = 6                        # beside each other must end on him, or bring nothing back in a blind sector. A leg catches 19 of them in 2 m.
                                # Beside an edge a scanner may measure 1 to 3 that end in the air, or its driver throws them away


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
        """where: (x, y, yaw) of the robot in a fixed frame at the time of the scan. None: it has never been known.

        A scan without it is left out as long as others had one: what is remembered would end up in the wrong place.
        """
        if where is None and self.where is not None:
            return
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
            for shape in self.body:                 # after wheels that slipped: where the robot is, nothing can be
                keep &= ~shape.inside(old)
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

    def places(self, stamp, where=None):
        """(n, 3) every place where it knows something, as seen from where the robot is now."""
        return self.seen_from(where, self.where, self.points) if self.fresh(stamp) else np.empty((0, 3))

    def obstacles(self, stamp, where=None):
        """The same as obstacles: two rays make a sure one, one alone may be noise."""
        return self._sure(self.places(stamp, where))

    def hidden(self, stamp):
        """Which of the obstacles the last scan did not see: behind a strut, for example. They are only remembered."""
        return self._sure(self.at < self.stamp if self.fresh(stamp) else np.empty(0, bool))

    def _sure(self, places):
        return np.repeat(places, np.where(self.rays >= 2, MIN_POINTS, 1), axis=0) if len(places) else places


class PlaneMemory:
    """Everything that the small LiDAR has seen in the last seconds, in the odometry frame."""

    def __init__(self):
        self.scans = deque()                    # (time, (n, 2) points)

    def update(self, scan, where):
        """where: (x, y, yaw) of the robot in the odometry frame at the time of the scan. Without it the scan is no use."""
        if where is None or self.scans and 0 <= scan.stamp - self.scans[-1][0] < PLANE_PAUSE:
            return
        if self.scans and scan.stamp < self.scans[-1][0]:       # the clock was set back
            self.scans.clear()
        step = max(1, len(scan.ranges) // PLANE_BEAMS)
        ranges = np.asarray(scan.ranges, float)[::step]
        good = np.isfinite(ranges) & (ranges > 0.05) & (ranges < PLANE_REACH)
        angles, far = scan.yaw + scan.angle_min + np.flatnonzero(good) * step * scan.increment, ranges[good]
        seen = np.column_stack([scan.position[0] + far * np.cos(angles), scan.position[1] + far * np.sin(angles)])
        c, s = math.cos(where[2]), math.sin(where[2])
        self.scans.append((scan.stamp, seen @ np.array([[c, s], [-s, c]]) + where[:2]))
        while self.scans[0][0] < scan.stamp - PLANE_MEMORY:
            self.scans.popleft()

    def around(self, where, stamp):
        """(n, 2) points seen from the robot at where (x, y, yaw); None without a fresh scan."""
        if where is None or not self.scans or stamp - self.scans[-1][0] > SCAN_AGE:
            return None
        points = np.vstack([p for _, p in self.scans]) - where[:2]
        c, s = math.cos(where[2]), math.sin(where[2])
        return points @ np.array([[c, -s], [s, c]])


class Newcomers:
    """Who has stepped beside the robot since it came to a table, where it stands still and an arm is about to swing.

    On the way there the scan has looked past many places around the robot. Nothing stood in those, so whatever stands there now has
    come since then: legs, above all. Walls, chairs, and the legs of the table were never such a place. In a blind sector nobody is
    seen. But whoever goes in there was seen right beside it before, and is believed to stand there until he comes out again.
    """

    def __init__(self):
        # (when, where the robot was, x, y and direction of the first ray in the odometry frame, angle between two rays, ranges)
        self.way = deque(maxlen=KEPT)
        self.free, self.seen, self.hidden = None, np.empty((0, 2)), []          # places in which nothing stood; who is seen; (when, where he went)

    def on_way(self, scan, where):
        """A scan from the way to the table. where: (x, y, yaw) of the robot in the odometry frame at its time."""
        c, s = math.cos(where[2]), math.sin(where[2])
        x, y = where[0] + c * scan.position[0] - s * scan.position[1], where[1] + s * scan.position[0] + c * scan.position[1]
        first = where[2] + scan.yaw + scan.angle_min
        if self.way and scan.stamp >= self.way[-1][0]:
            _, _, last_x, last_y, last_first, *_ = self.way[-1]
            if math.hypot(x - last_x, y - last_y) < STEPS[0] and abs(math.remainder(first - last_first, math.tau)) < STEPS[1]:
                return
        self.way.append((scan.stamp, tuple(where), x, y, first, scan.increment, np.array(scan.ranges, np.float32)))

    def stand(self, where, since=-math.inf):
        """The robot stands there now. Older scans than since do not count."""
        x, y = (np.arange(low, high, PLACE) + PLACE / 2 for low, high in (AROUND[0], (-AROUND[1], AROUND[1])))
        x, y = (axis.ravel() for axis in np.meshgrid(x, y, indexing="ij"))
        c, s = math.cos(where[2]), math.sin(where[2])
        x, y, past = where[0] + c * x - s * y, where[1] + s * x + c * y, np.zeros(len(x), int)
        for at, robot, from_x, from_y, first, between, ranges in self.way:
            if at < since:
                continue
            far = np.hypot(x - from_x, y - from_y)
            middle = np.rint((np.arctan2(y - from_y, x - from_x) - first) / between).astype(int)
            beside = np.minimum(PAST[0][0] + far / 10, PAST[0][1])
            half = np.ceil(np.arcsin(np.minimum(1.0, beside / np.maximum(far, 1e-3))) / between).astype(int)
            past += _nearest(ranges, middle, half) > far + PAST[1]
            c, s = math.cos(robot[2]), math.sin(robot[2])
            ahead, aside = c * (x - robot[0]) + s * (y - robot[1]), c * (y - robot[1]) - s * (x - robot[0])
            past[(ahead > SWEPT[0][0]) & (ahead < SWEPT[0][1]) & (np.abs(aside) < SWEPT[1])] += PAST[2]
        self.free = (past >= PAST[2]).reshape(round((AROUND[0][1] - AROUND[0][0]) / PLACE), -1)
        self.seen, self.hidden = np.empty((0, 2)), []

    def look(self, scan):
        """(n, 2) where somebody stands now who did not when the robot came, in base_footprint."""
        if self.free is None:
            return self.seen
        before, self.seen, blind = self.seen, self._new(scan), _blind(scan.ranges)
        gone = before[~_near(before, self.seen, GOES)]
        if self._hides(gone, scan, blind):      # and perhaps half a step further, wherever that is
            self.hidden.append((scan.stamp, np.vstack([gone + [x, y] for x in (-GOES / 2, GOES / 2) for y in (-GOES / 2, GOES / 2)])))
        self.hidden = [(at, there) for at, there in self.hidden if 0 <= scan.stamp - at < HOLD and not _near(there, self.seen, AGAIN).any()]
        return np.vstack([self.seen, self._unseen(self.seen, scan, blind), *(there for _, there in self.hidden)])

    @staticmethod
    def _unseen(points, scan, blind):
        """Where in a blind sector the rest of him may be: a second leg if only one is seen, and the rest of a leg of which the edge looks out.

        In 5 of 1200 calculated visits a leg that was hidden stood 20 cm nearer to the arm than the other one (2026-12-27).
        """
        if not len(points):
            return points

        def ray(places):
            angles = np.arctan2(places[:, 1] - scan.position[1], places[:, 0] - scan.position[0]) - scan.yaw - scan.angle_min
            return np.rint(angles / scan.increment).astype(int)

        legs = np.split(points, np.flatnonzero(np.hypot(*np.diff(points, axis=0).T) > APART) + 1)
        middle = np.array([leg.mean(axis=0) for leg in legs])
        away = np.hypot(*(middle[:, None] - middle[None]).transpose(2, 0, 1))          # two parts of one leg are nearer than LEG
        alone, edge = ~((away > LEG) & (away < STANCE[0])).any(axis=1), blind[(ray(points)[:, None] + [-3, 3]) % len(blind)].any(axis=1)
        around = np.arange(24) * math.tau / 24
        around = np.column_stack([np.cos(around), np.sin(around)])
        places = np.vstack([(middle[alone][:, None] + STANCE[1] * around).reshape(-1, 2), (points[edge][:, None] + THICK * around).reshape(-1, 2)])
        return places[blind[ray(places) % len(blind)]]

    def _new(self, scan):
        """Where rays of this scan end in places in which nothing stood."""
        ranges = np.asarray(scan.ranges, float)
        angles = scan.yaw + scan.angle_min + scan.increment * np.arange(len(ranges))
        hit = np.isfinite(ranges) & (ranges < AROUND[1] + 1.0)
        x, y = scan.position[0] + ranges[hit] * np.cos(angles[hit]), scan.position[1] + ranges[hit] * np.sin(angles[hit])
        i, j = np.floor((x - AROUND[0][0]) / PLACE).astype(int), np.floor((y + AROUND[1]) / PLACE).astype(int)
        there = (i >= 0) & (i < self.free.shape[0]) & (j >= 0) & (j < self.free.shape[1])
        there &= ~((x > BASE[0][0]) & (x < BASE[0][1]) & (np.abs(y) < BASE[1]))
        there[there] = self.free[i[there], j[there]]
        found = np.column_stack([x[there], y[there]])
        part = np.cumsum(np.hypot(*np.diff(found, axis=0, prepend=found[:1]).T) > APART)
        return found[np.bincount(part)[part] >= RAYS] if len(found) else found

    @staticmethod
    def _hides(points, scan, blind):
        """May somebody who stood there have gone into a blind sector? A step from there one must be wide enough for a leg."""
        x, y = points[:, 0] - scan.position[0], points[:, 1] - scan.position[1]
        far, full = np.maximum(np.hypot(x, y), GOES), len(blind)
        middle = np.rint((np.arctan2(y, x) - scan.yaw - scan.angle_min) / scan.increment).astype(int) % full
        half = np.ceil(np.arcsin(GOES / far) / scan.increment).astype(int)
        total = np.concatenate([[0], np.cumsum(np.tile(blind, 3))])
        return bool(((total[middle + full + half + 1] - total[middle + full - half]) * scan.increment * far >= LEG).any())


def _near(points, others, far):
    """Which of the points have one of the others so near?"""
    return (np.hypot(*(points[:, None] - others[None]).transpose(2, 0, 1)) < far).any(axis=1)


def _blind(ranges):
    """Which rays lie in a blind sector: RAYS or more beside each other bring nothing back. A single one gets lost anywhere."""
    lost = np.isnan(np.asarray(ranges, float))
    whole = np.all([np.roll(lost, -k) for k in range(RAYS)], axis=0)            # so many of them from this one on
    return np.any([np.roll(whole, k) for k in range(RAYS)], axis=0)


def _nearest(ranges, middle, half):
    """The shortest range up to half rays beside the middle one, for many places at once; 0 where one of them is blind."""
    full, half = len(ranges), np.minimum(half, len(ranges) // 2)
    lowest = [np.tile(np.where(_blind(ranges), 0.0, np.where(np.isnan(ranges), np.inf, ranges)), 3)]
    while 2 ** len(lowest) <= 2 * half.max() + 1:                               # lowest[k][i]: the shortest of the 2 ** k from i on
        lowest.append(np.minimum(lowest[-1][:-2 ** (len(lowest) - 1)], lowest[-1][2 ** (len(lowest) - 1):]))
    start, count, found = middle % full + full - half, 2 * half + 1, np.empty(len(middle))
    power = np.floor(np.log2(count)).astype(int)
    for k in np.unique(power):
        these = power == k
        found[these] = np.minimum(lowest[k][start[these]], lowest[k][start[these] + count[these] - 2 ** k])
    return found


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
