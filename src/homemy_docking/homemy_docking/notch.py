"""Finds the notch of the charging station in a scan and measures where the station stands. Pure Python; no ROS."""

import math
from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np

from .station import A, ALONG, CORNERS, LENGTHS, NORMALS, SCANNER, then, turn


@dataclass
class NotchLimits:
    beside_m: float = 0.50              # so far from where it should be the station is still looked for
    turned_deg: float = 30.0
    close_m: float = 0.012              # a point this close to a face belongs to it
    share: float = 0.88                 # so many of the beams that should hit the station have to
    face_share: float = 0.75            # and so many of those on each of its four faces
    each_face: int = 6                  # points, on each of the four faces
    rough_m: float = 0.0055             # root mean square of their distances. Calculated: 2.5 mm at most with the 5 mm of noise of the
                                        # data sheet (below 2 m), 5.1 mm with twice as much
    jump_m: float = 0.05                # while it follows the station: further from the last place is something else
    jump_deg: float = 5.0


class Seen(NamedTuple):
    pose: tuple                         # the station in the frame of the points
    rough_m: float
    share: float


def smooth(ranges, beams=5, apart_m=0.06):
    """Every range as the mean of itself and its neighbours, where they measured the same surface. Takes the noise down by half and more."""
    half = beams // 2
    near = np.stack([np.roll(ranges, i) for i in range(-half, half + 1)])
    with np.errstate(invalid="ignore"):
        same = np.abs(near - ranges) < apart_m / 2
    counted = same.sum(axis=0)
    return np.where(counted > 0, np.where(same, near, 0.0).sum(axis=0) / np.maximum(counted, 1), ranges)


def points_of(ranges, first, step, mount=(SCANNER, 0.0, 0.0), most=2.5):
    """(n, 2) points of a scan in the frame of the robot. mount: the scanner there."""
    ranges = smooth(np.where(np.isfinite(ranges) & (ranges > 0.03), ranges, np.nan))
    angles = first + np.arange(len(ranges)) * step + mount[2]
    good = np.isfinite(ranges) & (ranges < most)
    return np.stack([mount[0] + ranges[good] * np.cos(angles[good]), mount[1] + ranges[good] * np.sin(angles[good])], axis=1)


def _distances(points, pose):
    """Distance of every point to the nearest face of the station, which face, and how far along it."""
    c, s = math.cos(pose[2]), math.sin(pose[2])
    d = points - np.asarray(pose[:2])
    own = np.stack([c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1]], axis=1)
    from_a = own[:, None] - A[None]
    along = np.clip(np.einsum("nfi,fi->nf", from_a, ALONG), 0.0, LENGTHS)
    gaps = np.linalg.norm(from_a - along[..., None] * ALONG[None], axis=2)
    face = gaps.argmin(axis=1)
    return gaps[np.arange(len(points)), face], face, own


def _in_its_direction(points, pose, eye):
    """The points in the directions in which the station stands, as seen from the scanner."""
    c, s = math.cos(pose[2]), math.sin(pose[2])
    corners = CORNERS @ np.array([[c, s], [-s, c]]) + np.asarray(pose[:2]) - eye
    middle = math.atan2(*corners.mean(axis=0)[::-1])
    bearing = np.arctan2(corners[:, 1], corners[:, 0]) - middle
    bearing = np.remainder(bearing + math.pi, 2 * math.pi) - math.pi
    d = points - eye
    mine = np.remainder(np.arctan2(d[:, 1], d[:, 0]) - middle + math.pi, 2 * math.pi) - math.pi
    edge = 0.01                                     # rad: the beams beside an edge may lie in the air
    return (mine > bearing.min() + edge) & (mine < bearing.max() - edge)


def refine(points, pose, rounds=8):
    """Least squares from `pose` on. The reach of a face shrinks, so that a poor first guess still gets there."""
    for i in range(rounds):
        gap, face, own = _distances(points, pose)
        use = gap < max(0.02, 0.06 * 0.6 ** i)
        if use.sum() < 12:
            return None
        n, p, f = NORMALS[face[use]], own[use], face[use]
        rest = np.einsum("ni,ni->n", p - A[f], n)
        slope = np.column_stack([-n, n[:, 0] * p[:, 1] - n[:, 1] * p[:, 0]])
        step = np.linalg.lstsq(slope, -rest, rcond=None)[0]
        pose = then(pose, (step[0], step[1], step[2]))
    return pose


def check(points, pose, limits, eye):
    """What speaks for the station standing at `pose`. None: too little."""
    mine = points[_in_its_direction(points, pose, eye)]
    if len(mine) < 4 * limits.each_face:
        return None
    gap, face, _ = _distances(mine, pose)
    on = gap < limits.close_m
    each, all_of_it = np.bincount(face[on], minlength=4), np.bincount(face, minlength=4)
    if on.mean() < limits.share or each.min() < limits.each_face or (each < limits.face_share * all_of_it).any():
        return None
    rough = float(np.sqrt((gap[on] ** 2).mean()))
    return Seen((float(pose[0]), float(pose[1]), turn(pose[2])), rough, float(on.mean())) if rough <= limits.rough_m else None


