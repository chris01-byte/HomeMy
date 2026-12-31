"""Localization logic of HomeMy without ROS.

Two parts:

- which mode the localization should be in: mapping with slam_toolbox,
  holding the last SLAM map until it is saved, or navigating on the saved
  map with AMCL;
- whether the position on the saved map can be trusted ("ready").

The readiness check follows the Amadeus lesson of 2026-08-15: AMCL reported
a pose 1.95 m off with a small covariance, because unknown map cells had
been loaded as free. A covariance alone is therefore no proof. HomeMy also
requires that most LiDAR endpoints land next to an occupied map cell.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from collections import deque
from dataclasses import dataclass, replace
from typing import Callable, Deque, List, Optional, Sequence, Tuple

import numpy as np

from homemy_navigation.scan_pair import after_step

Pose = Tuple[float, float, float]           # x, y in metres, yaw in rad

MODE_IDLE = "idle"  # no map yet
MODE_MAPPING = "mapping"  # slam_toolbox builds a new map
MODE_SLAM_HOLD = "slam_hold"  # mapping ended; the SLAM map waits to be saved
MODE_NAVIGATION = "navigation"  # saved map with AMCL


@dataclass(frozen=True)
class SavedMapRef:
    fingerprint: str
    yaml_path: str
    version: str


def desired_mode(
    mapping_active: bool,
    current: str,
    saved: Optional[SavedMapRef],
    live_fingerprint: Optional[str],
) -> str:
    """The mode the localization should be in now.

    - Mapping mode wins.
    - After mapping, the SLAM map is kept until a saved map has exactly its
      fingerprint; then navigation starts on that saved map. A saved map of
      an earlier run does not replace an unsaved new SLAM map.
    - Without mapping in this session, the newest saved map is used.
    """

    if mapping_active:
        return MODE_MAPPING
    if current in (MODE_MAPPING, MODE_SLAM_HOLD):
        if saved is not None and live_fingerprint is not None and saved.fingerprint == live_fingerprint:
            return MODE_NAVIGATION
        return MODE_SLAM_HOLD
    if saved is not None:
        return MODE_NAVIGATION
    return MODE_IDLE


class OccupancyIndex:
    """Answers "is this point within ``radius_m`` of an occupied cell?" for one map."""

    def __init__(self, data: Sequence[int], width: int, height: int, resolution: float,
                 origin_xy: Tuple[float, float], radius_m: float, occupied_threshold: int = 65) -> None:
        if width <= 0 or height <= 0 or not resolution > 0:
            raise ValueError("invalid map geometry")
        grid = np.asarray(data, dtype=np.int16).reshape(height, width)
        occupied = grid >= occupied_threshold
        cells = max(0, int(math.ceil(radius_m / resolution)))
        self.near = _wider(occupied, cells)
        self.known = self.near | ~_wider(grid < 0, cells)
        self.free = grid == 0
        self.width = width
        self.height = height
        self.resolution = resolution
        self.origin = np.asarray(origin_xy, dtype=float)
        self.occupied_cells = int(occupied.sum())

    def agreement(self, points_xy: np.ndarray) -> Tuple[float, int]:
        """Share of the points next to an occupied cell, and how many points counted."""

        hits, _ = self._look_up(points_xy)
        return (float(hits.mean()), len(hits)) if len(hits) else (0.0, 0)

    def on_known_ground(self, points_xy: np.ndarray) -> Tuple[float, float]:
        """The same share of those points alone that lie on known ground, and how many of all points they are.

        What lies behind the edge of the map speaks neither for a position nor against it: the inside of a cupboard that was closed
        during the mapping run, or the next room.
        """

        hits, known = self._look_up(points_xy)
        return (float(hits[known].mean()), float(known.mean())) if known.any() else (0.0, 0.0)

    def _look_up(self, points_xy: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """For every finite point: is it next to an occupied cell, and is it on known ground?"""

        points = np.asarray(points_xy, dtype=float).reshape(-1, 2)
        points = points[np.isfinite(points).all(axis=1)]
        idx = np.floor((points - self.origin) / self.resolution).astype(int)
        inside = (idx[:, 0] >= 0) & (idx[:, 0] < self.width) & (idx[:, 1] >= 0) & (idx[:, 1] < self.height)
        hits, known = np.zeros(len(points), dtype=bool), np.zeros(len(points), dtype=bool)
        cells = idx[inside, 1], idx[inside, 0]
        hits[inside], known[inside] = self.near[cells], self.known[cells]
        return hits, known


def _wider(mask: np.ndarray, cells: int) -> np.ndarray:
    """Dilation with a disc of that radius, by shifted copies."""

    height, width = mask.shape
    wider = mask.copy()
    for dy in range(-cells, cells + 1):
        for dx in range(-cells, cells + 1):
            if dx == 0 and dy == 0 or dx * dx + dy * dy > cells * cells:
                continue
            ys, yd = slice(max(dy, 0), height + min(dy, 0)), slice(max(-dy, 0), height + min(-dy, 0))
            xs, xd = slice(max(dx, 0), width + min(dx, 0)), slice(max(-dx, 0), width + min(-dx, 0))
            wider[yd, xd] |= mask[ys, xs]
    return wider


@dataclass(frozen=True)
class ReadinessConfig:
    acquire_agreement: float = 0.80
    hold_agreement: float = 0.60
    # The same on known ground alone, if that is at least half of the points. In front of an open cupboard only 0.44 to 0.90 of all points
    # agree at the right position, and 0.66 to 0.98 of these, the least with a person and a basket beside it. Of 10590 wrong positions in
    # three homes 5 to 11 of 100 reach 0.65 there and 1 to 3 reach 0.75; all points reach 0.60 in 1 to 6 (simulation, 2026-12-27). So it
    # counts only where the robot was known to be, its wheels keep watch over AMCL (Anchor), and if it stands and even these hardly
    # agree, two scans tell whether somebody has carried it away (looks_elsewhere).
    acquire_on_known_ground: float = 0.75
    hold_on_known_ground: float = 0.65
    least_known: float = 0.50
    acquire_sigma_xy_m: float = 0.20
    hold_sigma_xy_m: float = 0.30
    acquire_sigma_yaw_deg: float = 10.0
    hold_sigma_yaw_deg: float = 15.0
    minimum_points: int = 50
    acquire_checks: int = 2
    check_timeout_s: float = 1.5

    def __post_init__(self) -> None:
        if not (0 < self.hold_agreement <= self.acquire_agreement <= 1):
            raise ValueError("expected 0 < hold_agreement <= acquire_agreement <= 1")
        if not (0 < self.hold_on_known_ground <= self.acquire_on_known_ground <= 1 and 0 < self.least_known <= 1):
            raise ValueError("expected 0 < hold_on_known_ground <= acquire_on_known_ground <= 1 and 0 < least_known <= 1")
        if not (0 < self.acquire_sigma_xy_m <= self.hold_sigma_xy_m):
            raise ValueError("expected 0 < acquire_sigma_xy_m <= hold_sigma_xy_m")
        if not (0 < self.acquire_sigma_yaw_deg <= self.hold_sigma_yaw_deg):
            raise ValueError("expected 0 < acquire_sigma_yaw_deg <= hold_sigma_yaw_deg")
        if self.minimum_points < 1 or self.acquire_checks < 1 or not self.check_timeout_s > 0:
            raise ValueError("invalid readiness settings")


@dataclass(frozen=True)
class Check:
    time: float
    agreement: float
    points: int
    sigma_xy_m: float
    sigma_yaw_deg: float
    on_known_ground: Tuple[float, float] = (0.0, 0.0)       # the agreement there, and the share of the points that lie there
    best_here: bool = False             # the scan fits nowhere around better than there (Around)
    vouched: bool = False               # it fitted well not long ago, and AMCL has followed the wheels since (Anchor.vouches)


class ReadinessGuard:
    """Decides "position trusted" with hysteresis; never latches.

    Acquiring needs ``acquire_checks`` consecutive good checks; holding needs
    each check to meet the looser hold limits. A missing check for longer
    than ``check_timeout_s`` drops readiness.
    """

    def __init__(self, config: ReadinessConfig) -> None:
        self.config = config
        self.ready = False
        self.good_in_row = 0
        self.last: Optional[Check] = None
        self.reason = "no_check"
        self.acquire_agreement = config.acquire_agreement
        self.expected = False

    def reset(self, reason: str, matched: float = 1.0, expected: bool = False) -> None:
        """``matched``: how much of the scan fitted where a match has just put the robot. No more can be asked for afterwards.
        ``expected``: the robot was known to be there, and its wheels have counted since, or two scans have shown how far it was moved."""

        self.expected = expected
        self.ready = False
        self.good_in_row = 0
        self.last = None
        self.reason = reason
        self.acquire_agreement = min(self.config.acquire_agreement, max(self.config.hold_agreement, matched - 0.08))

    def known(self, check: Check) -> float:
        """The agreement on known ground, 0 if too few points lie there."""

        agreement, share = check.on_known_ground
        return agreement if share >= self.config.least_known else 0.0

    def doubts(self, check: Check) -> bool:
        """Scan and covariance do not speak for the position, though the robot was known to be there. Then others are asked."""

        c = self.config
        if self.ready:
            return (check.agreement < c.hold_agreement and self.known(check) < c.hold_on_known_ground
                    or check.sigma_xy_m > c.hold_sigma_xy_m or check.sigma_yaw_deg > c.hold_sigma_yaw_deg)
        return self.expected and (check.agreement < self.acquire_agreement and self.known(check) < c.acquire_on_known_ground
                                  or check.sigma_xy_m > c.acquire_sigma_xy_m or check.sigma_yaw_deg > c.acquire_sigma_yaw_deg)

    def looks_elsewhere(self, check: Check) -> bool:
        """So little agrees that only the wheels still speak for the position. If all around looks different too, somebody may have carried the robot."""

        return check.agreement < self.config.hold_agreement and self.known(check) < self.config.acquire_on_known_ground

    def update(self, check: Check) -> bool:
        c = self.config
        self.last = check
        finite = all(math.isfinite(v) for v in (check.agreement, check.sigma_xy_m, check.sigma_yaw_deg))
        if not finite or check.points < c.minimum_points:
            self.reset("too_few_points" if finite else "invalid_check", expected=self.expected)
            self.last = check
            return self.ready
        known = self.known(check)
        if self.ready:
            agrees = check.agreement >= c.hold_agreement or known >= c.hold_on_known_ground or check.best_here
            if check.vouched or agrees and check.sigma_xy_m <= c.hold_sigma_xy_m and check.sigma_yaw_deg <= c.hold_sigma_yaw_deg:
                self.reason = "ok"
                return True
            self.ready = False
            self.good_in_row = 0
            self.reason = "uncertain" if agrees else "scan_disagrees"
            return False
        agrees = check.agreement >= self.acquire_agreement or self.expected and (known >= c.acquire_on_known_ground or check.best_here)
        if (self.expected and check.vouched
                or agrees and check.sigma_xy_m <= c.acquire_sigma_xy_m and check.sigma_yaw_deg <= c.acquire_sigma_yaw_deg):
            self.good_in_row += 1
        else:
            self.good_in_row = 0
            self.reason = "uncertain" if agrees else "scan_disagrees"
        if self.good_in_row >= c.acquire_checks:
            self.ready = self.expected = True
            self.reason = "ok"
        return self.ready

    def is_ready(self, now: float) -> bool:
        if not self.ready or self.last is None:
            return False
        if not 0 <= now - self.last.time <= self.config.check_timeout_s:
            self.reset("check_stale", expected=True)
            return False
        return True


class Around:
    """Does the scan fit nowhere around better than where the robot takes itself to be?

    Asked where the wheels no longer vouch for the position (Anchor.vouches): on a long way through rooms where much is new. That hides what
    the map shows, but it rarely makes another place fit. So the search that also puts right a pushed robot (search_around, 60 cm and
    60 degrees) has to find the robot where it thinks it is. Of 1734 wrong places in eight homes it confirmed none.

    And it finds it elsewhere if it is there (``put_right``). At a threshold the wheels slipped for some seconds, and the position ran 25 cm ahead.
    The search said so 14 times in a row, but the wheels still vouched for the position. The robot turned too early, right on the threshold, and
    gave up (home w6_3, whole software, 2026-12-30).
    """

    WITHIN = 0.10, math.radians(4.0)
    EXACT = 0.05, math.radians(2.0)                     # and so near, the position is good enough to tell what is not there any more (gone.py)
    KEEPS_S, KEEPS_M = 2.5, 0.25                        # so long, and so far, an answer counts
    AGAIN_S, AGAIN_M = 1.0, 0.10
    TIMES, SAME = 3, (0.06, math.radians(3.0))          # so often in a row the search has to find it at the same place, as the wheels count
    BETTER, FITS = 0.10, 0.60                           # and so much more of the scan has to fit there, and so much of it at least

    def __init__(self) -> None:
        self.elsewhere: List[Tuple[float, Pose, Pose]] = []            # when, by the wheels, and there it was found instead
        self.asked: Optional[Tuple[float, Pose, Pose]] = None          # when, the position then, the same by the wheels
        self.answer: Optional[Tuple[float, Pose, bool]] = None
        self.off = math.inf, math.inf                                  # so far from there the last search has found it, m and rad

    def forget(self) -> None:
        self.asked = self.answer = None
        self.elsewhere = []

    def wants(self, now: float, odom: Pose) -> bool:
        """Time to search (again)."""

        if self.asked is not None:
            return False
        return self.answer is None or now - self.answer[0] > self.AGAIN_S or math.dist(odom[:2], self.answer[1][:2]) > self.AGAIN_M

    def ask(self, now: float, pose: Pose, odom: Pose) -> None:
        self.asked = now, pose, odom

    def found(self, there: Optional[Pose], at_rim: bool, fits: Tuple[float, float] = (1.0, 0.0)) -> None:
        """What the search has found, None: it failed. fits: how much of the scan fits where it took itself to be, and how much there."""

        if self.asked is None:
            return
        (asked_at, pose, odom), self.asked = self.asked, None
        self.off = (math.inf, math.inf) if there is None or at_rim else (
            math.dist(there[:2], pose[:2]), abs(math.remainder(there[2] - pose[2], 2.0 * math.pi)))
        self.answer = asked_at, odom, self.off[0] <= self.WITHIN[0] and self.off[1] <= self.WITHIN[1]
        if self.answer[2] or self.off[0] == math.inf or fits[1] < max(self.FITS, fits[0] + self.BETTER):
            self.elsewhere = []
            return
        if self.elsewhere and _apart(after_step(self.elsewhere[-1][2], step_from(self.elsewhere[-1][1], odom)), there, self.SAME):
            self.elsewhere = []
        self.elsewhere.append((asked_at, odom, there))

    def put_right(self, now: float, odom: Pose) -> Optional[Pose]:
        """Where the robot is instead, None: where it takes itself to be, or nobody can tell."""

        if len(self.elsewhere) < self.TIMES or now - self.elsewhere[-1][0] > self.KEEPS_S:
            return None
        _, then, there = self.elsewhere[-1]
        return after_step(there, step_from(then, odom))

    def best_here(self, now: float, odom: Pose) -> Optional[bool]:
        """None: nobody knows yet."""

        if self.answer is None or now - self.answer[0] > self.KEEPS_S or math.dist(odom[:2], self.answer[1][:2]) > self.KEEPS_M:
            return None
        return self.answer[2]


    def exactly_here(self, now: float, odom: Pose) -> bool:
        return self.best_here(now, odom) is True and self.off[0] <= self.EXACT[0] and self.off[1] <= self.EXACT[1]


def _apart(a: Pose, b: Pose, limits: Tuple[float, float]) -> bool:
    return math.dist(a[:2], b[:2]) > limits[0] or abs(math.remainder(a[2] - b[2], 2.0 * math.pi)) > limits[1]


NOWHERE: Pose = (0.0, 0.0, 0.0)


def step_from(before: Pose, now: Pose) -> Pose:
    """How the robot has moved from one pose to the other, as seen from the first."""

    dx, dy, c, s = now[0] - before[0], now[1] - before[1], math.cos(before[2]), math.sin(before[2])
    return c * dx + s * dy, -s * dx + c * dy, math.remainder(now[2] - before[2], 2.0 * math.pi)


VOUCHES_M = 6.0                         # m of way: so far the wheels alone are good for a position, to 28 cm


class Anchor:
    """Where the robot stood when its scan last fitted well, and what its wheels have counted since.

    AMCL goes by the scan. In front of an open cupboard it took the back of it for the closed front that the map knows, and drifted 34 cm
    within 70 cm of way (whole software, simulation, 2026-12-27). Enough fitted there to go on trusting. On a short way the wheels know
    better, but not always: at the edge of a carpet they slip. So if the two differ by more than ``room``, somebody has to compare.
    """

    def __init__(self, room_m: float = 0.10, room_deg: float = 5.0) -> None:
        self.room_m, self.room_rad = room_m, math.radians(room_deg)
        self.forget()

    def forget(self) -> None:
        self.pose: Optional[Pose] = None                    # on the map
        self.odom: Pose = (0.0, 0.0, 0.0)                   # by the wheels at that place, and now
        self.last: Pose = self.odom
        self.path_m = self.turned_rad = 0.0

    def set(self, pose: Pose, odom: Pose, path_m: float = 0.0) -> None:
        """path_m: so far the robot had come already without a scan that fits well."""

        self.pose, self.odom, self.last, self.path_m, self.turned_rad = pose, odom, odom, path_m, 0.0

    def by_the_wheels(self, odom: Pose) -> Optional[Pose]:
        """Where the robot is on the map if its wheels have counted rightly. None: nobody knows where it was."""

        if self.pose is None:
            return None
        self.path_m += math.dist(odom[:2], self.last[:2])
        self.turned_rad += abs(math.remainder(odom[2] - self.last[2], 2.0 * math.pi))
        self.last = odom
        return after_step(self.pose, step_from(self.odom, odom))

    def differs(self, pose: Pose, wheels: Pose) -> bool:
        """By more than the wheels can have miscounted on an even floor."""

        return (math.dist(pose[:2], wheels[:2]) > self.room_m + 0.03 * self.path_m
                or abs(math.remainder(pose[2] - wheels[2], 2.0 * math.pi))
                > self.room_rad + math.radians(1.5) * self.path_m + 0.03 * self.turned_rad)

    def vouches(self, pose: Pose, odom: Pose) -> bool:
        """The scan fitted well not long ago, and AMCL has followed the wheels since.

        In homes that had been rearranged since the mapping run, the robot gave up its position 12 times in 380 orders, each time wrongly:
        it was 0 to 11 cm off. Suitcases, a wheelchair, and open doors hid the walls, less than 60 % of the scan fitted the map, and from
        then on it took no order (homes of independent agents, whole software, 2026-12-29).
        """

        wheels = self.by_the_wheels(odom)
        return wheels is not None and self.path_m <= VOUCHES_M and not self.differs(pose, wheels)


@dataclass(frozen=True)
class Moment:
    """When a scan was taken."""

    at: float
    points: Callable[[], np.ndarray]                        # of the scan, in the frame of the laser
    wheels: Pose                                            # where the robot was by its wheels,
    footing: Pose                                           # by the scans, as the program of the L2 lays them on each other,
    really: Pose                                            # by its wheels without their slipping, as far as that is known (RealWay),
    pose: Optional[Pose]                                    # and on the map, as AMCL says. None: it has not answered yet


class Slipped:
    """Have the wheels slipped since the robot came here, and has AMCL believed them?

    At a threshold the small casters jam, and the wheels slip on: the position ran 10 to 45 cm ahead within 15 s, right between the posts of a door,
    and the match with the map put that right only then. By that time the robot had turned into the leaf (homes w4_4, w6_3 and w1_4, whole software,
    2026-12-30). The program of the L2 lays every scan on an earlier one (``/l2/footing``). That was 0.4 cm off on average after 5 s and 1.4 cm at
    worst, slipping or not, and 2.6 cm after 11 minutes in which the wheels had gone wrong by 77 cm. So it leads, and as a check two scans are
    compared directly (``scan_pair.step_between``: 1 cm off on average and 6 cm at worst in 5154 moments of 21 drives).

    It counts from where the robot came to this place as long as that is near, so that nothing adds up: from 5 s ago, a little was left over each time,
    and after ten slips in the same door the position was 20 cm off.
    """

    NEXT = 0.50, math.radians(40.0)                         # further away from there it counts from another place,
    SOON = 0.15, math.radians(15.0), 5.0                    # so soon already as long as the wheels have told it rightly
    BY = 0.03, math.radians(4.0)                            # so much the wheels have to be wrong
    AGAIN_S, CHECK_S = 0.8, 3.0                             # so often it asks for two scans until they have confirmed it, and from then on
    CONTRADICTS = 0.06, math.radians(5.0)
    LEAPS = 0.10, math.radians(10.0)                        # from one word to the next no wheels slip so far: that program has begun anew
    REACH = dict(reach_m=0.50, reach_deg=12.0, least=(0.60, 0.60))              # around what the wheels tell

    def __init__(self) -> None:
        self.asked_at = -math.inf
        self.forget()

    def forget(self) -> None:
        self.then: Optional[Moment] = None
        self.last: Optional[Moment] = None
        self.sure = False                                   # they have slipped since then, and two scans do not contradict
        self.unproven = False                               # they seem to have, and nobody has confirmed it yet

    def look(self, now: Moment) -> Optional[Moment]:
        """The moment with whose scan the one of this moment is to be compared. None: with none."""

        last = self.last
        if last is not None and _apart(step_from(last.wheels, now.wheels), step_from(last.footing, now.footing), self.LEAPS):
            self.forget()
        self.last, then = now, self.then
        if then is None:
            self.then = now if now.pose is not None else None
            return None
        told, came = step_from(then.wheels, now.wheels), step_from(then.footing, now.footing)
        if not self.sure:
            soon = _apart(came, NOWHERE, self.SOON[:2]) or now.at - then.at > self.SOON[2]
            if now.pose is not None and (_apart(came, NOWHERE, self.NEXT) or soon and math.dist(told[:2], came[:2]) < 0.01):
                self.then = now
                return None
            self.unproven = _apart(told, came, self.BY)
            if not self.unproven:
                return None
        elif _apart(came, NOWHERE, self.NEXT):              # and the position goes along
            self.then, self.sure = replace(now, pose=after_step(then.pose, came), really=after_step(then.really, came)), False
            return None
        if now.at - self.asked_at < (self.CHECK_S if self.sure else self.AGAIN_S):
            return None
        self.asked_at = now.at
        return then

    def compared(self, then: Moment, now: Moment, step: Optional[Pose]) -> None:
        """step: so far the robot has come from then to now, as the two scans say. None: they cannot tell."""

        if then is not self.then or step is None:
            return
        if _apart(step, step_from(then.footing, now.footing), self.CONTRADICTS):
            self.forget()                                   # one of the two is wrong, and nobody knows which
        else:
            self.sure, self.unproven = True, False

    def really(self, footing: Pose) -> Optional[Tuple[Pose, Pose]]:
        """(for RealWay, on the map): where the robot is, although its wheels have slipped. None: they have not, and AMCL knows."""

        if not self.sure:
            return None
        came = step_from(self.then.footing, footing)
        return after_step(self.then.really, came), after_step(self.then.pose, came)


class TrustedWay:
    """Where the robot was while its position was trusted, for the last seconds.

    When its wheels spin, the position runs on without it and is trusted no longer. But the robot still stands where it
    was when they began, and that is known.
    """

    def __init__(self, keep_s: float = 15.0, gap_s: float = 2.0) -> None:
        self.keep_s, self.gap_s = keep_s, gap_s
        self.poses: Deque[Tuple[float, Tuple[float, float, float]]] = deque()

    def add(self, stamp: float, pose: Tuple[float, float, float]) -> None:
        self.poses.append((stamp, pose))
        while stamp - self.poses[0][0] > self.keep_s:
            self.poses.popleft()

    def at(self, stamp: float) -> Optional[Tuple[float, float, float]]:
        """The last trusted pose not later than stamp, None if that was long before."""

        found = next(((t, pose) for t, pose in reversed(self.poses) if t <= stamp), None)
        return found[1] if found is not None and stamp - found[0] <= self.gap_s else None


def sigmas_from_covariance(covariance: Sequence[float]) -> Tuple[float, float]:
    """Position and yaw standard deviation from a 6x6 row-major covariance."""

    cov = list(covariance)
    if len(cov) != 36:
        return math.inf, math.inf
    var_xy = max(cov[0], cov[7])
    var_yaw = cov[35]
    if not (math.isfinite(var_xy) and math.isfinite(var_yaw)) or var_xy < 0 or var_yaw < 0:
        return math.inf, math.inf
    return math.sqrt(var_xy), math.degrees(math.sqrt(var_yaw))


def yaw_from_quaternion(x: float, y: float, z: float, w: float) -> float:
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def save_last_pose(path: str, fingerprint: str, pose: Tuple[float, float, float], wall_time: float) -> None:
    """Store the last trusted pose atomically, bound to the map fingerprint."""

    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    payload = {
        "schema_version": 1,
        "map_fingerprint": fingerprint,
        "x": pose[0],
        "y": pose[1],
        "yaw": pose[2],
        "time": wall_time,
    }
    descriptor, temporary = tempfile.mkstemp(dir=directory, prefix=".last_pose.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def load_last_pose(path: str, fingerprint: str) -> Optional[Tuple[float, float, float]]:
    """The stored pose if it belongs to this map; otherwise None."""

    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return None
    if payload.get("map_fingerprint") != fingerprint:
        return None
    try:
        pose = (float(payload["x"]), float(payload["y"]), float(payload["yaw"]))
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in pose):
        return None
    return pose


class StaleObstacles:
    """What the global costmap saw before the position was known lies in the wrong place.

    Such marks can close a door that the robot does not see from where it stands, and nothing ever clears
    them. So the costmaps are emptied once after every new initial pose, before the position is reported as
    ready, and whenever the robot does not get on: from afar the L2 also sees the head of somebody who stands
    there, from nearby no ray reaches that high any more, and the place stayed occupied when nobody was there
    (simulation, 2026-12-25). ``step`` says what to do: "fine", "call" the clearing services now, or "wait".

    ``everywhere``: not only around the robot. What it does not see from here it does not see again either. A sofa barred the way into the living
    room, the robot went round through the workshop, stopped there to look again, forgot the sofa, and turned back: to and fro for the whole
    order (home w1_6, whole software, 2026-12-30). So it forgets that only if it was somewhere else than it thought, or still finds no way.
    """

    def __init__(self, timeout_s: float = 2.0, settle_s: float = 1.5) -> None:
        self.timeout_s, self.settle_s = timeout_s, settle_s     # settle: the costmap refills once a second
        self.stale, self.called_at, self.fresh_from, self.everywhere = False, None, 0.0, True

    def pose_set(self, everywhere: bool = True) -> None:
        self.everywhere = everywhere or self.stale and self.everywhere
        self.stale, self.called_at = True, None

    def step(self, now: float, available: bool, done: bool) -> str:
        if not self.stale:
            return "fine" if now >= self.fresh_from else "wait"
        if self.called_at is None:
            if not available:                   # no costmap yet, so nothing was marked wrongly
                self.stale = False
                return "fine"
            self.called_at = now
            return "call"
        if done or now - self.called_at >= self.timeout_s:
            self.stale, self.called_at, self.fresh_from = False, None, now + self.settle_s
        return "wait"
