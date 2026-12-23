"""Straight through doors, on the line that the LiDAR measures. Numpy only; no ROS.

A saved map is right to a few centimetres, so a planner that knows only the map meets a door 2 to 6 cm beside
its middle. HomeMy with hanging arms has 9 cm on each side in a 0.80 m door, of which the motion gate keeps 3.

This module takes the planner's path and replaces the piece at every door by a straight line through the middle
of the opening, square to the wall:

1. The saved map says where a narrow place is. A box or a person that only the LiDAR sees makes no door.
2. The LiDAR says where its middle is. Without a believable measurement the map's middle stays.
3. In any doubt the planner's path stays as it is.

Narrow doors (below ``Limits.narrow``) are stricter, after Amadeus ``einparken.py`` and ``tuerweg_planer.py``
(Roboter_ws f02ad3b4; its lessons, not its code): only straight, only on a measured line, slowly, and in front of
them the robot waits instead of taking the planner's path. HomeMy has 3 cm on each side at 0.68 m, Amadeus 11.

The module commands nothing and checks nothing for safety: the controller, the costmaps, and the motion gate treat
the new path like any other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import List, Optional

import numpy as np


@dataclass(frozen=True)
class Limits:
    half_width: float = 0.31            # hanging arms
    turning_radius: float = 0.345       # what the arms sweep around the axle
    margin: float = 0.03                # what the motion gate keeps free around the outline
    slack: float = 0.02                 # noise of the scan and error of the controller on top
    narrow: float = 0.75                # below this only straight, slowly, and on a measured line
    side: float = 0.01                  # so close may the robot come at its sides there (owner, 2026-12-23) ...
    side_tight: float = 0.005           # ... and here, below ``tight``
    tight: float = 0.70
    narrowest: float = 0.635            # measured: below this the robot does not fit
    map_error: float = 0.08             # so much narrower may a door be on the map
    door_width: float = 1.00            # wider openings need no help
    door_depth: float = 0.60            # a longer narrow place is a corridor
    before: float = 0.80                # straight run before the wall: the controller settles within about 0.3 m
    after: float = 0.50                 # until the arms are out and the controller no longer looks round the corner
    longest: float = 1.30               # an open door leaf makes the narrow place that long: no turning beside it
    lookahead: float = 0.20             # the controller turns this much before a corner of the path
    ease: float = 0.50                  # so gently back to the line: between the posts there is no room to turn
    max_shift: float = 0.12             # a measured middle further from the map's is something else
    max_turn: float = math.radians(12.0)
    step: float = 0.05


@dataclass(frozen=True)
class Door:
    x: float                            # middle of the opening
    y: float
    yaw: float                          # direction of travel, square to the wall
    width: float
    measured: bool = False

    def local(self, points) -> np.ndarray:
        """Points as (along, across): along = 0 in the wall, across > 0 on the left."""

        p = np.asarray(points, dtype=float).reshape(-1, 2) - (self.x, self.y)
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return np.stack([c * p[:, 0] + s * p[:, 1], -s * p[:, 0] + c * p[:, 1]], axis=1)

    def world(self, along: float, across: float = 0.0) -> np.ndarray:
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return np.array([self.x + c * along - s * across, self.y + s * along + c * across])


def resample(path, step: float) -> np.ndarray:
    p = np.asarray(path, dtype=float).reshape(-1, 2)
    if len(p) < 2:
        return p
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    keep = np.r_[True, np.diff(run) > 1e-9]
    p, run = p[keep], run[keep]
    if len(p) < 2:
        return p
    at = np.append(np.arange(0.0, run[-1], step), run[-1])
    return np.stack([np.interp(at, run, p[:, i]) for i in (0, 1)], axis=1)


def opening(door: Door, points: np.ndarray, half_cell: float, rank: int = 1) -> Optional[tuple]:
    """(right edge, left edge) of the opening across the door, or None if one side is missing.

    rank: the how manieth nearest point counts as the edge, so that one stray beam does not.
    """

    q = door.local(points)
    q = q[(np.abs(q[:, 0]) < 0.13) & (np.abs(q[:, 1]) < 0.75)]
    left, right = np.sort(q[q[:, 1] > 0.0, 1]), np.sort(-q[q[:, 1] <= 0.0, 1])
    if len(left) < rank or len(right) < rank:
        return None
    return half_cell - right[rank - 1], left[rank - 1] - half_cell


def fit(door: Door, points: np.ndarray, half_cell: float, rank: int = 1, search: float = math.radians(40.0)) -> Optional[Door]:
    """The door square to its wall and in the middle of its opening, from obstacle points around it.

    The wall is the direction in which points on both sides of the opening lie on one common line.
    """

    points = points[np.hypot(points[:, 0] - door.x, points[:, 1] - door.y) < 1.1]
    best, found = 0.0, None
    for turn in np.arange(-search, search + 1e-9, math.radians(2.0)):
        q = replace(door, yaw=door.yaw + turn).local(points)
        q = q[(np.abs(q[:, 0]) < 0.35) & (np.abs(q[:, 1]) > 0.25)]
        if len(q) < 4:
            continue
        for at in np.arange(-0.30, 0.301, 0.03):
            wall = q[np.abs(q[:, 0] - at) < 0.035, 1]
            sides = [len(np.unique(np.floor(side / 0.05))) for side in (wall[wall > 0.0], -wall[wall < 0.0])]
            # A corner next to the door leaves little wall on one side: both count, but none may be missing.
            score = sum(sides) - 0.02 * abs(math.degrees(turn)) - abs(at) if min(sides) >= 2 else 0.0
            if score > best:
                best, found = score, (turn, at)
    if found is None:
        return None
    turn, at = found
    seen = replace(door, yaw=door.yaw + turn)
    q = seen.local(points)
    slope, thick = 0.0, 0.05 + 1.2 * half_cell           # in the map a wall is several cells thick
    for _ in range(3):
        wall = q[(np.abs(q[:, 0] - at - slope * q[:, 1]) < thick) & (np.abs(q[:, 1]) > 0.25)]
        slope, at = np.polyfit(wall[:, 1], wall[:, 0], 1)
    x, y = seen.world(float(at))
    seen = Door(float(x), float(y), seen.yaw - math.atan(slope), door.width)
    edges = opening(seen, points, half_cell, rank)
    if edges is None:
        return None
    x, y = seen.world(0.0, (edges[0] + edges[1]) / 2)
    return Door(float(x), float(y), math.atan2(math.sin(seen.yaw), math.cos(seen.yaw)), edges[1] - edges[0])


def axis(door: Door, points: np.ndarray, search: float) -> Optional[float]:
    """Turn (rad) from the door's yaw to the true one, from everything that is square to the wall.

    An open door leaf hides the wall on its side. A line fitted through "the wall on both sides" then runs through the
    leaf and is up to 14 degrees off. But walls, posts, and leaves are parallel or square to each other: in the right
    direction the points pile up on few lines, whichever of them the LiDAR sees.
    """

    q = door.local(points)
    q = q[(np.abs(q[:, 0]) < 0.95) & (np.abs(q[:, 1]) < 1.0)]
    if len(q) < 12:
        return None
    bin_, cells = 0.02, 200
    q = q[np.unique(np.floor(q / bin_).astype(int), axis=0, return_index=True)[1]]      # near and far count the same
    turns = np.arange(-search, search + 1e-9, math.radians(0.5))
    c, s = np.cos(turns)[:, None], np.sin(turns)[:, None]
    along, across = c * q[:, 0] + s * q[:, 1], -s * q[:, 0] + c * q[:, 1]
    row, score = np.repeat(np.arange(len(turns)), len(q)), np.zeros(len(turns))
    for values, weight in ((along, 1.0), (across, 0.5)):                                # a leaf need not stand square
        for shift in (0.0, bin_ / 2):
            at = np.floor((values + shift) / bin_).astype(int).ravel() + cells // 2
            pile = np.bincount(row * cells + at, minlength=len(turns) * cells).reshape(len(turns), cells)
            score += weight * (np.maximum(pile - 3.0, 0.0) ** 2).sum(axis=1)
    score *= np.exp(-turns ** 2 / (2 * math.radians(6.0) ** 2))                          # the map is right to a few degrees
    best = int(np.argmax(score))
    if score[best] <= 0.0:
        return None
    near = slice(max(0, best - 2), best + 3)
    weight = np.maximum(score[near] - 0.6 * score[best], 0.0)
    return float((turns[near] * weight).sum() / weight.sum())


def tightest(x: float, y: float, yaw: float, walls: np.ndarray, half_cell: float) -> tuple:
    """(width, direction) of the narrowest opening around this point of a path, square to any direction up to 75 degrees.

    A path that comes round the corner of a bed meets a door at an angle; across the path the door looks wide open.
    """

    q = walls - (x, y)
    q = q[np.hypot(q[:, 0], q[:, 1]) < 0.80]
    if len(q) == 0:
        return math.inf, yaw
    turns = yaw + np.radians(np.arange(-75.0, 75.1, 15.0))
    along = np.abs(q[:, :1] * np.cos(turns) + q[:, 1:] * np.sin(turns))
    across = q[:, 1:] * np.cos(turns) - q[:, :1] * np.sin(turns)
    beside = along < 0.13
    left = np.where(beside & (across > 0.0), across, np.inf).min(axis=0)
    right = np.where(beside & (across <= 0.0), -across, np.inf).min(axis=0)
    width = left + right - 2 * half_cell
    best = int(np.argmin(width))
    return float(width[best]), float(turns[best])


def doors_on(path, walls: np.ndarray, half_cell: float, limits: Limits = Limits()) -> List[Door]:
    """Narrow places of the saved map on this path, in the order in which it passes them."""

    p = resample(path, limits.step)
    if len(p) < 5 or len(walls) == 0:
        return []
    ahead = p[np.minimum(np.arange(len(p)) + 4, len(p) - 1)] - p[np.maximum(np.arange(len(p)) - 4, 0)]
    yaw = np.arctan2(ahead[:, 1], ahead[:, 0])
    width, square = np.array([tightest(*p[i], yaw[i], walls, half_cell) for i in range(len(p))]).T
    narrow, found = np.flatnonzero(width < limits.door_width), []
    for group in np.split(narrow, np.flatnonzero(np.diff(narrow) > 2) + 1):
        if len(group) == 0:
            continue
        i = group[int(np.argmin(width[group]))]
        door = fit(Door(*p[i], float(square[i]), float(width[i])), walls, half_cell)
        if door is None or not limits.narrowest - limits.map_error < door.width < limits.door_width:
            continue
        q = door.local(p)
        inside = (np.abs(q[:, 1]) < 0.5) & (np.abs(q[:, 0]) < 1.0)
        if not (q[inside, 0].min(initial=0.0) < 0.0 < q[inside, 0].max(initial=0.0)):
            continue                                    # the path passes by, not through
        depth = [opening(replace(door, x=float(x), y=float(y)), walls, half_cell) for x, y in
                 (door.world(a) for a in (-limits.door_depth, limits.door_depth))]
        if all(e is not None and e[1] - e[0] < limits.door_width for e in depth):
            continue                                    # a corridor
        if all(math.hypot(door.x - d.x, door.y - d.y) > 0.3 for d in found):
            found.append(door)
    return found


def measure(door: Door, scan: np.ndarray, limits: Limits = Limits()) -> Optional[Door]:
    """The same door as the LiDAR sees it now, or None if that is not believable."""

    points = scan[np.hypot(scan[:, 0] - door.x, scan[:, 1] - door.y) < 1.4]
    turn = axis(door, points, limits.max_turn)
    if turn is None:
        return None
    seen = replace(door, yaw=door.yaw + turn)
    q = seen.local(points)
    q = q[(np.abs(q[:, 0]) < 0.25) & (np.abs(q[:, 1]) > 0.25) & (np.abs(q[:, 1]) < 1.0), 0]
    if len(q):                                          # the face of the wall: where most points are
        pile = np.bincount(np.floor((q + 0.26) / 0.02).astype(int), minlength=26).astype(float)
        pile += 0.5 * np.r_[pile[1:], 0.0] + 0.5 * np.r_[0.0, pile[:-1]]
        face = (int(np.argmax(pile)) + 0.5) * 0.02 - 0.26
        x, y = seen.world(float(np.median(q[np.abs(q - face) < 0.02])) if np.any(np.abs(q - face) < 0.02) else 0.0)
        seen = replace(seen, x=float(x), y=float(y))
    edges = opening(seen, points, 0.0, rank=3)
    if edges is None:
        return None
    x, y = seen.world(0.0, (edges[0] + edges[1]) / 2)
    seen = Door(float(x), float(y), math.atan2(math.sin(seen.yaw), math.cos(seen.yaw)), edges[1] - edges[0])
    along, across = door.local([(seen.x, seen.y)])[0]
    turn = math.atan2(math.sin(seen.yaw - door.yaw), math.cos(seen.yaw - door.yaw))
    if abs(across) > limits.max_shift or abs(along) > 0.25 or abs(turn) > limits.max_turn or abs(seen.width - door.width) > limits.max_shift:
        return None
    return replace(seen, measured=True)


def sides(door: Door, scan: np.ndarray) -> dict:
    """{(piece of 10 cm along the lane, side): across} for every surface beside the lane that runs along it.

    Those are the posts and above all an open door leaf. A wall that ends at the opening is no such surface.
    """

    q, found = door.local(scan), {}
    piece = np.floor(q[:, 0] / 0.1).astype(int)
    for side in (1, -1):
        for k in range(-2, 9):
            near = np.sort(side * q[(piece == k) & (side * q[:, 1] > 0.20) & (side * q[:, 1] < 0.60), 1])
            near = near[near < near[2] + 0.03] if len(near) > 3 else near[:0]
            if len(near) > 3 and near.std() < 0.009:
                found[k, side] = side * float(np.median(near))
    return found


def follow(before: Door, picture: dict, scan: np.ndarray, limits: Limits = Limits()) -> Optional[Door]:
    """The same door from beside or behind its posts, where blind sectors hide them: the leaf tells how far the robot is off."""

    turn = axis(before, scan[np.hypot(scan[:, 0] - before.x, scan[:, 1] - before.y) < 1.4], math.radians(5.0))
    if turn is None:
        return None
    turned = replace(before, yaw=before.yaw + turn)
    now = sides(turned, scan)
    moved = [now[key] - picture[key] for key in now if key in picture and abs(now[key] - picture[key]) < 0.06]
    if len(moved) < 3 or np.ptp(np.percentile(moved, (25, 75))) > 0.015:
        return None
    x, y = turned.world(0.0, float(np.median(moved)))
    return replace(turned, x=float(x), y=float(y))


def clearance(points: np.ndarray, obstacles: np.ndarray) -> float:
    if len(obstacles) == 0:
        return math.inf
    return float(np.sqrt(((points[:, None, :] - obstacles[None, :, :]) ** 2).sum(-1).min()))


def seen_by_the_l2_alone(points: np.ndarray, known: np.ndarray, near: float = 0.08, cell: float = 0.03) -> np.ndarray:
    """What stands above or below the plane of the small LiDAR, such as a drawer or a table top, one point per cell.

    Walls, door posts, and leaves are in ``known`` (scan and map) more exactly than the L2 measures them: its points
    within 8 cm of them are left out, or its noise would make a narrow door look tighter than it is.
    """

    if len(points) == 0:
        return np.empty((0, 2))
    points = (np.unique(np.floor(points[:, :2] / cell).astype(int), axis=0) + 0.5) * cell
    if len(known) == 0:
        return points
    far = [np.sqrt(((part[:, None, :] - known[None, :, :]) ** 2).sum(-1).min(axis=1)) > near for part in np.array_split(points, len(points) // 500 + 1)]
    return points[np.concatenate(far)]


def join(path: np.ndarray, to: np.ndarray, yaw: float, obstacles: np.ndarray, limits: Limits, turn_free: bool) -> Optional[tuple]:
    """(cost, path) that leaves the given path where ``to`` needs the least turning, and arrives there in direction yaw.

    Not at the nearest point: there the robot can already have passed ``to`` and would have to turn back.
    turn_free: the path starts where the robot stands, so its first direction costs nothing.
    """

    way = to - path
    length = np.hypot(way[:, 0], way[:, 1])
    here = np.gradient(path, axis=0) if len(path) > 1 else way
    course, wayward = np.arctan2(here[:, 1], here[:, 0]), np.arctan2(way[:, 1], way[:, 0])
    wayward = np.where(length < 0.02, yaw, wayward)
    turning = np.abs(np.angle(np.exp(1j * (yaw - wayward))))
    leaving = np.abs(np.angle(np.exp(1j * (wayward - course))))
    if turn_free:
        leaving[0] = 0.0
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))] if len(path) > 1 else np.zeros(1)
    cost = turning + leaving + 0.5 * (run + length)
    keep = limits.half_width + limits.margin
    for room in (keep + limits.slack + 0.05, keep + limits.slack, keep, limits.half_width):     # better a longer way than a tight one
        for i in np.argsort(cost)[:: max(1, len(cost) // 12)][:12]:
            line = resample([path[i], to], limits.step) if length[i] > limits.step else to[None]
            if clearance(line, obstacles) > room:
                return float(cost[i]) + 6.0 * (keep + limits.slack + 0.05 - room), np.vstack([path[:i + 1], line])
    return None


def crossing(path: np.ndarray, door: Door, start: int = 0) -> Optional[int]:
    """Index of the last point before the path goes through this door."""

    q = door.local(path)
    through = (q[:-1, 0] < 0.0) & (q[1:, 0] >= 0.0) & (np.abs(q[:-1, 1]) < door.width / 2)
    at = np.flatnonzero(through[start:])
    return start + int(at[0]) if len(at) else None


@dataclass(frozen=True)
class Lane:
    """The straight run through a door. Between the posts it is the axis of the door.

    In front of them and behind them it keeps away from an open leaf, as far as there is room on the other side: the
    leaf is long, and every centimetre by which the position drifts beside it counts. The bend is gentle (radius 4 m,
    at most 4 degrees), because the arms hang behind the axle and swing towards the leaf at first.
    """

    door: Door
    before: float = 0.0                 # so far across it goes in front of the posts, m; > 0 to the left
    behind: float = 0.0

    @staticmethod
    def through(door: Door, obstacles: np.ndarray, limits: Limits) -> "Lane":
        q, room = door.local(obstacles), []
        for direction, posts in ((-1.0, 0.15), (1.0, 0.25)):    # counted from the face of the wall; the posts are as deep as it
            beside = q[(direction * q[:, 0] > posts) & (direction * q[:, 0] < 0.90)]
            left, right = (np.sort(side * beside[side * beside[:, 1] > 0.0, 1]) for side in (1.0, -1.0))
            left, right = (min(float(s[2]), 0.60) if len(s) > 2 else 0.60 for s in (left, right))
            close = min(left, right) < limits.half_width + 0.10
            room.append(max(-0.05, min(0.05, (left - right) / 2)) if close else 0.0)
        return Lane(door, *room)

    def across(self, along) -> np.ndarray:
        along = np.asarray(along, dtype=float)
        # The arms, 4 to 14 cm behind the axle, are between the posts until 0.19 m behind the wall.
        found = np.zeros_like(along)
        for room, away in ((self.before, -along - 0.25), (self.behind, along - 0.10)):
            away = np.maximum(away, 0.0)
            bend = np.where(away < 0.28, away ** 2 / 8.0, 0.07 * (away - 0.14))
            found = found + math.copysign(1.0, room) * np.minimum(bend, abs(room))
        return found

    def point(self, along: float) -> np.ndarray:
        return self.door.world(along, float(self.across(along)))

    def beside(self, points) -> np.ndarray:
        """Points as (along, across), across counted from the lane."""

        q = self.door.local(points)
        return np.stack([q[:, 0], q[:, 1] - self.across(q[:, 0])], axis=1)


def occupied(lane: Lane, obstacles: np.ndarray, limits: Limits, start: float = -0.30, end: float = 0.30) -> bool:
    """Something stands where the robot drives through this door. One point alone is noise."""

    o = lane.beside(obstacles)
    return int(((np.abs(o[:, 1]) < limits.half_width + 0.005) & (o[:, 0] > start) & (o[:, 0] < end)).sum()) > 1


def tightness(lane: Lane, along: float, obstacles: np.ndarray, limits: Limits) -> float:
    """How much room is missing to turn on the spot there, m. Turning, the arms sweep 3 cm more than driving straight."""

    room = clearance(lane.point(along)[None], obstacles) - limits.turning_radius
    return max(0.0, limits.margin + limits.slack - room)


def approach(p: np.ndarray, keep: int, middle: int, lane: Lane, obstacles: np.ndarray, limits: Limits, standing: bool) -> Optional[tuple]:
    """(head of the path, start of the straight run) to the point on the lane from which the robot goes straight.

    standing: the robot is at ``keep``, so its direction there costs nothing.
    """

    q = lane.door.local(p)
    if standing and -limits.before < q[keep, 0] < limits.longest and abs(q[keep, 1]) < 0.25 and np.all(np.abs(q[keep:middle + 1, 1]) < 0.30):
        return p[:keep], float(q[keep, 0])              # already in front of the door, or in it: on the lane at once
    ways = []
    if middle < keep:
        return None                                     # behind the wall, but beside the lane
    for before in np.arange(0.35, limits.longest + 0.01, 0.05):
        if occupied(lane, obstacles, limits, -before, 0.0):
            break
        way = join(p[keep:middle + 1], lane.point(-before), lane.door.yaw, obstacles, limits, standing)
        if way is not None:                             # 10 cm more of straight run are worth 17 degrees more of turning
            tight = tightness(lane, -before, obstacles, limits)             # there the motion gate would stop the turn
            ways.append((way[0] + 3.0 * max(0.0, limits.before - before) + 1.0 * max(0.0, before - limits.before) + 40.0 * tight,
                         float(before), way[1]))
    if not ways:
        return None
    _, before, way = min(ways, key=lambda w: w[0])
    return np.vstack([p[:keep], way]), -before


def way_out(lane: Lane, obstacles: np.ndarray, limits: Limits) -> Optional[float]:
    """How far the robot goes straight on behind the door before it may turn."""

    found = []
    for after in np.arange(0.30, limits.longest + 0.01, 0.05):
        if occupied(lane, obstacles, limits, 0.0, after):
            break
        tight = max(tightness(lane, after - early, obstacles, limits) for early in (0.0, limits.lookahead / 2, limits.lookahead))
        found.append((40.0 * tight + abs(after - limits.after), float(after)))
    return min(found)[1] if found else None


def straighten(path, door: Door, obstacles: np.ndarray, limits: Limits = Limits(), keep: int = 0,
               following: Optional[Door] = None, standing: bool = True) -> Optional[tuple]:
    """(path, end of the straight run, how far it goes on behind the door, the run), or None if it does not fit.

    keep: the points before this one stay. standing: there the robot is, else there the way out of the door before ends.
    following: the next door; the way out of this one ends before it.
    """

    p = np.asarray(path, dtype=float).reshape(-1, 2)
    p, keep = np.vstack([p[:keep], resample(p[keep:], limits.step)]), min(keep, len(p) - 1)
    middle = crossing(p, door, max(0, keep - int(limits.longest / limits.step)) if standing else keep)
    if middle is None:
        return None
    last = crossing(p, following, middle + 1) if following is not None else None
    last = len(p) - 1 if last is None else last
    obstacles = obstacles[np.hypot(obstacles[:, 0] - door.x, obstacles[:, 1] - door.y) < 2.0]
    lane = Lane.through(door, obstacles, limits)
    if occupied(lane, obstacles, limits):
        return None                                     # something stands in the door

    after = way_out(lane, obstacles, limits)
    head = approach(p, keep, middle, lane, obstacles, limits, standing)
    if after is None or head is None or head[1] > after - limits.step:
        return None
    head, start = head
    line = np.array([lane.point(a) for a in np.arange(start, after, limits.step)])
    tail = join(p[last:max(middle, keep):-1], line[-1], door.yaw + math.pi, obstacles, limits, False)              # the same, seen from the goal
    if tail is None:
        return None
    return np.vstack([head, line, tail[1][::-1], p[last + 1:]]), len(head) + len(line), after, lane


def ease_in(path: np.ndarray, lane: Lane, robot, after: float, obstacles: np.ndarray, limits: Limits) -> np.ndarray:
    """The same path, but where there is no room to turn it comes back to the straight line gently.

    A slip on the threshold puts the robot beside the line at once. A controller that then looks 0.20 m ahead turns on
    the spot, and between the posts or beside a leaf the arms have no room for that. In front of the door they have,
    and there every centimetre must be gone before the arms reach the posts.
    """

    along, across = lane.beside([robot[:2]])[0]
    if not (0.005 < abs(across) < 0.08 and -limits.before < along < after) or not tightness(lane, along, obstacles, limits):
        return path
    reach = min(limits.ease, max(0.35, -along))
    p = np.array(path, dtype=float)
    q = lane.beside(p)
    here = int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin())
    for i in range(here, len(p)):
        u = (q[i, 0] - along) / reach
        if u >= 1.0 or abs(q[i, 1]) > 0.02:
            break
        u = max(u, 0.0)
        p[i] = lane.door.world(q[i, 0], float(lane.across(q[i, 0])) + q[i, 1] + across * (1.0 - u * u * (3.0 - 2.0 * u)))
    return p


def up_to(path, door: Door, obstacles: np.ndarray, limits: Limits, keep: int, standing: bool) -> np.ndarray:
    """The path only as far as the place in front of the door where the robot waits."""

    p = np.asarray(path, dtype=float).reshape(-1, 2)
    p, keep = np.vstack([p[:keep], resample(p[keep:], limits.step)]), min(keep, len(p) - 1)
    middle = crossing(p, door, keep)
    if middle is None:
        return p
    near = obstacles[np.hypot(obstacles[:, 0] - door.x, obstacles[:, 1] - door.y) < 2.0]
    near = near[np.abs(door.local(near)[:, 0]) > 0.02] if len(near) else near
    lane = Lane.through(door, near, limits)
    found = approach(p, keep, middle, lane, near, limits, standing)
    if found is not None:
        return np.vstack([found[0], lane.point(found[1] + 0.02)])
    along = door.local(p)[:, 0]                         # no room on the axis: stay 0.60 m away from the door
    stop = next((i for i in range(keep, middle + 1) if along[i] > -0.60), middle)
    return p[:max(stop, 1) + 1]


@dataclass
class Passage:
    """A door on the present path."""

    door: Door                          # of the saved map
    seen: Optional[Door] = None         # as the LiDAR measured it
    left_out: int = 0                   # views since then, because the robot was turning
    entered: bool = False               # the robot has been in it
    passed: bool = False
    fitted: bool = False                # the last path goes straight through it
    used: Optional[Lane] = None         # the line it goes on there
    after: float = Limits.after         # how far it goes on straight behind the door
    cell: float = 0.05                  # of the saved map
    picture: dict = field(default_factory=dict)     # what stands beside the lane, seen from in front of the door

    def width(self) -> float:
        """Clear width; the map draws a door about one cell too narrow."""

        return self.seen.width if self.seen is not None else self.door.width + self.cell


class DoorPath:
    """Keeps the doors of the present path and what the LiDAR has measured of them."""

    def __init__(self, walls: np.ndarray, half_cell: float, limits: Limits = Limits()) -> None:
        self.walls, self.half_cell, self.limits = np.asarray(walls, dtype=float).reshape(-1, 2), half_cell, limits
        self.planned, self.path, self.last, self.passages = None, None, None, []    # the planner's path, the same from in front of the door
        self.fine, self.at = None, 0                    # the path in steps of 5 cm, and how far the robot has come on it
        self.precise, self.waiting = False, ""

    def set_path(self, path) -> None:
        path = np.asarray(path, dtype=float).reshape(-1, 2)
        if self.planned is not None and np.array_equal(self.planned, path):
            return
        known, self.planned, self.path, self.last, self.passages = self.passages, path, path, None, []
        for k in known:                                 # planned anew while the robot is in the door: the path begins behind the wall
            q = (k.seen or k.door).local(path[[0, min(6, len(path) - 1)]])
            if not k.passed and 0.0 <= q[0, 0] < k.after and abs(q[0, 1]) < 0.10 and q[1, 0] > q[0, 0]:
                self.path = np.vstack([(k.seen or k.door).world(-0.30), (k.seen or k.door).world(-0.05), path])
        self.fine, self.at = resample(self.path, self.limits.step), 0
        for door in doors_on(self.path, self.walls, self.half_cell, self.limits):
            same = next((k for k in known if k.seen is not None and math.hypot(k.door.x - door.x, k.door.y - door.y) < 0.3
                         and math.cos(k.door.yaw - door.yaw) > 0.9), Passage(door))
            self.passages.append(Passage(door, same.seen, cell=2 * self.half_cell, picture=same.picture))

    def look(self, robot, scan: np.ndarray, turning: bool = False) -> None:
        """robot: x, y of the axle; scan: points. Both in the frame of the path.

        turning: the robot turns while it measures. A revolution of the LiDAR takes 0.1 s, so at 0.2 rad/s the door
        smears by about a degree, 1 cm. Such a view is left out, but never more than two in a row: the position drifts
        by more than that in ten seconds.
        """

        for i, p in enumerate(self.passages):
            along, across = p.door.local([robot[:2]])[0]
            if -0.10 < along < p.after and abs(across) < 0.25:
                p.entered = True
                for before in self.passages[:i]:
                    before.passed = True
            # Out of it straight ahead, or round the corner. A door that never counted as passed turned the robot round two rooms later.
            p.passed = p.passed or bool(along > p.after + 0.05 and abs(across) < 0.6 or p.entered and along > 0.25 and abs(across) > 0.30)
            if p.passed or math.hypot(along, across) > 2.0:
                continue
            if turning and p.seen is not None and p.left_out < 2:
                p.left_out += 1
                continue
            before = p.seen
            if along > 0.0 and len(p.picture) > 2:
                seen = follow(before, p.picture, scan, self.limits)
            else:
                seen = measure(p.door, scan, self.limits) if along < 0.20 else None
            if seen is None or before is not None and seen.width > before.width + 0.02:
                continue                                # a hidden edge makes the opening look wider, never narrower (3000 views)
            if before is not None:
                turn = math.atan2(math.sin(seen.yaw - before.yaw), math.cos(seen.yaw - before.yaw))
                deep, aside = map(float, before.local([(seen.x, seen.y)])[0])       # which face of the wall it saw does not matter
                x, y = seen.x - deep * math.cos(seen.yaw), seen.y - deep * math.sin(seen.yaw)
                # Noise is averaged. More than 1 cm to the side is no noise: the robot slipped on a threshold, or the
                # position was corrected. Then the new line counts at once (Amadeus, 2026-12-23), as it does when the
                # opening is narrower now: until then an edge was hidden.
                new = 1.0 if abs(aside) > 0.01 or seen.width < before.width - 0.02 else 0.5
                seen = replace(seen, x=before.x + new * (x - before.x), y=before.y + new * (y - before.y), yaw=before.yaw + new * turn,
                               width=before.width + new * (seen.width - before.width))
            p.seen, p.left_out = seen, 0
            if along < 0.0:
                for key, value in sides(seen, scan).items():
                    p.picture[key] = 0.7 * p.picture.get(key, value) + 0.3 * value

    def side_margin(self, robot) -> Optional[float]:
        """How close the robot may come at its sides, where it is now: only on the measured line through a narrow door.

        None everywhere else. The motion gate decides whether it follows (contracts/ros/motion-gate.md).
        """

        for p in self.passages:
            if p.passed or not p.fitted or p.used is None or p.seen is None or p.width() >= self.limits.narrow:
                continue
            along, across = p.used.beside([robot[:2]])[0]
            turned = math.remainder(robot[2] - p.used.door.yaw, 2.0 * math.pi)
            room = p.seen.width / 2 - self.limits.half_width
            if -self.limits.before < along < p.after + 0.05 and abs(across) < room + 0.01 and abs(turned) < math.radians(10.0):
                return self.limits.side_tight if p.seen.width < self.limits.tight else self.limits.side
        return None

    def _still_fits(self, ahead: List[Passage], robot, scan: np.ndarray, more: np.ndarray) -> bool:
        """The last path is still right: no door has moved, and nothing came close.

        Working it out afresh every second lets it jump between two ways that are about equally good. At every jump
        the controller stops and turns on the spot; often enough in a row, and the robot gets nowhere.
        """

        if self.last is None:
            return False
        lane = np.ones(len(scan), dtype=bool)
        for p in ahead:
            door = p.seen or p.door
            if not p.fitted or p.used is None:
                return False
            across, turn = p.used.door.local([(door.x, door.y)])[0, 1], math.sin(door.yaw - p.used.door.yaw)
            if abs(across) > 0.007 or abs(turn) > math.radians(0.8):
                return False
            if p.seen is not None:
                if occupied(replace(p.used, door=door), np.vstack([scan, more]), self.limits, -0.30, p.after):
                    return False
                q = door.local(scan)
                lane &= (np.abs(q[:, 0]) > 0.35) | (np.abs(q[:, 1]) > 0.70)
        here = int(np.hypot(self.last[:, 0] - robot[0], self.last[:, 1] - robot[1]).argmin())
        coming = self.last[here:here + int(2.0 / self.limits.step)]
        close = np.vstack([scan[lane], more])
        close = close[np.hypot(close[:, 0] - robot[0], close[:, 1] - robot[1]) < 2.0]
        return clearance(coming, close) > self.limits.half_width - 0.01

    def result(self, robot, scan: np.ndarray, more: np.ndarray = np.empty((0, 2))) -> np.ndarray:
        """The path to drive now. Without a door on it, it is the planner's path, point for point.

        more: obstacles that the scan does not show (seen_by_the_l2_alone). Doors are measured without them. What stands
        out at the edge of a narrow lane, such as a door handle, stays the business of the L2's stop zones.
        Sets ``precise`` (a narrow door is near: drive slowly and exactly) and ``waiting`` (why the path ends in front
        of a door, or "").
        """

        path, keep, ahead = self.path, 0, [p for p in self.passages if not p.passed]
        for p in ahead:
            # Its noise of a few centimetres decides nothing at the edges of a narrow lane, beside posts and leaf.
            q = np.abs((p.seen or p.door).local(more))
            at_the_edge = (q[:, 0] < self.limits.longest) & (np.abs(q[:, 1] - self.limits.half_width) < 0.10)
            more = more[~at_the_edge] if p.width() < self.limits.narrow else more
        self.precise, self.waiting, reasons = False, "", []
        for p in ahead:
            door = p.seen or p.door
            along, across = p.door.local([robot[:2]])[0]
            narrow = p.width() < self.limits.narrow
            self.precise = self.precise or narrow and -self.limits.before - 0.3 < along and abs(across) < 0.6      # until it is passed
            reasons.append("" if not narrow else "not measured" if p.seen is None and math.hypot(along, across) < 1.5 else
                           "too narrow" if p.seen is not None and door.width < self.limits.narrowest else "")
        # What lies behind the robot is done. A path that may still leave the planner's path there does not come past it.
        coming = self.fine[self.at:self.at + int(1.5 / self.limits.step)]
        self.at += int(np.hypot(coming[:, 0] - robot[0], coming[:, 1] - robot[1]).argmin())
        if not any(reasons) and self._still_fits(ahead, robot, scan, more):
            return self.last
        if ahead:
            path, keep = np.vstack([self.fine[:self.at], robot[:2], self.fine[self.at + 1:]]), self.at
        for p, following, why in zip(ahead, ahead[1:] + [None], reasons):
            door, standing = p.seen or p.door, p is ahead[0]
            obstacles = np.vstack([scan if p.seen is not None else self.walls, more])
            made = None if why else straighten(path, door, obstacles, self.limits, keep,
                                               following and (following.seen or following.door), standing)
            if made is None and not why and p.width() < self.limits.narrow and p.seen is not None:
                why = "blocked"
            along, across = p.door.local([robot[:2]])[0]
            if made is None and p.fitted and self.last is not None and abs(along) < 0.6 and abs(across) < 0.4:
                return self.last                        # never change the path between the posts for lack of a measurement
            p.fitted, p.used = made is not None, made[3] if made is not None else None
            if why:
                self.waiting = why
                path = up_to(path, door, obstacles, self.limits, keep, standing)
                break
            if made is not None:
                path, keep, p.after = made[:3]
        if not self.waiting and not any(p.fitted for p in ahead):
            path = self.path
        for p in ahead:
            if p.fitted:
                obstacles = np.vstack([scan if p.seen is not None else self.walls, more])
                path = ease_in(path, p.used, robot, p.after, obstacles, self.limits)
        self.last = path
        return path
