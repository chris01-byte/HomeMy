"""Where the robot really stands: its wheels count the way, and the small LiDAR puts them right. No ROS here.

What the L2 has seen is remembered in the odometry frame: the table top that an arm hides now, what stands out beside a door, what lies
behind the robot. If the wheels are wrong, all of that lies in the wrong place. A threshold of 5 mm turned the robot by 26 degrees while
they counted 6 the other way and 11 cm too much. The way back seemed free, and an arm touched the plate of a console that had been seen
half a minute before (simulated homes from others, 2026-12-29).

So every scan is laid on an earlier one, until its rays end on the surfaces that the earlier one has seen. In a direction in which these
hold nothing, as along a smooth hall, the wheels count alone. While they stand still, so does the robot.
"""

import math
from collections import deque

import numpy as np

BUNDLES, SAME = 720, 0.05       # directions around the robot, and m between rays of one that are averaged
REACH = 6.0                     # m
PIECE, RAYS, FLAT = 0.10, (3, 25), 0.02     # m and directions to each side that make a piece of a surface, and m by which it may be uneven
GATES = 0.20, 0.12, 0.08, 0.05, 0.05, 0.05, 0.05        # m between a ray's end and its surface that still count, step by step
DOUBT = 0.03                    # m; what lies further off counts half or less
ENOUGH, FITS = 30, 0.5          # rays, and share of those that meet a known surface at all
# What holds a direction: the squared cosines between it and the surfaces, added up. Along a smooth hall noise makes 0.5 of them, between
# the posts of a door there are 8 to 13. All but a third have to be there without the 90 degrees that hold it best: the only thing that held
# the robot along a hall was a person, who walked slowly ahead of it, and took it along (calculated, 2026-12-30).
HOLDS, WELL, SECTORS = 3.0, 100.0, 12
NEXT, NEXT_TURN = 0.25, math.radians(45)        # so far from where the picture was taken a new one is
TRIES, LOST = 5, 0.5            # scans that did not fit, or s without one, after which it begins with a new picture
LATE = 0.06                     # s that the middle of a scan is older than its stamp: half a turn of the scanner and its way to the computer. Seen
                                # in the whole simulation when the robot starts and stops: 0.06 to 0.09 (2026-12-30)
STILL = 0.002                   # m and rad