def _starts(near, limits):
    """Where to begin looking: (n, 3) poses."""
    beside = np.linspace(-limits.beside_m, limits.beside_m, 1 + 2 * math.ceil(limits.beside_m / 0.035))
    turned = np.radians(np.arange(-limits.turned_deg, limits.turned_deg + 1e-6, 4.0))
    grid = np.array([(x, y, a) for x in beside for y in beside for a in turned])
    c, s = math.cos(near[2]), math.sin(near[2])
    return np.column_stack([near[0] + c * grid[:, 0] - s * grid[:, 1], near[1] + s * grid[:, 0] + c * grid[:, 1], near[2] + grid[:, 2]])


def _missing(points, middle, reach, starts, cell=0.02):
    """For every start: how far the faces of a station there are from what was measured. From the faces to the points, for a plain wall
    fits the cheeks of the station anywhere, but nothing in it stands for the notch."""
    size = int(2 * reach / cell)
    centres = (np.arange(size) + 0.5) * cell - reach
    few = (points[:: max(1, len(points) // 250)] - middle).astype(np.float32)
    far = np.full((size, size), np.inf, np.float32)
    for part in np.array_split(few, max(1, len(few) // 50)):
        dx = (centres[:, None].astype(np.float32) - part[None, :, 0]) ** 2
        dy = (centres[:, None].astype(np.float32) - part[None, :, 1]) ** 2
        far = np.minimum(far, (dx[:, None] + dy[None]).min(axis=2))
    far = np.minimum(np.sqrt(far), 0.05)
    t = (np.arange(8) + 0.5) / 8
    model = (A[:, None] + t[None, :, None] * (LENGTHS[:, None] * ALONG)[:, None]).reshape(-1, 2)
    s = starts
    c, d = np.cos(s[:, 2]), np.sin(s[:, 2])
    x = s[:, :1] + c[:, None] * model[None, :, 0] - d[:, None] * model[None, :, 1] - middle[0]
    y = s[:, 1:2] + d[:, None] * model[None, :, 0] + c[:, None] * model[None, :, 1] - middle[1]
    i, j = ((v + reach) / cell for v in (x, y))
    inside = (i >= 0) & (i < size) & (j >= 0) & (j < size)
    return np.where(inside, far[np.clip(i, 0, size - 1).astype(int), np.clip(j, 0, size - 1).astype(int)], 0.05).mean(axis=1)


def _apart(starts, most):
    """The first `most` of them that are not neighbours of one before."""
    kept = []
    for s in starts:
        if all(abs(s[0] - k[0]) + abs(s[1] - k[1]) > 0.05 or abs(s[2] - k[2]) > 0.13 for k in kept):
            kept.append(s)
            if len(kept) == most:
                break
    return kept


def find(points, near, limits=NotchLimits(), eye=(SCANNER, 0.0)):
    """Looks for the station around `near`. points: (n, 2) in the frame of the robot, as `near`."""
    eye = np.asarray(eye, float)
    reach = limits.beside_m + 0.30
    points = points[np.linalg.norm(points - np.asarray(near[:2]), axis=1) < reach]
    if len(points) < 4 * limits.each_face:
        return None
    starts = _starts(near, limits)
    best = None
    for start in _apart(starts[np.argsort(_missing(points, np.asarray(near[:2]), reach + 0.25, starts))[:400]], 20):
        pose = refine(points, tuple(start))
        seen = pose and check(points, pose, limits, eye)
        if seen and (best is None or seen.rough_m / seen.share < best.rough_m / best.share):
            best = seen
    if best is None:
        return None
    far = math.hypot(best.pose[0] - near[0], best.pose[1] - near[1])
    return best if far <= limits.beside_m + 0.05 and abs(turn(best.pose[2] - near[2])) <= math.radians(limits.turned_deg + 5) else None


def follow(points, last, limits=NotchLimits(), eye=(SCANNER, 0.0)):
    """The station again, close to where it was a moment ago."""
    eye = np.asarray(eye, float)
    points = points[np.linalg.norm(points - np.asarray(last[:2]), axis=1) < 0.40]
    pose = refine(points, last, rounds=5) if len(points) >= 4 * limits.each_face else None
    seen = pose and check(points, pose, limits, eye)
    if not seen:
        return None
    moved = math.hypot(seen.pose[0] - last[0], seen.pose[1] - last[1])
    return seen if moved <= limits.jump_m and abs(turn(seen.pose[2] - last[2])) <= math.radians(limits.jump_deg) else None


class Watch:
    """Looks for the station first and follows it then. If it has lost it for a second, it looks again where it was: while the robot turns
    round, the struts of its base pass between the LiDAR and the station."""

    AGAIN = 0.35                            # s: to look for it takes some 0.1 s, so not at every scan
    LOST = 1.0                              # s

    def __init__(self, limits=None, eye=(SCANNER, 0.0)):
        self.limits, self.eye = limits or NotchLimits(), eye
        self.close = replace(self.limits, beside_m=0.15, turned_deg=12.0)
        self.seen_at = self.find_at = -math.inf

    def look(self, time, points, near, last):
        """near: where the station should be, last: where it was a moment ago, None: never seen yet. Both, and the answer, seen from the robot."""
        seen = follow(points, last, self.limits, self.eye) if last else None
        if seen is None and time >= self.find_at and (last is None or time - self.seen_at > self.LOST):
            seen, self.find_at = find(points, last or near, self.close if last else self.limits, self.eye), time + self.AGAIN
        self.seen_at = time if seen else self.seen_at
        return seen
