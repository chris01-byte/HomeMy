"""A narrow place that the saved map does not know: beside a shoe rack in the hall, or between two things that stand above or below the
plane of the small LiDAR. Only the L2 sees them.

Pure numpy, no ROS. door_path.py leads the robot through, on the middle line and with a straight run before it, as through a door.

The planner knows such things, but its path reaches the middle only behind their front edge, and at a slant of 17 degrees; the robot lags
behind by another 3 to 5 cm. Beside a rack that left 77 cm the L2 stopped it six times on one way (whole software, 2026-12-25).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

WIDEST = 0.95           # m: wider places need no help
NARROWEST = 0.60        # m: narrower ones neither, there the robot does not fit
LOOK = 2.6              # m of the path ahead
STEP = 0.05             # m between the points of the path
ADDS = 0.06             # m by which the thing must narrow the way, more than the noise of the L2
STRANGERS = 0.35        # m: what the small LiDAR sees and the map does not know, so near, makes it a person or a chair and no low thing
STRAIGHT = math.radians(25.0)
KEPT = 5                # so many of the last views count
SAME = 0.12, 0.30, math.radians(8.0)            # m across, m along and rad: further away it is another place


@dataclass(frozen=True)
class Gap:
    """x, y: the middle between both sides at its front edge. yaw: the direction of travel through it."""

    x: float
    y: float
    yaw: float
    width: float
    length: float

    def local(self, points) -> np.ndarray:
        """Points as (along, across): along = 0 at its front edge, across > 0 on the left."""

        p, c, s = np.asarray(points, dtype=float).reshape(-1, 2) - (self.x, self.y), math.cos(self.yaw), math.sin(self.yaw)
        return np.stack([c * p[:, 0] + s * p[:, 1], -s * p[:, 0] + c * p[:, 1]], axis=1)

    def world(self, along, across) -> np.ndarray:
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return np.stack([self.x + c * np.asarray(along) - s * np.asarray(across), self.y + s * np.asarray(along) + c * np.asarray(across)], axis=-1)

    def sides(self) -> np.ndarray:
        """Both sides as points, for when the L2 does not see them: from close by it looks over low things."""

        along = np.arange(0.0, self.length + 0.02, 0.03)
        return np.vstack([self.world(along, np.full(len(along), side * self.width / 2)) for side in (1, -1)])


def low_things(more: np.ndarray, scan: np.ndarray, walls: np.ndarray) -> np.ndarray:
    """Of what only the L2 sees that which nobody belongs to: no person whose legs, no chair whose legs the small LiDAR sees beside it."""

    if not len(more) or not len(scan):
        return more
    strangers = scan[_nearest(scan, walls) > 0.10] if len(walls) else scan
    return more[_nearest(more, strangers) > STRANGERS] if len(strangers) else more


def _nearest(points: np.ndarray, others: np.ndarray) -> np.ndarray:
    if not len(others):
        return np.full(len(points), math.inf)
    return np.concatenate([np.sqrt(((part[:, None] - others[None]) ** 2).sum(-1).min(axis=1)) for part in np.array_split(points, len(points) // 400 + 1)])


def narrow_place(path: np.ndarray, scan: np.ndarray, low: np.ndarray) -> Optional[Gap]:
    """The next narrow place that ``low`` makes on this path, or None. path: from the robot on, a point every 5 cm."""

    p = np.asarray(path, dtype=float).reshape(-1, 2)[:int(LOOK / STEP)]
    if len(p) < 6 or len(low) < 3:
        return None
    ahead = p[np.minimum(np.arange(len(p)) + 4, len(p) - 1)] - p[np.maximum(np.arange(len(p)) - 4, 0)]
    yaw = np.arctan2(ahead[:, 1], ahead[:, 0])
    wide, tight = _widths(p, yaw, scan), _widths(p, yaw, np.vstack([scan, low]))
    narrow = np.flatnonzero((tight < WIDEST) & (tight < wide - ADDS))
    if not len(narrow):
        return None
    first = np.split(narrow, np.flatnonzero(np.diff(narrow) > 4) + 1)[0]
    # Out of a door the path turns first, and looks askew at everything beside it. What counts is how it goes on past the thing.
    first = first[np.abs(np.angle(np.exp(1j * (yaw[first] - yaw[first[-1]])))) < STRAIGHT]
    at = int(first[int(np.argmin(tight[first]))])
    way = p[min(first[-1] + 4, len(p) - 1)] - p[max(first[0] - 4, 0)]
    begin = Gap(*p[at], math.atan2(way[1], way[0]), 0.0, 0.0)
    here = Gap(begin.x, begin.y, begin.yaw + _along_the_walls(begin, scan), 0.0, 0.0)
    q, all_ = here.local(low), here.local(np.vstack([scan, low]))
    # From where to where: what narrows the way there, beginning at the narrowest place.
    span = here.local(p[first])[:, 0]
    from_, to = float(span.min()) - 0.30, float(span.max()) + 0.30
    for _ in range(2):
        left, right = _sides(all_, from_, to)
        if not math.isfinite(left + right):
            return None
        makes = q[(q[:, 0] > from_ - 0.30) & (q[:, 0] < to + 0.30) & np.where(q[:, 1] > 0.0, q[:, 1] < left + 0.10, -q[:, 1] < right + 0.10), 0]
        if len(makes) < 3:
            return None
        makes = np.sort(makes)
        from_, to = float(makes[1]) - 0.03, float(makes[-2]) + 0.03
    width = left + right
    if not NARROWEST < width < WIDEST:
        return None
    x, y = here.world(from_, (left - right) / 2.0)
    return Gap(float(x), float(y), math.atan2(math.sin(here.yaw), math.cos(here.yaw)), width, max(to - from_, 0.03))


def _widths(p: np.ndarray, yaw: np.ndarray, points: np.ndarray) -> np.ndarray:
    """How much room there is square to the path at each of its points, m."""

    points = points[np.all((points > p.min(axis=0) - 0.8) & (points < p.max(axis=0) + 0.8), axis=1)]
    if not len(points):
        return np.full(len(p), math.inf)
    d = points[None] - p[:, None]
    c, s = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    along, across = np.abs(c * d[..., 0] + s * d[..., 1]), -s * d[..., 0] + c * d[..., 1]
    there = along < 0.10
    return _second(np.where(there & (across > 0.0), across, np.inf)) + _second(np.where(there & (across <= 0.0), -across, np.inf))


def _second(values: np.ndarray) -> np.ndarray:
    """The second smallest of each row: one point alone may be noise."""

    return np.partition(values, 1, axis=1)[:, 1] if values.shape[1] > 1 else np.full(len(values), math.inf)


def _sides(q: np.ndarray, from_: float, to: float) -> Tuple[float, float]:
    those = q[(q[:, 0] > from_ - 0.02) & (q[:, 0] < to + 0.02) & (np.abs(q[:, 1]) < 1.0), 1]
    left, right = np.sort(those[those > 0.0]), np.sort(-those[those <= 0.0])
    return (float(left[1]) if len(left) > 1 else math.inf), (float(right[1]) if len(right) > 1 else math.inf)


def _along_the_walls(here: Gap, scan: np.ndarray, furthest: float = 15.0) -> float:
    """The turn (rad) from the direction of the path to that of the walls beside it: there their points pile up on few lines."""

    q = here.local(scan)
    q = q[(np.abs(q[:, 0]) < 1.5) & (np.abs(q[:, 1]) < 1.0)]
    turns = np.radians(np.arange(-furthest, furthest + 0.1, 0.5))
    if len(q) < 20:
        return 0.0
    q = q[np.unique(np.floor(q / 0.02).astype(int), axis=0, return_index=True)[1]]              # near and far count the same
    c, s = np.cos(turns)[:, None], np.sin(turns)[:, None]
    score, row = np.zeros(len(turns)), np.repeat(np.arange(len(turns)), len(q))
    for values in (c * q[:, 0] + s * q[:, 1], -s * q[:, 0] + c * q[:, 1]):
        for shift in (0.0, 0.01):
            at = np.clip(np.floor((values + shift) / 0.02).astype(int).ravel() + 100, 0, 199)
            score += (np.maximum(np.bincount(row * 200 + at, minlength=len(turns) * 200).reshape(len(turns), 200) - 3.0, 0.0) ** 2).sum(axis=1)
    if score.max() <= 0.0:
        return 0.0
    score = (score - score.min()) / max(float(np.ptp(score)), 1e-9) * np.exp(-turns ** 2 / (2 * math.radians(10.0) ** 2))
    near = slice(max(0, int(np.argmax(score)) - 2), int(np.argmax(score)) + 3)
    weight = np.maximum(score[near] - 0.6 * score.max(), 0.0)
    return float((turns[near] * weight).sum() / weight.sum())


def is_the_same(one: Gap, other: Gap) -> bool:
    along, across = one.local([(other.x, other.y)])[0]
    return abs(across) < SAME[0] and abs(along) < SAME[1] and abs(math.remainder(one.yaw - other.yaw, 2.0 * math.pi)) < SAME[2]


def middle_of(views: List[Gap]) -> Gap:
    """One place from several views of it."""

    last = views[-1]
    turn = float(np.median([math.remainder(v.yaw - last.yaw, 2.0 * math.pi) for v in views]))
    here = Gap(last.x, last.y, last.yaw + turn, last.width, last.length)
    fronts = here.local([(v.x, v.y) for v in views])
    ends = here.local([v.world(v.length, 0.0) for v in views])
    x, y = here.world(float(np.median(fronts[:, 0])), float(np.median((fronts[:, 1] + ends[:, 1]) / 2.0)))
    return Gap(float(x), float(y), here.yaw, float(np.median([v.width for v in views])), float(np.median(ends[:, 0]) - np.median(fronts[:, 0])))