def onward(a, b):
    """The pose b, as seen from a, in the frame in which a is given. Poses are (x, y, yaw)."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2]


def seen_from(a, b):
    """The pose b as seen from a."""
    c, s, x, y = math.cos(a[2]), math.sin(a[2]), b[0] - a[0], b[1] - a[1]
    return c * x + s * y, c * y - s * x, b[2] - a[2]


def bundled(scan):
    """(directions as seen from the robot, mean ranges with NaN where there is none, angle between two of them)."""
    ranges = np.asarray(scan.ranges, float)
    each = max(1, len(ranges) // BUNDLES)
    rays = ranges[:len(ranges) // each * each].reshape(-1, each)
    rays = np.where((rays > 0.05) & (rays < REACH), rays, 1e3)              # also for NaN
    middle = np.sort(rays, axis=1)[:, (each - 1) // 2]
    near = (np.abs(rays - middle[:, None]) < SAME) & (rays < REACH)
    count = near.sum(axis=1)
    mean = np.where(near, rays, 0.0).sum(axis=1) / np.maximum(count, 1)
    angles = scan.yaw + scan.angle_min + scan.increment * (np.arange(len(rays)) * each + (each - 1) / 2)
    return angles, np.where(2 * count >= each, mean, np.nan), scan.increment * each


def ends(angles, ranges):
    """(n, 2) where the rays end, as seen from the scanner."""
    there = np.isfinite(ranges)
    return np.column_stack([ranges[there] * np.cos(angles[there]), ranges[there] * np.sin(angles[there])])


class Picture:
    """The surfaces that one scan has seen: for every direction the middle, the course, and the length of the piece on which its ray ended."""

    def __init__(self, scan):
        angles, ranges, self.step = bundled(scan)
        self.first, n, there = angles[0], len(angles), np.isfinite(ranges)
        far = np.where(there, ranges, 0.0)
        x, y = far * np.cos(angles), far * np.sin(angles)
        half = np.clip(np.ceil(PIECE / np.maximum(far * self.step, 1e-3)), *RAYS).astype(int)
        begin, end = np.arange(n) + n - half, np.arange(n) + n + half + 1

        def around(values):
            total = np.concatenate([[0.0], np.cumsum(np.tile(values, 3))])
            return total[end] - total[begin]

        rays = around(there.astype(float))
        some = np.maximum(rays, 1)
        mx, my = around(x) / some, around(y) / some
        xx, xy, yy = around(x * x) / some - mx * mx, around(x * y) / some - mx * my, around(y * y) / some - my * my
        course, apart = 0.5 * np.arctan2(2 * xy, xx - yy), np.hypot(xx - yy, 2 * xy)
        thick, long = (np.sqrt(np.maximum((xx + yy + sign * apart) / 2, 0.0)) for sign in (-1, 1))
        self.middle, self.along = np.column_stack([mx, my]), np.column_stack([np.cos(course), np.sin(course)])
        self.across = np.column_stack([-self.along[:, 1], self.along[:, 0]])
        self.good, self.half = there & (rays >= 0.7 * (end - begin)) & (thick < FLAT) & (long > 2 * thick), 2 * long + 0.03

    def place(self, points, start):
        """Where in this picture is a scanner whose rays end at these points? None: they do not fit. start: where it is by the wheels."""
        at = np.array(start, float)
        for gate in GATES:
            c, s = math.cos(at[2]), math.sin(at[2])
            turned = points @ np.array([[c, s], [-s, c]])
            seen = turned + at[:2]
            i = np.rint((np.arctan2(seen[:, 1], seen[:, 0]) - self.first) / self.step).astype(int) % len(self.good)
            off = seen - self.middle[i]
            beside = (off * self.across[i]).sum(axis=1)
            meets = self.good[i] & (np.abs((off * self.along[i]).sum(axis=1)) < self.half[i])
            fits = meets & (np.abs(beside) < gate)
            if fits.sum() < max(ENOUGH, FITS * meets.sum()):
                return None
            beside, across, arm = beside[fits], self.across[i[fits]], turned[fits]
            weight = 1.0 / (1.0 + (beside / DOUBT) ** 2)
            moves = np.column_stack([across, arm[:, 0] * across[:, 1] - arm[:, 1] * across[:, 0]])
            held, ways = np.linalg.eigh((moves * weight[:, None]).T @ moves)
            pull, by_wheels = -(moves * weight[:, None]).T @ beside, np.array(start) - at
            sure = held > HOLDS
            if sure[0] and held[0] < WELL:
                where = ((np.arctan2(seen[fits, 1], seen[fits, 0]) / math.tau + 0.5) * SECTORS).astype(int) % SECTORS
                share = np.bincount(where, weight * (moves @ ways[:, 0]) ** 2, SECTORS)
                sure[0] = held[0] - (share + np.roll(share, 1) + np.roll(share, -1)).max() > HOLDS / 3
            step = ways @ np.where(sure, ways.T @ pull / np.maximum(held, 1e-9), ways.T @ by_wheels)
            at += step
            if gate == GATES[-1] and np.abs(step).max() < 2e-4:
                break
        return tuple(at.tolist())


class Footing:
    """Poses are (x, y, yaw) of the robot in the odometry frame. late: see LATE."""

    def __init__(self, late=LATE):
        self.late = late
        self.forget()

    def forget(self):
        """Somebody has moved the robot, and the wheels did not count."""
        self.off = 0.0, 0.0, 0.0                # where the odometry frame lies in the one in which the robot really moves
        self.lately = deque(maxlen=30)          # (time, that) of the last scans
        self.picture = None                     # (its surfaces, where the scanner stood)
        self.before = self.wheels = None        # at the last scan, and at the last one that was laid on the picture
        self.seen_at, self.failed = -math.inf, 0

    def update(self, scan, wheels):
        """A scan of the small LiDAR, and where the robot was at that time by its wheels. Returns where it really was when it saw that."""
        if wheels is None:
            return None
        since, self.seen_at = scan.stamp - self.seen_at, scan.stamp
        lost = not 0.0 < since < LOST
        then = wheels if lost else onward(wheels, tuple(-self.late / max(since, self.late) * d for d in seen_from(self.before, wheels)))
        self.before = wheels
        if lost or np.abs(np.subtract(wheels, self.wheels)).max() > STILL:
            self.wheels = wheels
            self._look(scan, then, lost)
        self.lately.append((scan.stamp - self.late, self.off))
        return onward(self.off, then)

    def _look(self, scan, wheels, lost):
        mount = scan.position[0], scan.position[1], 0.0
        eye, near = onward(onward(self.off, wheels), mount), False
        if self.picture and not lost:
            surfaces, taken_at = self.picture
            found = surfaces.place(ends(*bundled(scan)[:2]), seen_from(taken_at, eye))
            self.failed = 0 if found else self.failed + 1
            if found:
                eye = onward(taken_at, found)
                robot = onward(eye, seen_from(mount, (0.0, 0.0, 0.0)))
                self.off = onward(robot, seen_from(wheels, (0.0, 0.0, 0.0)))
            near = math.hypot(*found[:2]) < NEXT and abs(found[2]) < NEXT_TURN if found else self.failed < TRIES
        if not near:
            self.picture, self.failed = (Picture(scan), eye), 0

    @property
    def slipped(self):
        """m and rad by which the wheels were wrong during the last 3 s."""
        if self.wheels is None:
            return 0.0, 0.0
        before, now = (onward(off, self.wheels) for off in (self.lately[0][1], self.off))
        return math.hypot(now[0] - before[0], now[1] - before[1]), now[2] - before[2]

    def where(self, stamp, wheels):
        """Where the robot really was at that time, if it was there by its wheels."""
        if wheels is None:
            return None
        off = self.off
        for (before, a), (after, b) in zip(self.lately, list(self.lately)[1:]):
            if before <= stamp < after:
                share = (stamp - before) / (after - before)
                off = tuple(p + share * (q - p) for p, q in zip(a, b))
        return onward(off, wheels)
