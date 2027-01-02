"""Reactive obstacle protection: does a drive command lead into an obstacle?

The check simulates the robot outline along the commanded motion for a short
horizon and asks whether any measured obstacle point would come closer to
the outline than a safety margin. It looks only at the commanded motion, so
moving away from an obstacle stays possible (backing out of a stop), and it
needs no object recognition.

Pure Python and numpy; no ROS. Points are in base_link (X forward, Y left).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class Outline:
    """Outline of the robot in base_link, metres: the rounded base and what hangs beside it.

    ``arms`` is (x_min, x_max, y_outer) of the hanging arms. They are wider than the base but short, so the
    outline is a cross and not a wide rectangle, which would close doors that HomeMy fits through.
    ``hands``: corners of a convex polygon ahead of the left arm, a hand that carries something; the right one mirrored.
    """

    x_min: float
    x_max: float
    y_half: float
    corner_radius: float
    arms: Optional[Tuple[float, float, float]] = None
    hands: Tuple[Tuple[float, float], ...] = ()

    def __post_init__(self) -> None:
        if not (self.x_max > self.x_min and self.y_half > 0):
            raise ValueError("outline must have positive size")
        half_x = (self.x_max - self.x_min) / 2
        if not 0 <= self.corner_radius <= min(half_x, self.y_half):
            raise ValueError("corner radius does not fit the outline")
        if self.arms is not None and not (self.arms[1] > self.arms[0] and self.arms[2] > 0):
            raise ValueError("arms must have positive size")
        if self.hands and (len(self.hands) < 3 or min(y for _, y in self.hands) < 0 or len(_hull(self.hands)) != len(self.hands)):
            raise ValueError("hands must be the corners of a convex polygon on the left")

    def signed_distance(self, points: np.ndarray) -> np.ndarray:
        """Distance from each point to the outline; negative inside."""

        points = np.asarray(points, dtype=float).reshape(-1, 2)
        found = self._box(points, self.x_min, self.x_max, self.y_half, self.corner_radius)
        if self.arms is not None:
            found = np.minimum(found, self._box(points, *self.arms, 0.0))
        if self.hands:
            found = np.minimum(found, self._convex(np.abs(points) * (0.0, 1.0) + points * (1.0, 0.0), np.array(self.hands)))
        return found

    def grown(self, along: float, across: float) -> "Outline":
        """The outline with this much more ahead and behind, and this much more at the sides."""

        arms = None if self.arms is None else (self.arms[0] - along, self.arms[1] + along, self.arms[2] + across)
        hands = _hull([(x + i * along, max(0.0, y + j * across)) for x, y in self.hands for i in (-1, 1) for j in (-1, 1)]) if self.hands else ()
        return Outline(self.x_min - along, self.x_max + along, self.y_half + across, self.corner_radius + min(along, across), arms, hands)

    @staticmethod
    def _convex(points: np.ndarray, corners: np.ndarray) -> np.ndarray:
        """Distance to a convex polygon with these corners in turn; negative inside."""

        edges, away = np.roll(corners, -1, axis=0) - corners, points[:, None] - corners[None]
        along = np.clip((away * edges).sum(axis=-1) / (edges * edges).sum(axis=-1), 0.0, 1.0)
        distance = np.linalg.norm(away - along[..., None] * edges, axis=-1).min(axis=1)
        side = edges[:, 0] * away[..., 1] - edges[:, 1] * away[..., 0]
        return np.where((side >= 0.0).all(axis=1) | (side <= 0.0).all(axis=1), -distance, distance)

    @staticmethod
    def _box(points: np.ndarray, x_min: float, x_max: float, y_half: float, radius: float) -> np.ndarray:
        centre = np.array([(x_max + x_min) / 2, 0.0])
        half = np.array([(x_max - x_min) / 2, y_half]) - radius
        q = np.abs(points - centre) - half
        outside = np.linalg.norm(np.maximum(q, 0.0), axis=1)
        inside = np.minimum(np.max(q, axis=1), 0.0)
        return outside + inside - radius

    def max_radius(self) -> float:
        """Largest distance from the base_link origin to the outline."""

        r = self.corner_radius
        corners = [
            (self.x_max - r, self.y_half - r),
            (self.x_min + r, self.y_half - r),
        ]
        base = max(math.hypot(x, y) for x, y in corners) + r
        if self.arms is None:
            return base
        return max(base, *(math.hypot(x, self.arms[2]) for x in self.arms[:2]), *(math.hypot(x, y) for x, y in self.hands))


def _hull(points) -> Tuple[Tuple[float, float], ...]:
    """The corners of the convex hull, counter-clockwise."""

    points, half = sorted(set((float(x), float(y)) for x, y in points)), []
    for way in (points, points[::-1]):
        corners = []
        for p in way:
            while len(corners) > 1 and ((corners[-1][0] - corners[-2][0]) * (p[1] - corners[-2][1])
                                        - (corners[-1][1] - corners[-2][1]) * (p[0] - corners[-2][0])) <= 1e-12:
                corners.pop()
            corners.append(p)
        half += corners[:-1]
    return tuple(half)


@dataclass(frozen=True)
class ProtectionResult:
    allowed: bool
    nearest_m: float  # current distance of the nearest point to the outline
    reason: str  # "clear", "no_motion", "obstacle"


class FootprintGuard:
    """Blocks a command when it would bring an obstacle within ``margin_m``.

    A point counts against the command only if the motion brings it closer
    than the margin *and* closer than it is now. A point that is already
    within the margin therefore blocks motion towards it but not motion away
    from it. ``min_points``: one reading alone may be noise; even a chair leg gives ten at 1 m.
    """

    def __init__(
        self,
        outline: Outline,
        margin_m: float,
        horizon_s: float,
        step_s: float = 0.05,
        min_lookahead_m: float = 0.05,
        min_points: int = 1,
    ) -> None:
        for name, value in (("margin_m", margin_m), ("horizon_s", horizon_s), ("step_s", step_s)):
            if not (math.isfinite(value) and value > 0):
                raise ValueError(f"{name} must be positive")
        if not (math.isfinite(min_lookahead_m) and min_lookahead_m >= 0):
            raise ValueError("min_lookahead_m must not be negative")
        if min_points < 1:
            raise ValueError("min_points must be at least 1")
        if step_s > horizon_s:
            raise ValueError("step_s must not exceed horizon_s")
        self.outline = outline
        self.margin_m = margin_m
        self.horizon_s = horizon_s
        self.step_s = step_s
        self.min_lookahead_m = min_lookahead_m
        self.min_points = min_points

    def poses(self, v: float, w: float) -> np.ndarray:
        """Robot poses (x, y, yaw) along the command, from the first step on.

        The horizon is stretched so that the robot travels at least
        ``min_lookahead_m``, which keeps the check meaningful at creeping speed.
        """

        horizon = self.horizon_s
        if abs(v) > 1e-9:
            horizon = max(horizon, self.min_lookahead_m / abs(v))
        steps = max(1, int(math.ceil(horizon / self.step_s)))
        t = np.arange(1, steps + 1) * (horizon / steps)
        yaw = w * t
        if abs(w) > 1e-9:
            x = v / w * np.sin(yaw)
            y = v / w * (1.0 - np.cos(yaw))
        else:
            x = v * t
            y = np.zeros_like(t)
        return np.stack((x, y, yaw), axis=1)

    def check(self, v: float, w: float, points: np.ndarray, side_margin_m: Optional[float] = None, leans: bool = False) -> ProtectionResult:
        """side_margin_m: less than ``margin_m`` is enough beside the robot, as in a door that has just been measured. leans: driving on, the robot
        will lean to the side by as much as that, so it has to be free before, and whether a point comes closer on the way does not matter. Along
        the edge of a door leaf an arm stayed 12 mm from it all the way, until the one wheel left the threshold and the robot leaned by 13."""

        beside = None
        if side_margin_m is not None:
            if not 0.0 < side_margin_m <= self.margin_m:
                raise ValueError("the side margin must be positive and not above the margin")
            beside = self.outline.grown(self.margin_m, side_margin_m)
        points = np.asarray(points, dtype=float).reshape(-1, 2)
        points = points[np.isfinite(points).all(axis=1)]
        if len(points) == 0:
            nearest = math.inf
        else:
            now = self.outline.signed_distance(points)
            nearest = float(now.min())
        if abs(v) < 1e-6 and abs(w) < 1e-6:
            return ProtectionResult(True, nearest, "no_motion")
        if len(points) == 0:
            return ProtectionResult(True, nearest, "clear")

        # Only points that the outline can reach within the horizon matter.
        reach = self.outline.max_radius() + self.margin_m + abs(v) * max(
            self.horizon_s, self.min_lookahead_m / max(abs(v), 1e-9)
        )
        near = np.hypot(points[:, 0], points[:, 1]) <= reach
        if not near.any():
            return ProtectionResult(True, nearest, "clear")
        candidates = points[near]
        distance_now = self.outline.signed_distance(candidates)

        for x, y, yaw in self.poses(v, w):
            c, s = math.cos(yaw), math.sin(yaw)
            shifted = candidates - np.array([x, y])
            local = np.stack(
                (c * shifted[:, 0] + s * shifted[:, 1], -s * shifted[:, 0] + c * shifted[:, 1]),
                axis=1,
            )
            distance = self.outline.signed_distance(local)
            too_close = distance < self.margin_m if beside is None else beside.signed_distance(local) < 0.0
            closing = too_close & ((distance < distance_now - 1e-4) | (leans and v > 0.0))
            if closing.sum() >= self.min_points:
                return ProtectionResult(False, nearest, "obstacle")
        return ProtectionResult(True, nearest, "clear")


def steadied(ranges: np.ndarray, neighbours: int, apart_m: float) -> np.ndarray:
    """Every range averaged with those of so many beams on each side that are not further apart from it.

    One beam errs by 1 cm, and by 4.5 mm after the preparation of the scan. With 3.5 cm of room beside an arm two of the dozens of points there
    are nearly always closer than 3 cm: the robot stood where it had room (homes of others, whole software, 2026-12-29). Beside the robot the
    beams are a millimetre apart, so a dozen of them see the same spot. All of them come from this one scan: whatever is new counts at once.
    """

    ranges = np.asarray(ranges, dtype=float)
    known = np.where(np.isfinite(ranges), ranges, np.nan)
    total, many = known.copy(), np.ones(len(known))
    for k in range(1, min(neighbours, len(known) - 1) + 1):
        with np.errstate(invalid="ignore"):
            same = np.abs(known[k:] - known[:-k]) < apart_m         # nan: never
        for here, there in ((np.s_[k:], np.s_[:-k]), (np.s_[:-k], np.s_[k:])):
            total[here] += np.where(same, known[there], 0.0)
            many[here] += same
    return np.where(np.isfinite(ranges), total / many, ranges)


class SteadyScan:
    """The mean of the last scans, beam by beam, and then of the neighbouring beams (``steadied``).

    An earlier scan counts for a beam only where it measured almost the same as the newest one. So what is new counts at once: somebody who steps
    there comes further in 0.1 s than 2 cm. What comes slower is seen up to 1 cm late, and the gate looks ahead for a second.

    In a door of 70 cm, 4 cm beside each arm, one scan was not enough: the gate was open for half the time, a few tenths of a second each, and the
    robot turned back three times. With three scans it was open for 85 to 100 % of it (home w4_4, whole software, 2026-12-29).
    """

    def __init__(self, scans: int, scans_apart_m: float, neighbours: int, neighbours_apart_m: float, together_s: float = 0.35) -> None:
        if scans < 1 or neighbours < 0 or not 0.0 < scans_apart_m <= 0.03 or not 0.0 < neighbours_apart_m <= 0.03:
            raise ValueError("one scan at least, and no more than 3 cm apart, the usual margin")
        self.scans, self.scans_apart_m, self.together_s = scans, scans_apart_m, together_s
        self.neighbours, self.neighbours_apart_m = neighbours, neighbours_apart_m
        self.last: list = []                    # (when, what grid, ranges), the newest at the end

    def add(self, now: float, ranges: np.ndarray, grid: tuple = ()) -> np.ndarray:
        """The newest scan, steadied. grid: angle of the first beam and between two of them. If that changes, nothing before counts."""

        ranges = np.asarray(ranges, dtype=float)
        self.last = [s for s in self.last if 0.0 <= now - s[0] <= self.together_s and s[1] == grid and len(s[2]) == len(ranges)]
        self.last = [*self.last, (now, grid, ranges)][-self.scans:]
        total, many = np.where(np.isfinite(ranges), ranges, 0.0), np.ones(len(ranges))
        for _, _, before in self.last[:-1]:
            with np.errstate(invalid="ignore"):
                same = np.abs(before - ranges) < self.scans_apart_m     # nan and inf: never
            total += np.where(same, before, 0.0)
            many += same
        return steadied(np.where(np.isfinite(ranges), total / many, ranges), self.neighbours, self.neighbours_apart_m)


def scan_to_points(
    ranges: np.ndarray,
    angle_min: float,
    angle_increment: float,
    range_min: float,
    range_max: float,
    sensor_xy: Tuple[float, float],
    sensor_yaw: float,
) -> np.ndarray:
    """LaserScan ranges to base_link points; drops NaN, inf, and out-of-range values."""

    ranges = np.asarray(ranges, dtype=float)
    angles = angle_min + np.arange(len(ranges)) * angle_increment + sensor_yaw
    valid = np.isfinite(ranges) & (ranges >= range_min) & (ranges <= range_max)
    r = ranges[valid]
    a = angles[valid]
    return np.stack(
        (sensor_xy[0] + r * np.cos(a), sensor_xy[1] + r * np.sin(a)), axis=1
    )
