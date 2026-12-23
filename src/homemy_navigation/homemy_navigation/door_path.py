"""Straight through doors, on the line that the LiDAR measures. Numpy only; no ROS.

A saved map is right to a few centimetres, so a planner that knows only the map meets a door 2 to 6 cm beside
its middle. HomeMy with hanging arms has 9 cm on each side in a 0.80 m door, of which the motion gate keeps 3.

This module takes the planner's path and replaces the piece at every door by a straight line through the middle
of the opening, square to the wall:

1. The saved map says where a narrow place is. A box or a person that only the LiDAR sees makes no door.
2. The LiDAR says where its middle is. Without a believable measurement the map's middle stays.
3. In any doubt the planner's path stays as it is.

The module commands nothing and checks nothing for safety: the controller, the costmaps, and the motion gate treat
the new path like any other. After Amadeus ``tuerweg.py`` and ``einparken.py`` (Roboter_ws 189faf15), idea only:
HomeMy's widest part, the arms, follows behind the axle, so it needs no separate parking for doors of 0.80 m.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import List, Optional

import numpy as np


@dataclass(frozen=True)
class Limits:
    half_width: float = 0.31            # hanging arms
    turning_radius: float = 0.345       # what the arms sweep around the axle
    door_width: float = 1.00            # wider openings need no help
    door_depth: float = 0.60            # a longer narrow place is a corridor
    before: float = 0.80                # straight run before the wall: the controller settles within about 0.3 m
    after: float = 0.50                 # until the arms are out and the controller no longer looks round the corner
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


def doors_on(path, walls: np.ndarray, half_cell: float, limits: Limits = Limits()) -> List[Door]:
    """Narrow places of the saved map on this path, in the order in which it passes them."""

    p = resample(path, limits.step)
    if len(p) < 5 or len(walls) == 0:
        return []
    ahead = p[np.minimum(np.arange(len(p)) + 4, len(p) - 1)] - p[np.maximum(np.arange(len(p)) - 4, 0)]
    yaw = np.arctan2(ahead[:, 1], ahead[:, 0])
    width = np.full(len(p), np.inf)
    for i in range(len(p)):
        edges = opening(Door(*p[i], yaw[i], 0.0), walls, half_cell)
        if edges is not None:
            width[i] = edges[1] - edges[0]
    narrow, found = np.flatnonzero(width < limits.door_width), []
    for group in np.split(narrow, np.flatnonzero(np.diff(narrow) > 2) + 1):
        if len(group) == 0:
            continue
        i = group[int(np.argmin(width[group]))]
        door = fit(Door(*p[i], yaw[i], float(width[i])), walls, half_cell)
        if door is None or not 2 * limits.half_width < door.width < limits.door_width:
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

    seen = fit(door, scan, 0.0, rank=3, search=limits.max_turn)
    if seen is None:
        return None
    along, across = door.local([(seen.x, seen.y)])[0]
    turn = math.atan2(math.sin(seen.yaw - door.yaw), math.cos(seen.yaw - door.yaw))
    if abs(across) > limits.max_shift or abs(along) > 0.25 or abs(turn) > limits.max_turn or abs(seen.width - door.width) > limits.max_shift:
        return None
    return replace(seen, measured=True)


def clearance(points: np.ndarray, obstacles: np.ndarray) -> float:
    if len(obstacles) == 0:
        return math.inf
    return float(np.sqrt(((points[:, None, :] - obstacles[None, :, :]) ** 2).sum(-1).min()))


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
    for i in np.argsort(cost)[:: max(1, len(cost) // 12)][:12]:
        line = resample([path[i], to], limits.step) if length[i] > limits.step else to[None]
        if clearance(line, obstacles) > limits.half_width:
            return float(cost[i]), np.vstack([path[:i + 1], line])
    return None


def crossing(path: np.ndarray, door: Door, start: int = 0) -> Optional[int]:
    """Index of the last point before the path goes through this door."""

    q = door.local(path)
    through = (q[:-1, 0] < 0.0) & (q[1:, 0] >= 0.0) & (np.abs(q[:-1, 1]) < door.width / 2)
    at = np.flatnonzero(through[start:])
    return start + int(at[0]) if len(at) else None


def straighten(path, door: Door, obstacles: np.ndarray, limits: Limits = Limits(), keep: int = 0,
               following: Optional[Door] = None) -> Optional[tuple]:
    """(path, end of the straight piece) with a straight line through this door, or None if it does not fit.

    keep: the points before this one belong to the door before and stay.
    following: the next door; the way out of this one ends before it.
    """

    p = np.asarray(path, dtype=float).reshape(-1, 2)
    p, keep = np.vstack([p[:keep], resample(p[keep:], limits.step)]), min(keep, len(p) - 1)
    q = door.local(p)
    middle = crossing(p, door, keep)
    if middle is None:
        return None
    last = crossing(p, following, middle + 1) if following is not None else None
    last = len(p) - 1 if last is None else last
    obstacles = obstacles[np.hypot(obstacles[:, 0] - door.x, obstacles[:, 1] - door.y) < 2.0]
    o = door.local(obstacles)
    if ((np.abs(o[:, 1]) < limits.half_width + 0.01) & (np.abs(o[:, 0]) < 0.30)).any():
        return None                                     # something stands in the door

    def free(along: float) -> bool:
        return clearance(door.world(along)[None], obstacles) > limits.turning_radius

    after = next((float(a) for a in np.arange(limits.after, 0.299, -0.05) if free(a)), None)
    if after is None:
        return None
    if keep == 0 and -limits.before < q[0, 0] < 0.0 and abs(q[0, 1]) < 0.25 and np.all(np.abs(q[:middle + 1, 1]) < 0.30):
        head, start = p[:1], float(q[0, 0])             # planned from here: the robot is already in front of the door
    else:
        ways = []
        for before in np.arange(limits.before, 0.349, -0.05):
            if free(-before):
                way = join(p[keep:middle + 1], door.world(-before), door.yaw, obstacles, limits, keep == 0)
                if way is not None:                     # 10 cm more of straight run are worth 17 degrees more of turning
                    ways.append((way[0] + 3.0 * (limits.before - before), before, way[1]))
        if not ways:
            return None
        _, before, way = min(ways, key=lambda w: w[0])
        head, start = np.vstack([p[:keep], way]), -float(before)
    tail = join(p[last:middle:-1], door.world(after), door.yaw + math.pi, obstacles, limits, False)     # the same, seen from the goal
    if tail is None:
        return None
    line = np.array([door.world(a) for a in np.arange(start, after, limits.step)])
    return np.vstack([head, line, tail[1][::-1], p[last + 1:]]), len(head) + len(line)


@dataclass
class Passage:
    """A door on the present path."""

    door: Door                          # of the saved map
    seen: Optional[Door] = None         # as the LiDAR measured it
    passed: bool = False
    fitted: bool = False                # the last path went straight through it


class DoorPath:
    """Keeps the doors of the present path and what the LiDAR has measured of them."""

    def __init__(self, walls: np.ndarray, half_cell: float, limits: Limits = Limits()) -> None:
        self.walls, self.half_cell, self.limits = np.asarray(walls, dtype=float).reshape(-1, 2), half_cell, limits
        self.path, self.last, self.passages = None, None, []

    def set_path(self, path) -> None:
        path = np.asarray(path, dtype=float).reshape(-1, 2)
        if self.path is not None and np.array_equal(self.path, path):
            return
        known, self.path, self.last, self.passages = self.passages, path, None, []
        for door in doors_on(path, self.walls, self.half_cell, self.limits):
            same = [k.seen for k in known if k.seen is not None and math.hypot(k.door.x - door.x, k.door.y - door.y) < 0.3
                    and math.cos(k.door.yaw - door.yaw) > 0.9]
            self.passages.append(Passage(door, same[0] if same else None))

    def look(self, robot, scan: np.ndarray) -> None:
        """robot: x, y of the axle; scan: points. Both in the frame of the path."""

        for p in self.passages:
            along, across = p.door.local([robot[:2]])[0]
            p.passed = p.passed or bool(along > self.limits.after + 0.05 and abs(across) < 0.6)
            if p.passed or along > 0.20 or math.hypot(along, across) > 2.0:
                continue                                # beside the posts it still sees them, beyond it does not
            seen, before = measure(p.door, scan, self.limits), p.seen
            if seen is None or before is not None and seen.width > before.width + 0.03:
                continue                                # a hidden edge makes the opening look wider, never narrower
            if before is not None:
                turn = math.atan2(math.sin(seen.yaw - before.yaw), math.cos(seen.yaw - before.yaw))
                along = float(before.local([(seen.x, seen.y)])[0, 0])       # which face of the wall it saw does not matter
                x, y = seen.x - along * math.cos(seen.yaw), seen.y - along * math.sin(seen.yaw)
                seen = replace(seen, x=(x + before.x) / 2, y=(y + before.y) / 2, yaw=before.yaw + turn / 2, width=min(seen.width, before.width))
            p.seen = seen

    def result(self, robot, scan: np.ndarray) -> np.ndarray:
        """The path to drive now. Without doors ahead it is the planner's path, point for point."""

        path, keep, ahead = self.path, 0, [p for p in self.passages if not p.passed]
        for p, following in zip(ahead, ahead[1:] + [None]):
            made = straighten(path, p.seen or p.door, scan if p.seen is not None else self.walls, self.limits, keep,
                              following and (following.seen or following.door))
            if made is not None:
                (path, keep), p.fitted = made, True
                continue
            along, across = p.door.local([robot[:2]])[0]
            if p.fitted and self.last is not None and abs(along) < 0.6 and abs(across) < 0.4:
                return self.last                        # never change the path between the posts for lack of a measurement
            p.fitted = False
        self.last = path
        return path
