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

The handle of an open leaf stands 5 to 6 cm out into the way, about 0.65 m behind the wall or in front of it. The small
LiDAR does not see it, the L2 does. Between the posts the robot stays in the middle; on the 0.6 m between posts and
handle it moves over to the other side, as far as it must and as there is room (``Jut``, ``Lane``).

Stuck in a door all the same, for example after a slip on the threshold, the robot goes back up to 0.30 m on the way it
has just come and tries again. It does so anywhere else, too, when its wheels spin, for example at the edge of a carpet
(``WayBack``; owner decisions 2026-12-23).

The module commands nothing and checks nothing for safety: the controller, the costmaps, and the motion gate treat
the new path like any other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Callable, List, Optional, Tuple

import numpy as np
from scipy.spatial import cKDTree

from homemy_navigation.another_way import EASY, ROOM, Floor, length_of_the_way
from homemy_navigation.beside_low_things import KEPT, Gap, is_the_same, low_things, middle_of, narrow_place
from homemy_navigation.door_line import STEEPEST, TURN, WIDEST, roomiest, room_along
from homemy_navigation.in_the_middle import to_the_middle
from homemy_navigation.true_shape import (AHEAD, AS_BEFORE, CASTERS, ENOUGH, HELD, NEARLY_SQUARE, OPEN, REACH, STAGE, SWING_HANDS, SWING_LEAST, SWING_ROUND,
                                          TIGHT, Ahead, Sill, Things, closed_across, comes_square, for_each_part, meets_askew, poses_on, stage,
                                          straight_then_round, to_an_open_place, turned, way_through)
from homemy_navigation.way_off import EDGE, KEEPS, Room, SIDES, SWEEP, UP_THERE, can_turn, moved, towards, way_off


@dataclass(frozen=True)
class Limits:
    half_width: float = 0.31            # hanging arms
    turning_radius: float = 0.345       # what the arms sweep around the axle
    margin: float = 0.03                # what the motion gate keeps free around the outline
    slack: float = 0.02                 # noise of the scan and error of the controller on top
    narrow: float = 0.75                # below this only straight, slowly, and on a measured line
    narrow_if_stuck: float = 0.80       # and below this once it was stuck there
    side: float = 0.01                  # so close may the robot come at its sides there (owner, 2026-12-23) ...
    side_tight: float = 0.005           # ... and here, below ``tight``
    tight: float = 0.70
    leans: float = 0.0135               # so much nearer its shoulders come to a post while only one drive wheel stands on a threshold of 5 mm: 0.7 degrees
    # So far may it look beside the line there. It needs hardly more room for that, 62.8 cm at 10 degrees and less beyond instead of
    # 62.0. With 10 degrees it stood fast in a door after somebody had pushed it there and turned it by 12 (simulation, 2026-12-25).
    askew: float = math.radians(20.0)
    narrowest: float = 0.635            # measured: below this the robot does not fit
    no_door: float = 0.66               # measured: below this it is no door but a gap between furniture (leaves_alone)
    roundabout: float = 3.0             # m: so much further rather than through a narrow place ...
    good_enough: float = 0.72           # ... that is narrower than this: with 5 cm on each side it gets through, and who knows what stands on the way round
    map_error: float = 0.13             # so much narrower may a gap be on the map: every one that the planner lets through is known
    door_width: float = 1.00            # wider openings need no help
    wide: float = 0.85                  # nor do those above that on the map when another one is near and not in line with it
    door_depth: float = 0.60            # a longer narrow place is a corridor
    before: float = 0.80                # straight run before the wall: the controller settles within about 0.3 m
    after: float = 0.62                 # until the casters are off the threshold when it turns, with 0.19 m to spare
    swings: float = 0.33                # so far from the axle the casters are: nearer to the posts than that it does not turn
    longest: float = 1.30               # an open door leaf makes the narrow place that long: no turning beside it
    lookahead: float = 0.20             # the controller turns this much before a corner of the path
    ease: float = 0.50                  # so gently back to the line: between the posts there is no room to turn
    past: float = 0.05                  # the arms stay so far from a handle: 3 cm that the L2 wants there, its noise, the controller
    roomy: float = 0.008                # with less room than that on the usual line through a narrow door a better one is searched for
    settle: float = 0.50                # so long before a handle the robot joins the lane: to settle, and the stop zone's 0.16 m
    past_least: float = 0.028           # below this the L2 would stop the robot beside it
    past_late: float = 0.010            # if an arm would pass the handle nearer than that behind the threshold, it goes back
    deepest: float = 0.08               # what stands further into the way than that is no handle but an obstacle
    handle: float = 0.055               # so far a handle stands out of the leaf: in a wider door it is no trouble
    furthest: float = 1.00              # from the wall: an open leaf ends before
    aside: float = 0.75                 # m from the axis: so far beside the way the handle of a leaf that stands wide open still matters
    views: int = 2                      # so often it must have been seen. Then it counts as seen
    sure: int = 4                       # so often, and only three looks more that do not show it make it unknown again
    looks: int = 3                      # so often the L2 must have looked through a door before it counts as one without a handle
    looks_long: int = 10                # so many answers (s) that takes at most: turning to the door, standing still, and those looks
    stuck_after: float = 8.0            # s with less than ``progress`` on the line through a door
    progress: float = 0.03              # m, or as many radians
    own_way: float = 0.03               # so close may its arms come on a way of its own between furniture (true_shape.py), at 0.05 m/s. In a measured
    #                                     door the owner has allowed less (``side``), here not: 3 cm is what the motion gate wants everywhere
    creeps_below: float = 0.055         # m beside a wall the arms may pass at the usual speed; nearer it creeps
    wedged_for: float = 4.0             # s beside a wall without a way out forwards; somebody who stands in front may just be leaving
    back: float = 0.30                  # so far back at most, on the way it has just come (owner, 2026-12-23)
    back_to_turn: float = 0.30          # and so far, if only there on its way it can turn round again. More than ``back`` only for trials in the
    #                                     simulation, until the owner decides otherwise: in 91 of 165 orders that ended wedged in it lay further back
    back_enough: float = 0.8            # share of the way back after which it tries again
    back_least: float = 0.03            # less is not worth it
    back_beside: float = 0.03           # m: further beside its own way than when it began, the robot stops going back
    back_askew: float = math.radians(10.0)      # or so much further askew; in doors it was 1.6 cm at most, and mostly below 6 degrees
    arms: tuple = (0.04, 0.14)          # m behind the axle: there the hanging arms begin and end
    hands: bool = False                 # one of them carries something, ahead of its arm (door_line.HANDS)
    steepest: float = math.radians(22.0)        # more must the robot not turn between leaf and handle: its arms swing out behind
    turns_over: float = math.radians(4.0)       # the controller stays 3 degrees below it as a rule; 24 degrees were the most ever
    bends: float = 0.30                 # m, radius of the way over there; at 0.04 m/s that is 0.13 rad/s
    over_from: float = 0.19             # m behind the front of the wall the casters, 0.25 m behind the axle, come to a threshold,
    over_to: float = 0.27               # and so far behind its back they are off it
    steers_from: float = 0.23           # from here on the robot steers again: that shows at the wheels only 2 to 4 cm later
    arms_behind: float = 0.17           # m behind the back of the wall the hanging arms have left the posts, and 3 cm
    back_age: float = 60.0              # s since it came that way; afterwards somebody may stand behind it
    back_after_spin: float = 8.0        # s until it rolls: when the wheels have spun, the position has to be found again first
    back_tries: int = 4                 # for each door, and at any other place; then it looks for a way round, or begins to count anew (DoorPath.goes_round)
    max_shift: float = 0.12             # a measured middle further from the map's is something else
    max_wider: float = 0.22             # so much wider may it be, seen from right in front of it: the map draws doors too narrow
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


def apart(door: Door, *others: Door) -> bool:
    """None of the others is the same one."""

    return all(math.hypot(door.x - o.x, door.y - o.y) > 0.3 for o in others)


def carried(points, said, says) -> np.ndarray:
    """Points of the map that a robot has measured, once the localization puts it at says and no longer at said (x, y, yaw).

    The robot has not moved for that. As seen from it, they lie where they did.
    """

    along, across = Door(*said, 0.0).local(points).T
    return Door(*says, 0.0).world(along, across).T


def door_carried(door: Door, said, says) -> Door:
    x, y = map(float, carried([(door.x, door.y)], said, says)[0])
    return replace(door, x=x, y=y, yaw=door.yaw + says[2] - said[2])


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


SQUARE = 16.0           # so many pieces of 5 cm of wall on one line is it worth when all walls around stand square to it; 10 to 30 are as good


def squareness(door: Door, points: np.ndarray, turns: np.ndarray) -> np.ndarray:
    """0 to 1 for each turn from the door's yaw: how well the points pile up on lines along and across it."""

    q, step, cells = door.local(points), 0.03, 120
    if len(q) == 0:
        return np.zeros(len(turns))
    c, s = np.cos(turns)[:, None], np.sin(turns)[:, None]
    score, row = np.zeros(len(turns)), np.repeat(np.arange(len(turns)), len(q))
    for values in (c * q[:, 0] + s * q[:, 1], -s * q[:, 0] + c * q[:, 1]):
        for shift in (0.0, step / 2):
            at = np.clip(np.floor((values + shift) / step).astype(int).ravel() + cells // 2, 0, cells - 1)
            score += (np.bincount(row * cells + at, minlength=len(turns) * cells).reshape(len(turns), cells).astype(float) ** 2).sum(axis=1)
    least, most = score.min(), score.max()
    return (score - least) / (most - least) if most > least else np.zeros(len(turns))


def fit(door: Door, points: np.ndarray, half_cell: float, rank: int = 1, search: float = math.radians(40.0)) -> Optional[Door]:
    """The door square to its wall and in the middle of its opening, from obstacle points around it.

    The wall is the direction in which points on both sides of the opening lie on one common line, and to which the walls
    around stand square. At the end of a corridor hardly wider than the door only 15 and 6 cm of its wall were left on the
    map: on both sides lay more points on a line 12 degrees askew (whole software, 2026-12-25).
    """

    points = points[np.hypot(points[:, 0] - door.x, points[:, 1] - door.y) < 1.1]
    best, found = 0.0, None
    turns = np.arange(-search, search + 1e-9, math.radians(2.0))
    for turn, square in zip(turns, squareness(door, points, turns)):
        q = replace(door, yaw=door.yaw + turn).local(points)
        q = q[(np.abs(q[:, 0]) < 0.35) & (np.abs(q[:, 1]) > 0.25)]
        if len(q) < 4:
            continue
        for at in np.arange(-0.30, 0.301, 0.03):
            wall = q[np.abs(q[:, 0] - at) < 0.035, 1]
            sides = [len(np.unique(np.floor(side / 0.05))) for side in (wall[wall > 0.0], -wall[wall < 0.0])]
            # A corner next to the door leaves little wall on one side: both count, but none may be missing.
            score = sum(sides) - 0.02 * abs(math.degrees(turn)) - abs(at) + SQUARE * square if min(sides) >= 2 else 0.0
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


TURNS = np.radians(np.arange(-24, 25) * 0.5)            # directions that a door may have, from the one it is thought to have


def axis(door: Door, points: np.ndarray, before: Optional[np.ndarray] = None, thought: float = 0.0) -> tuple:
    """(turn, votes): the turn (rad) from the door's yaw to the true one, from everything that is square to the wall, or None.

    An open door leaf hides the wall on its side. A line fitted through "the wall on both sides" then runs through the
    leaf and is up to 14 degrees off. But walls, posts, and leaves are parallel or square to each other: in the right
    direction the points pile up on few lines, whichever of them the LiDAR sees.

    The leaf itself may stand at 85 or 100 degrees. What of it lies outside the frame counts only a twentieth, or the door
    seemed to be turned with it in up to 27 of 100 views from 0.25 m in front of it (invented doors, 2026-12-24).

    votes: for each of TURNS. before: those of the views before, which count as well; one view alone leapt between the wall and
    the leaf by 5 degrees. thought: the turn to the direction on the map, which is right to a few degrees.
    """

    q = door.local(points)
    q = q[(np.abs(q[:, 0]) < 0.95) & (np.abs(q[:, 1]) < 1.0)]
    if len(q) < 12:
        return None, before
    bin_, cells = 0.02, 200
    q = q[np.unique(np.floor(q / bin_).astype(int), axis=0, return_index=True)[1]]      # near and far count the same
    turns = TURNS
    c, s = np.cos(turns)[:, None], np.sin(turns)[:, None]
    along, across = c * q[:, 0] + s * q[:, 1], -s * q[:, 0] + c * q[:, 1]
    frame, score = (q[:, 0] > -0.06) & (q[:, 0] < 0.26), np.zeros(len(turns))
    for values, weight in ((along, 1.0), (across[:, frame], 0.475), (across, 0.025)):
        row = np.repeat(np.arange(len(turns)), values.shape[1])
        for shift in (0.0, bin_ / 2):
            at = np.floor((values + shift) / bin_).astype(int).ravel() + cells // 2
            pile = np.bincount(row * cells + at, minlength=len(turns) * cells).reshape(len(turns), cells)
            score += weight * (np.maximum(pile - 3.0, 0.0) ** 2).sum(axis=1)
    votes = score if before is None else 0.8 * before + score
    score = votes * np.exp(-(turns - thought) ** 2 / (2 * math.radians(6.0) ** 2))
    best = int(np.argmax(score))
    if score[best] <= 0.0:
        return None, votes
    near = slice(max(0, best - 2), best + 3)
    weight = np.maximum(score[near] - 0.6 * score[best], 0.0)
    return float((turns[near] * weight).sum() / weight.sum()), votes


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
    found = [d for d in found if not is_the_hall(d, found, walls, half_cell, limits)]
    return [d for d in found if d.width < limits.wide or not any(askew_to(d, other, limits) for other in found if other is not d)]


def joins_two_rooms(door: Door, rooms: List[np.ndarray]) -> Optional[bool]:
    """Does this narrow place lead from one room into another, as they are drawn on the map (homemy_room_manager)? None: on one side there is none.

    Only for doors has the owner allowed less than 3 cm (2026-12-23). Between a pile of books and boxes, in the middle of a room, an arm had passed the
    books at 1 cm (home w6_6, whole software, 2026-12-30). Of 129 narrow places in 18 homes that others had designed, this tells all 81 doors, and one
    of the 48 gaps between furniture, 0.99 m wide, it takes for one. With every corner of the rooms drawn up to 30 cm off it knows 99 of 100 doors."""

    sides = [{k for k, room in enumerate(rooms) if _inside(room, door.world(along))} for along in (-0.45, 0.55)]
    return not sides[0] & sides[1] if all(sides) else None


def _inside(outline: np.ndarray, point: np.ndarray) -> bool:
    a, b = np.asarray(outline, dtype=float), np.roll(outline, -1, axis=0)
    crosses = (a[:, 1] > point[1]) != (b[:, 1] > point[1])
    a, b = a[crosses], b[crosses]
    return bool((point[0] < (b[:, 0] - a[:, 0]) * (point[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]).sum() % 2)


def in_a_wall(door: Door, walls: np.ndarray, floor: Optional[Floor]) -> bool:
    """The same from the map alone, where a room is not drawn. A wall is thin, and it goes on beside the door.

    One of these is enough, on either side, for furniture stands beside many a door: the post is at most 25 cm deep, and at least 30 cm of wall follow on
    it; or on 15 cm of that wall there is free floor in front of it and behind it. In the same 129 places it finds 73 of the 81 doors and takes 5 of the 48
    gaps between furniture for one. floor: None: nobody knows, then it is one."""

    if floor is None:
        return True
    q = door.local(walls)
    q = q[(np.abs(q[:, 0]) < 1.3) & (np.abs(q[:, 1]) < 1.6)]

    def piece(at: np.ndarray, there: float) -> Optional[tuple]:
        """(from, to) of what stands there without a gap."""

        at = np.sort(at)
        found = min(((run[0], run[-1]) for run in np.split(at, np.flatnonzero(np.diff(at) > 0.11) + 1) if len(run)),
                    key=lambda run: max(run[0] - there, there - run[1], 0.0), default=None)
        return found if found is not None and max(found[0] - there, there - found[1], 0.0) < 0.20 else None

    def is_free(across: float) -> np.ndarray:
        """Along this line through the wall, and at least 10 cm of it: a single free cell in a cupboard is none."""

        i = np.floor((door.world(along, np.full(len(along), across)).T - floor.origin) / floor.cell).astype(int)
        on, free = ((i >= 0) & (i < floor.free.shape)).all(axis=1), np.zeros(len(along), dtype=bool)
        free[on] = floor.free[i[on, 0], i[on, 1]]
        for run in np.split(np.arange(len(along)), np.flatnonzero(free[1:] != free[:-1]) + 1):
            if len(run) < 4 and run[0] > 0 and run[-1] < len(along) - 1:
                free[run] = False
        return free

    edge, along = door.width / 2, np.arange(-0.60, 0.601, 0.025)
    middle = np.abs(along - 0.05) < 0.14
    for side in (1, -1):
        p = q * (1.0, side)
        post = piece(p[(p[:, 1] > edge - 0.06) & (p[:, 1] < edge + 0.12), 0], 0.0)
        beside = piece(p[(np.abs(p[:, 0]) < 0.16) & (p[:, 1] > 0.0), 1], edge + 0.03)
        if post is not None and beside is not None and post[1] - post[0] <= 0.25 and beside[1] - edge >= 0.30:
            return True
        thin = 0
        for away in np.arange(edge + 0.06, edge + 1.0, 0.05):
            stands = np.abs(p[np.abs(p[:, 1] - away) < 0.6 * floor.cell, 0][:, None] - along).min(axis=0, initial=1.0) < 0.6 * floor.cell
            if not stands[middle].any():
                break                                   # here the wall ends
            free, there = is_free(side * away), np.flatnonzero(stands & middle)
            before, behind = np.flatnonzero(free[:there[0]]), np.flatnonzero(free[there[-1]:])
            thin = thin + 1 if len(before) and len(behind) and along[there[-1] + behind[0]] - along[before[-1]] <= 0.301 else 0
            if thin >= 3:
                return True
    return False


def askew_to(gap: Door, other: Door, limits: Limits) -> bool:
    """The next opening is so near and so far beside the axis of this one that nobody goes straight through both.

    Between a table and a cupboard was a gap of 0.96 m, and 0.8 m behind it a door of 0.68 m, 0.22 m further to the side. Straight
    out of the gap led beside the door, and the robot turned to and fro in front of it (calculated drives, 2026-12-24).
    """

    along, across = gap.local([(other.x, other.y)])[0]
    return abs(math.cos(gap.yaw - other.yaw)) > 0.9 and abs(along) < limits.before + 0.30 and abs(across) > 0.10


def is_the_hall(gap: Door, doors: List[Door], walls: np.ndarray, half_cell: float, limits: Limits) -> bool:
    """This wide gap is only a piece of a narrow hall: in front of another door square to it, or where the hall goes on just as narrow.

    With a line of its own there the robot turned to and fro in front of the doors beside it (5 of 35 calculated drives), turned
    while its arms were still in a door, and was led back to the middle beside shoes that the L2 sees no more from close by. The
    planner knows them all the time, and goes past them (whole software, Zuhause 3, 2026-12-25).
    Between two doors at its sides that hall is just as narrow on both sides of the gap, 0.6 to 0.9 m away. The robot stood there and had
    to turn round. "Between the posts" it did so in a curve, and that led to the wall (calculated drive, 2026-12-25).
    """

    if gap.width < limits.wide:
        return False
    if any(abs(math.cos(gap.yaw - d.yaw)) < 0.5 and math.dist((gap.x, gap.y), (d.x, d.y)) < limits.before + 0.30 for d in doors if d is not gap):
        return True
    ways = []
    for way in (1.0, -1.0):
        on = [opening(replace(gap, x=float(x), y=float(y)), walls, half_cell) for x, y in (gap.world(way * a) for a in (0.30, 0.45, 0.60, 0.75, 0.90))]
        ways.append([e is not None and e[1] - e[0] < gap.width + 0.06 for e in on])
    return any(all(narrow) for narrow in ways) or all(any(narrow[2:]) for narrow in ways)


def measure(door: Door, scan: np.ndarray, limits: Limits = Limits(), yaw: Optional[float] = None, straight: bool = False) -> Optional[Door]:
    """The same door as the LiDAR sees it now, or None if that is not believable.

    yaw: its direction, if that is known. straight: the robot is right in front of it, where no edge is hidden: then it may be
    wider than on the map. One that was 0.14 m wider was never believed, and the robot waited in front of it until the mission
    gave up (simulation, 2026-12-24). The same from within, though its own struts may hide a post there: it is in it, however wide it
    is, and as soon as it rolls it sees the post. 25 cm deep a door of 0.68 m looked up to 0.78 m wide, and the robot stood in it until
    the mission gave up (whole software, 2026-12-26).
    """

    points = scan[np.hypot(scan[:, 0] - door.x, scan[:, 1] - door.y) < 1.4]
    turn = axis(door, points)[0] if yaw is None else math.remainder(yaw - door.yaw, 2.0 * math.pi)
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
    wider = seen.width - door.width
    if (abs(across) > limits.max_shift or abs(along) > 0.25 or abs(turn) > limits.max_turn
            or not -limits.max_shift <= wider <= (limits.max_wider if straight else limits.max_shift)):
        return None
    return replace(seen, measured=True)


def sides(door: Door, scan: np.ndarray) -> dict:
    """{(piece of 10 cm along the lane, side): across} for every surface beside the lane that runs along it.

    Those are the posts and above all an open door leaf. A wall that ends at the opening is no such surface.
    """

    q, found = door.local(scan), {}
    q = q[(np.abs(q[:, 0]) < 0.90) & (np.abs(q[:, 1]) > 0.20) & (np.abs(q[:, 1]) < 0.60)]
    pieces = {}
    for key, across in sorted(zip(zip(np.floor(q[:, 0] / 0.1).astype(int).tolist(), np.sign(q[:, 1]).astype(int).tolist()), np.abs(q[:, 1]).tolist())):
        pieces.setdefault(key, []).append(across)
    for (k, side), near in pieces.items():              # plain numbers: for a few points each numpy takes ten times as long
        if len(near) > 3:
            near = [across for across in near if across < near[2] + 0.03]
            middle = sum(near) / len(near)
            if len(near) > 3 and sum((across - middle) ** 2 for across in near) / len(near) < 0.009 ** 2:
                found[k, side] = side * (near[(len(near) - 1) // 2] + near[len(near) // 2]) / 2.0
    return found


def calm(door: Door, scan: np.ndarray, picture: dict) -> np.ndarray:
    """The scan, and every point of a surface along the way (sides) there where that surface was seen on average.

    One view alone is noisy by 6 mm, and the nearest of its points decides: a door with 6 mm of room on the best line was open in
    one answer and blocked in the next. What stands out by 2 cm or more stays where it is.
    """

    q = door.local(scan)
    for side in (1, -1):
        there = sorted(k for k, s in picture if s == side)
        if not there:
            continue
        at, seen = (np.array(there) + 0.5) * 0.1, np.array([picture[k, side] for k in there])
        slope = np.zeros(len(there))
        for i in range(len(there)):                     # of the surface itself, not of the step from one to the next
            by = [(seen[j] - seen[i]) / (at[j] - at[i]) for j in (i - 1, i + 1) if 0 <= j < len(there)
                  and abs(at[j] - at[i]) < 0.15 and abs(seen[j] - seen[i]) < 0.025]
            slope[i] = np.mean(by) if by else 0.0
        piece = np.abs(q[:, :1] - at).argmin(axis=1)
        surface = seen[piece] + slope[piece] * (q[:, 0] - at[piece])
        on = (np.abs(q[:, 0] - at[piece]) < 0.055) & (np.abs(q[:, 1] - surface) < 0.02)
        q[on, 1] = surface[on]
    return door.world(q[:, 0], q[:, 1]).T


def follow(before: Door, picture: dict, scan: np.ndarray, limits: Limits = Limits(), robot=None) -> Optional[Door]:
    """The same door from beside or behind its posts, where blind sectors hide them: the leaf tells how far the robot is off.

    While the casters roll over the threshold, the wheels slip, and the position does not notice how the robot turns: by up to
    5 degrees within 3 s (simulation, 2026-12-23), and by 14 when it came to the edge as askew as that. Then the door was never
    found again, and the robot drove on 15 degrees beside its line (2026-12-24). So with ``robot``, (x, y) of the axle, it also
    looks for the door where it would be if the robot had turned on the spot by up to 25 degrees.
    """

    if sum(1 for k, _ in picture) >= 5:
        found = compared(before, picture, scan, limits)
        if found is None and robot is not None:
            tried = [compared(turned_about(before, robot, math.radians(turn)), picture, scan, limits) for turn in (8.0, -8.0, 17.0, -17.0)]
            found = max((f for f in tried if f is not None), key=lambda f: f[1], default=None)
        if found is not None:
            return found[0]
    now = sides(before, scan)
    if sum(1 for key in now if key in picture) >= 5 and np.ptp([k for k, side in now if (k, side) in picture]) > 3:
        return None                                     # it sees enough of them, but they do not fit together
    turn, _ = axis(before, scan[np.hypot(scan[:, 0] - before.x, scan[:, 1] - before.y) < 1.4])
    if turn is None:
        return None
    turned = replace(before, yaw=before.yaw + turn)
    now = sides(turned, scan)
    moved = [now[key] - picture[key] for key in now if key in picture and abs(now[key] - picture[key]) < 0.06]
    if len(moved) < 3 or np.ptp(np.percentile(moved, (25, 75))) > 0.015:
        return None
    x, y = turned.world(0.0, float(np.median(moved)))
    return replace(turned, x=float(x), y=float(y))


def turned_about(door: Door, at, turn: float) -> Door:
    """The door where it seems to be when the robot at ``at`` has turned by -turn without noticing."""

    c, s, x, y = math.cos(turn), math.sin(turn), door.x - at[0], door.y - at[1]
    return replace(door, x=float(at[0] + c * x - s * y), y=float(at[1] + s * x + c * y), yaw=door.yaw + turn)


def compared(before: Door, picture: dict, scan: np.ndarray, limits: Limits) -> Optional[tuple]:
    """(door, how many pieces fit): where posts and leaf stand to each other as they did before, at whatever angle the leaf stands."""

    aside, slope, turned, fits = 0.0, 0.0, before, 0
    for _ in range(2):                                  # again from nearly right: then every piece is seen as it was before
        now = sides(turned, scan)
        moved = np.array([((k + 0.5) * 0.1, now[k, side] - picture[k, side]) for k, side in now if (k, side) in picture]).reshape(-1, 2)
        fitted = line_through(moved, math.tan(limits.max_turn)) if len(moved) >= 5 and np.ptp(moved[:, 0]) > 0.35 else None
        if fitted is None:
            return None
        aside, slope, fits = aside + fitted[0], math.tan(math.atan(slope) + math.atan(fitted[1])), fitted[2]
        turned = replace(before, yaw=before.yaw + math.atan(slope))
        turned = replace(turned, **dict(zip("xy", map(float, before.world(0.0, aside)))))
    return (turned, fits) if abs(aside) < 0.10 else None


def line_through(points: np.ndarray, steepest: float) -> Optional[tuple]:
    """(value at 0, slope, how many) of the line on which most of the points (x, value) lie, or None if they lie on no line."""

    first, second = np.triu_indices(len(points), 1)
    far = np.abs(points[second, 0] - points[first, 0]) > 0.25
    first, second = first[far], second[far]
    if not len(first):
        return None
    slope = (points[second, 1] - points[first, 1]) / (points[second, 0] - points[first, 0])
    off = np.abs(points[None, :, 1] - points[first, 1][:, None] - slope[:, None] * (points[None, :, 0] - points[first, 0][:, None]))
    score = np.where(np.abs(slope) < steepest, np.maximum(1.0 - off / 0.010, 0.0).sum(axis=1), -1.0)
    on = off[int(np.argmax(score))] < 0.010
    if score.max() < 2.0 or on.sum() < max(4, 0.6 * len(points)) or np.ptp(points[on, 0]) < 0.30:
        return None
    slope, at = np.polyfit(points[on, 0], points[on, 1], 1)
    return float(at), float(slope), int(on.sum())


def back_of_the_wall(door: Door, scan: np.ndarray) -> Optional[float]:
    """How far behind its front the back of the wall lies, m, as the LiDAR sees it once the robot is through the door."""

    q = door.local(scan)
    q = q[(np.abs(q[:, 1]) > 0.42) & (np.abs(q[:, 1]) < 1.2) & (np.abs(q[:, 0] - 0.20) < 0.30)]
    if len(q) < 8:
        return None
    pile = np.bincount(np.floor((q[:, 0] + 0.10) / 0.02).astype(int), minlength=31).astype(float)
    pile[1:-1] += 0.5 * pile[:-2] + 0.5 * pile[2:]
    found = (int(np.argmax(pile)) + 0.5) * 0.02 - 0.10
    near = q[np.abs(q[:, 0] - found) < 0.025]
    # A face across the way, and not a wall that runs along it: of that the points nearest to the robot are most, they went
    # along with it, and the whole door seemed to move by 15 cm (simulation, 2026-12-24).
    wide = max((float(np.ptp(side)) for side in (near[near[:, 1] > 0.0, 1], near[near[:, 1] < 0.0, 1]) if len(side)), default=0.0)
    return float(np.median(near[:, 0])) if len(near) >= 8 and wide > 0.08 else None


def slipped(then: np.ndarray, now: np.ndarray) -> Optional[float]:
    """So much further along the door everything seems to stand now than then, m. Two scans, both in the frame of the door. None: they do not tell.

    Wheels that slip carry the position on, and with it all that the robot sees. The posts and the leaf only tell how it stands across the
    door; for the way along it the back of the wall had to be in sight. Where furniture hid that, the robot believed itself 5 cm further than
    it was after a threshold, took the handle for so much nearer, and went back up to seven times (whole software, 2026-12-25). Against the
    truth of the simulation this is 3 mm off as a rule and 8 mm at most (70 views), and it takes 10 ms.
    """

    then, now = then[np.hypot(then[:, 0], then[:, 1]) < 3.0], now[np.hypot(now[:, 0], now[:, 1]) < 2.5]
    if min(len(then), len(now)) < 50:
        return None
    around, now = cKDTree(then), now[::max(1, len(now) // 500)]
    beside = lambda by: float(np.minimum(around.query(now - (by, 0.0), distance_upper_bound=0.03)[0], 0.03).mean())    # noqa: E731
    coarse = np.arange(-0.12, 0.1201, 0.01)
    away = np.array([beside(by) for by in coarse])
    best = int(away.argmin())
    if not 3 <= best < len(coarse) - 3 or min(away[best - 3], away[best + 3]) - away[best] < 0.0015:
        return None                                     # further than that, or only walls that run along the way
    fine = coarse[best] + np.arange(-0.008, 0.0081, 0.002)
    return float(fine[int(np.argmin([beside(by) for by in fine]))])


def depth_of_the_frame(door: Door, scan: np.ndarray) -> Optional[float]:
    """How far behind the front of the wall the shorter of the two posts ends, m, seen from in front of the door.

    An open leaf goes on from its post, so only the other side tells it. None: not seen well enough.
    """

    q, ends = door.local(scan), []
    for side in (1.0, -1.0):
        beside = np.sort(q[(np.abs(side * q[:, 1] - door.width / 2) < 0.035) & (q[:, 0] > -0.03) & (q[:, 0] < 0.60), 0])
        if len(beside) < 4 or beside[0] > 0.05:
            continue
        gaps = np.flatnonzero(np.diff(beside) > 0.04)
        ends.append(float(beside[gaps[0]] if len(gaps) else beside[-1]))
    return min(ends) if ends and 0.03 < min(ends) < 0.40 else None


def clearance(points: np.ndarray, obstacles: np.ndarray) -> float:
    if len(obstacles) == 0:
        return math.inf
    return float(np.sqrt(((points[:, None, :] - obstacles[None, :, :]) ** 2).sum(-1).min()))


def seen_by_the_l2_alone(points: np.ndarray, known: np.ndarray, near: float = 0.08, cell: float = 0.03) -> np.ndarray:
    """What stands above or below the plane of the small LiDAR, such as a drawer or a table top, one point per cell.

    Walls, door posts, and leaves are in ``known`` (scan and map) more exactly than the L2 measures them: its points
    within 8 cm of them are left out, or its noise would make a narrow door look tighter than it is.

    That point is the middle of those that lie in the cell. The middle of the cell itself lay up to 19 mm further out than the edge of a clothes
    horse, which the L2 knows to 3 mm, so of 4 cm beside each arm 3 were left, and no way led past it (home w5_4, whole software, 2026-12-30).
    """

    if len(points) == 0:
        return np.empty((0, 2))
    _, which, many = np.unique(np.floor(points[:, :2] / cell).astype(int), axis=0, return_inverse=True, return_counts=True)
    points = np.stack([np.bincount(which.ravel(), points[:, k]) / many for k in (0, 1)], axis=1)
    if len(known) == 0:
        return points
    far = [np.sqrt(((part[:, None, :] - known[None, :, :]) ** 2).sum(-1).min(axis=1)) > near for part in np.array_split(points, len(points) // 500 + 1)]
    return points[np.concatenate(far)]


def out_of_view(eye, seen: np.ndarray, walls: np.ndarray, far: float = 3.5) -> np.ndarray:
    """The walls of the map where the small LiDAR (eye) cannot look from here: something stands in front of them, or no beam came back.

    An open leaf hid the wall behind it. What nobody sees counted as free, and the way for the true outline led round the leaf and through that
    wall. In front of a kitchen door the robot turned to and fro for that until the order ended (calculated drive, home 49, 2026-12-29). Where the
    LiDAR does look it knows better than the map, by a few centimetres, and so it does for what is 15 cm beside that.
    """

    walls = walls[np.hypot(walls[:, 0] - eye[0], walls[:, 1] - eye[1]) < far]
    if len(walls) == 0 or len(seen) == 0:
        return walls
    direction = lambda p: np.floor(np.degrees(np.arctan2(p[:, 1] - eye[1], p[:, 0] - eye[0]))).astype(int) % 360           # noqa: E731
    away = lambda p: np.hypot(p[:, 0] - eye[0], p[:, 1] - eye[1])                                                          # noqa: E731
    ranges = np.full(360, -1.0)                         # the furthest that is seen there, -1: nothing
    np.maximum.at(ranges, direction(seen), away(seen))
    furthest = np.maximum.reduce([np.roll(ranges, k) for k in (-1, 0, 1)])
    return apart_from(walls[away(walls) > furthest[direction(walls)] + 0.10], seen, 0.15)


def apart_from(points: np.ndarray, others: np.ndarray, far: float) -> np.ndarray:
    """Those of the points that are further away than that from all of the others."""

    if len(points) == 0 or len(others) == 0:
        return points
    return points[np.sqrt(((points[:, None, :] - others[None, :, :]) ** 2).sum(-1).min(axis=1)) > far]


def join(path: np.ndarray, to: np.ndarray, yaw: float, obstacles: np.ndarray, limits: Limits, turn_free: bool,
         heading: Optional[float] = None, past_a_handle: bool = False) -> Optional[tuple]:
    """(cost, path) that leaves the given path where ``to`` needs the least turning, and arrives there in direction yaw.

    Not at the nearest point: there the robot can already have passed ``to`` and would have to turn back.
    turn_free: the path starts where the robot stands, so its first direction costs nothing. heading: but if the robot looks there
    now, the turn into it counts like every other. Without that a way straight across to the lane seemed as good as one at a slant.
    They took turns, and in front of a door the robot turned to and fro, 340 degrees in 36 s (whole software, 2026-12-25).
    past_a_handle: the L2 stops the robot 2 cm beside one, so no way that leaves an arm less than 3 cm.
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
    if heading is not None:
        first = np.r_[wayward[0], np.full(len(path) - 1, math.atan2(*(path[min(4, len(path) - 1)] - path[0])[::-1]))]
        leaving += np.abs(np.angle(np.exp(1j * (first - heading))))
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))] if len(path) > 1 else np.zeros(1)
    cost = turning + leaving + 0.5 * (run + length)
    keep, tried = limits.half_width + limits.margin, {}
    for room in (keep + limits.slack + 0.05, keep + limits.slack, keep, limits.half_width)[:3 if past_a_handle else 4]:     # better longer than tight
        for i in np.argsort(cost)[:: max(1, len(cost) // 12)][:12]:
            if i not in tried:                          # once for all four, and only what is near enough to matter
                line = resample([path[i], to], limits.step) if length[i] > limits.step else to[None]
                near = obstacles[np.all((obstacles > line.min(axis=0) - 0.6) & (obstacles < line.max(axis=0) + 0.6), axis=1)]
                free = clearance(line, near)
                if i == 0 and turn_free and free < keep + limits.slack + 0.05 and clearance(line[:6], near) > clearance(line[:1], near) - 0.01:
                    free = clearance(line[6:], near) if len(line) > 6 else free     # it stands close to something, and goes away from it
                tried[i] = line, free
            line, free = tried[i]
            if free > room:
                return float(cost[i]) + 6.0 * (keep + limits.slack + 0.05 - room), np.vstack([path[:i + 1], line])
    return None


def crossing(path: np.ndarray, door: Door, start: int = 0) -> Optional[int]:
    """Index of the last point before the path goes through this door."""

    q = door.local(path)
    through = (q[:-1, 0] < 0.0) & (q[1:, 0] >= 0.0) & (np.abs(q[:-1, 1]) < door.width / 2)
    at = np.flatnonzero(through[start:])
    return start + int(at[0]) if len(at) else None


@dataclass
class Jut:
    """What stands out towards the way above or below the plane of the small LiDAR: above all a door handle."""

    tip: float                          # so near it comes to the axis of the door, m
    begin: float                        # so far from the wall it begins, and ends
    end: float
    views: int = 1
    spans: tuple = field(default=(), compare=False, repr=False)         # begin and end in the last views

    def seen_again(self, new: "Jut", sure: int) -> "Jut":
        """What one view misses of a handle, another one shows: the outermost counts.

        It begins and ends where most of the last views say so. One view in which the leaf seemed to belong to it had moved a mean
        9 cm towards the wall. The robot evaded too early, with its arms still in the frame, and came within 1 mm of a post
        (calculated drive, 2026-12-24).
        """

        spans = ((self.spans or ((self.begin, self.end),) * 2) + ((new.begin, new.end),))[-7:]
        begin, end = (sorted(span[i] for span in spans) for i in (0, 1))
        middle = lambda values: (values[(len(values) - 1) // 2] + values[len(values) // 2]) / 2.0                           # noqa: E731
        return Jut(outermost(self.tip, new.tip), middle(begin), middle(end), min(6, max(self.views + 1, sure)), spans)


def juts(door: Door, points: np.ndarray, limits: Limits, scan: np.ndarray = np.empty((0, 2)), wide: bool = False, deep: float = 0.10) -> dict:
    """{(behind the wall 1 or in front of it -1, left 1 or right -1): Jut} from what only the L2 sees.

    scan: a leaf that does not stand open quite far enough comes towards the way itself, and its handle with it. How far
    something stands out counts from there; at 85 degrees a handle was taken for an obstacle (simulation, 2026-12-24).
    wide: the handles of leaves that stand further open than that. Straight on nothing meets them, but a turn towards the leaf does.
    deep: so far behind its front the wall ends. What stands out nearer than 15 cm to either face is the wall itself: its far edge counted as
    a handle 5 cm behind it, and on the way back that led the robot into a post, for good (whole software, GitHub, 2026-12-26).
    """

    q, found, surface, past = door.local(points), {}, door.local(scan), limits.half_width + limits.past
    for direction in (-1, 1):
        for side in (1, -1):
            away, tip = direction * q[:, 0], side * q[:, 1]
            those = (away > 0.15 + (deep if direction > 0 else 0.0)) & (away < limits.furthest) & (tip > (past if wide else 0.10)) & (tip < (limits.aside if wide else past))
            if not those.any():
                continue
            behind = surface[(np.abs(direction * surface[:, 0] - np.median(away[those])) < 0.12) & (side * surface[:, 1] > 0.10), 1] * side
            leaf, face = (float(np.median(np.sort(behind)[:10])), float(np.median(behind))) if len(behind) >= 4 else (math.inf, math.inf)
            # From close by the L2 sees a dozen points of a handle, and one alone is noise: it stood out 2.5 cm further than all others,
            # and the robot went back in front of a handle that it would have passed (whole software, 2026-12-25).
            nearest = float(np.sort(tip[those])[int(those.sum() >= 8)])
            # Behind a surface less than 0.22 m from the axis the robot does not fit anyway: that is a wall seen from beside the door.
            if wide and nearest + 0.025 < leaf < nearest + 0.09 or not wide and leaf > 0.22 and nearest > min(limits.half_width, leaf) - limits.deepest:
                # From above most of its points lie somewhere on a handle and few at its tip. It seemed up to 2.5 cm shorter than it is, in one of three
                # doors, and the line past it was too close for the L2, which held the robot there (long drive "motor", GitHub, 2027-01-01).
                found[direction, side] = Jut(min(nearest, face - limits.handle), float(away[those].min()), float(away[those].max()))
    return found


def off_the_leaf(door: Door, points: np.ndarray, scan: np.ndarray, picture: Optional[dict] = None) -> np.ndarray:
    """The points without those of a leaf that the small LiDAR sees as well: what stands out does so by more than 2.5 cm.

    picture: from ``sides``. From between the posts the LiDAR looks along the leaf and hardly hits it. There the leaf is where it
    was seen from in front of the door.
    """

    q, seen = door.local(points), door.local(scan)
    seen = seen[(np.abs(seen[:, 0]) < 1.1) & (np.abs(seen[:, 1]) > 0.20) & (np.abs(seen[:, 1]) < 0.55)]
    if not len(q) or not len(seen) and not picture:
        return points
    leaf = np.full(len(q), math.inf)                    # how far each point stands out of it towards the way
    for side in (1, -1):
        pieces = sorted((k, abs(across)) for (k, s), across in (picture or {}).items() if s == side)
        if pieces:
            those = (side * q[:, 1] > 0.0) & np.isin(np.floor(q[:, 0] / 0.1).astype(int), [k for k, _ in pieces])
            leaf[those] = np.interp(q[those, 0], [0.1 * k + 0.05 for k, _ in pieces], [across for _, across in pieces]) - np.abs(q[those, 1])
    beside = (np.abs(q[:, None, 0] - seen[None, :, 0]) < 0.04) & (q[:, None, 1] * seen[None, :, 1] > 0.0)
    inwards = np.where(beside, np.abs(seen[None, :, 1]) - np.abs(q[:, None, 1]), np.nan)
    there = beside.sum(axis=1) >= 2
    leaf[there] = np.nanmedian(inwards[there], axis=1)
    return points[leaf > 0.025]


def leaf_behind(door: Door, key: tuple, jut: Jut, scan: np.ndarray) -> bool:
    """The small LiDAR sees the leaf from which the jut stands out where it was: 2.5 to 9 cm behind the tip."""

    q = door.local(scan) * key
    return np.count_nonzero((q[:, 0] > jut.begin - 0.05) & (q[:, 0] < jut.end + 0.05) & (q[:, 1] > jut.tip + 0.025) & (q[:, 1] < jut.tip + 0.09)) >= 3


EYE = 0.0694             # m ahead of the axle: there the small LiDAR is (geometry.yaml)
LEAF_THICK = 0.04        # m
HANGS = 0.18             # m from the hinge of a leaf to the nearest wall of the map: the leaf, half a cell, and what the localization is off
LEAF_LONGER = 0.06       # m: so much longer than the way beside it is wide is a leaf
WHOLE = 0.11             # m: a jut shorter than that is only a piece of a handle. They are 11 to 14 cm long


def where_a_leaf_ends(end: float, longest: float, along: np.ndarray, across: np.ndarray, bent: float, off: float, eye: np.ndarray) -> float:
    """The free end of a leaf that the small LiDAR (eye) sees up to ``end``, m behind the wall. Its line is off + bent * along.

    It is where the beams begin to pass it. One of the robot's own struts can hide the end, and then the leaf seemed 6 cm shorter than it is.
    So the handle was supposed 8 cm too near to the wall, and the robot turned on the spot right beside the real one, 3 mm from it (whole
    software, 2026-12-28). With no beam past it the leaf is as long as leaves are.
    """

    near, behind = off + bent * eye[0] - eye[1], across - off - bent * along                # m to its line: from the LiDAR, and from there on
    if near <= 0.0:                                     # it looks at the back of the leaf
        return end
    beyond = behind > 0.05
    past = np.sort(eye[0] + near / (near + behind[beyond]) * (along[beyond] - eye[0]))
    past = past[past > end - 0.02]
    return max(end, min(longest, float(past[2]) if len(past) > 2 else longest))             # one alone may be a point in the air


def on_a_wall(door: Door, side: int, walls: np.ndarray) -> bool:
    """Is there a wall of the map where a leaf of this door would hang on that side? Without a map nobody knows.

    A laundry basket stood in a hall, new since the map was made. The gap beside it was measured like a door, its side passed for a leaf half open,
    and the handle supposed on it closed the gap (home w3_4, whole software, 2026-12-30). A door hangs on a wall, and walls are on the map."""

    return len(walls) == 0 or any(np.hypot(*(walls - door.world(along, side * door.width / 2)).T).min() < HANGS for along in (0.0, 0.12))


def where_handles_are(door: Door, scan: np.ndarray, limits: Limits, known: dict, eye, walls: np.ndarray = np.empty((0, 2))) -> np.ndarray:
    """The places of the handles on the open leaves beside the way that the small LiDAR sees, as points in the frame of the path.

    Near its free end every leaf has one. The L2 cannot show it while an arm of the robot is beside it: its filter leaves out what is within
    5 cm of an arm. known: the juts that it has shown. There nothing is supposed, unless one is only a part of the handle, too short or
    standing out too little. A wall goes on where a leaf ends. eye: where the small LiDAR is.

    Or it goes on through the opening, in the scan or on the map (walls), for a leaf begins there. The wall of a hall ended at the door of the next room, 0.8 m in front of a narrow
    place, and passed for a leaf. So a handle was supposed on it, and a gap of 71 cm beside a laundry basket was closed for good (home w3_4, whole
    software, five times in two rounds of the counter-check, 2026-12-30).
    """

    found, q, eye = [np.empty((0, 2))], door.local(scan), door.local([eye])[0]
    on_map = door.local(walls[np.hypot(walls[:, 0] - door.x, walls[:, 1] - door.y) < 1.2])
    for direction in (-1, 1):
        for side in (-1, 1):
            along, across = (q * (direction, side)).T
            leaf = (along > 0.05) & (along < limits.furthest + 0.30) & (across > 0.22) & (across < 0.50)
            for within in (0.05, 0.02):                                     # leaves the frame out, and whatever stands beside the leaf
                if np.count_nonzero(leaf) < 12 or not on_a_wall(door, side, walls):
                    break
                bent, off = np.polyfit(along[leaf], across[leaf], 1)
                leaf &= np.abs(across - off - bent * along) < within
            else:
                there = np.sort(along[leaf])
                gaps = np.flatnonzero(np.diff(there) > 0.15) if len(there) else np.zeros(1, dtype=int)
                end = there[gaps[0] if len(gaps) else -1] if len(there) else 0.0
                if end > 0.50:                          # in front of the opening it begins at the wall, behind it where the post ends
                    longest = (there[0] if direction > 0 else 0.0) + door.width + LEAF_LONGER
                    end = where_a_leaf_ends(end, longest, along, across, bent, off, eye * (direction, side))
                # In pieces of 5 cm, of 11 on the other side of the opening and 9 on its own. The map draws a wall up to 5 cm off, and the
                # localization is off by as much. There it has to be drawn on both sides.
                line = lambda a, b, far: np.unique(np.floor(a[np.abs(b - off - bent * a) < far] / 0.05)) + 0.5          # noqa: E731
                seen, drawn = line(along, across, 0.02), line(*(on_map * (direction, side)).T, 0.09)
                beyond = [np.count_nonzero((at > -12) & (at < -1)) for at in (seen, drawn)]
                if beyond[0] >= 6 or beyond[1] >= 6 and np.count_nonzero((drawn > 1) & (drawn < 10)) >= 5:
                    continue
                at, jut = np.arange(end - 0.20, end - 0.02, 0.005), known.get((direction, side))
                shown = jut is not None and jut.end - jut.begin > WHOLE and jut.tip < off + bent * (end - 0.11) - limits.handle + 0.01
                # It hangs at the post. The side of that basket stood 12 cm further in than the shelf behind it, and passed for a leaf as well.
                hangs = abs(off - door.width / 2) < 0.07
                if len(there) and there[0] < 0.30 and 0.50 < end < limits.furthest and abs(bent) < 0.20 and hangs and not shown:
                    found.append(door.world(direction * at, side * (off + bent * at - limits.handle - 0.005)).T)
    return np.vstack(found)


def handles_on_slanted_leaves(door: Door, scan: np.ndarray, limits: Limits, eye, walls: np.ndarray = np.empty((0, 2))) -> np.ndarray:
    """Where the handles are on its leaves that stand half open, however far, as points in the frame of the path.

    ``where_handles_are`` knows only leaves that stand wide open beside the way. Beside one that was open by 60 degrees the robot turned on the spot
    until its arm touched the handle. The L2 had shown the leaf there and not the handle, 2 cm thin (home of an independent agent, whole
    software, 2026-12-29). eye: where the small LiDAR is. A leaf ends freely, and beams pass its end. walls: of the map. The wall of a hall behind
    the door goes on or is on the map: with handles supposed on both of its walls a hall of 74 cm was closed (whole software, 2026-12-29).
    """

    all_, found, eye = door.local(scan), [np.empty((0, 2))], door.local([eye])[0]
    q = all_[(np.abs(all_[:, 0]) < door.width + 0.5) & (np.abs(all_[:, 1]) < 1.5 * door.width + 0.3)]
    turns = np.radians(np.arange(0.0, 360.0, 3.0))
    turns = turns[np.abs(np.sin(turns)) < math.cos(math.radians(14.0))]         # closed, or flat on the wall, it is no leaf in the way
    ways = np.stack([np.cos(turns), np.sin(turns)])
    for side in (-1, 1):
        best = None
        if not on_a_wall(door, side, walls):
            continue
        for begin in np.arange(-0.10, 0.36, 0.05):      # along the depth of the frame: there the hinges are
            to = q - (begin, side * door.width / 2)
            far, off = to @ ways, to @ np.stack([-ways[1], ways[0]])
            on = (np.abs(off) < 0.03) & (far > 0.05) & (far < door.width + 0.10)
            bins = np.floor(far / 0.05).astype(int)
            for k in np.flatnonzero(on.sum(axis=0) >= 12):
                there = np.unique(bins[on[:, k], k])
                gaps = np.flatnonzero(np.diff(there) > 2)
                there = there[:gaps[0] + 1] if len(gaps) else there
                long = 0.05 * (there[-1] + 1)
                if there[0] <= 3 and long > 0.55 and len(there) > 0.7 * (there[-1] + 1 - there[0]) and (best is None or long * len(there) > best[0]):
                    best = long * len(there), begin, k, long
        if best is None:
            continue
        _, begin, k, long = best
        to = q - (begin, side * door.width / 2)
        far, off = to @ ways[:, k], to @ np.array([-ways[1, k], ways[0, k]])
        on = (np.abs(off) < 0.03) & (far > 0.05) & (far < long)
        bent, off0 = np.polyfit(far[on], off[on], 1)
        end, across = float(far[on].max()), np.array([-ways[1, k], ways[0, k]])
        # Beams that come from the LiDAR and pass the line of the leaf just beyond its end. A wall goes on there.
        hinge, beyond = np.array([begin, side * door.width / 2]), 0
        if np.count_nonzero((np.abs((all_ - hinge) @ across - off0 - bent * ((all_ - hinge) @ ways[:, k])) < 0.03)
                            & (np.abs((all_ - hinge) @ ways[:, k] - end - 0.09) < 0.07)) >= 3:
            continue
        near, behind = (float((eye - hinge) @ across) - off0 - bent * float((eye - hinge) @ ways[:, k]),
                        (all_ - hinge) @ across - off0 - bent * ((all_ - hinge) @ ways[:, k]))
        there = behind * near < 0.0
        if there.any():
            part = near / (near - behind[there])
            crossed = (eye - hinge) @ ways[:, k] + part * ((all_[there] - eye) @ ways[:, k])
            beyond = np.count_nonzero((crossed > end) & (crossed < end + 0.12))
        if beyond < 3:
            continue
        known = door.local(walls)
        known = known[np.hypot(*(known - hinge).T) < door.width + 0.3]
        if len(known) and np.mean(np.hypot(*(q[on][:, None] - known[None]).transpose(2, 0, 1)).min(axis=1) < 0.08) > 0.5:
            continue
        at = np.arange(end - 0.20, end - 0.02, 0.01)
        middle = np.array([begin, side * door.width / 2]) + at[:, None] * ways[:, k] + (off0 + bent * at)[:, None] * across
        out, towards_it = limits.handle + 0.005, math.copysign(1.0, near)
        for over in (towards_it * out, -towards_it * (out + LEAF_THICK)):       # one on the face that it sees, one on the other
            found.append(door.world(*(middle + over * across).T).T)
    return np.vstack(found)


def is_the_surface(key: tuple, jut: Jut, picture: dict) -> bool:
    """It stands out by less than 2.5 cm of a surface that the small LiDAR has seen there: then it is that surface.

    Now and then the L2 shows a whole wall for a moment. A few points of a post stayed as a handle 1 cm in front of it, and to
    keep 2.8 cm away from that the robot went 2 cm beside the middle of a door in which it has 3 (simulation, 2026-12-24).
    """

    direction, side = key
    along = sorted((direction * jut.begin, direction * jut.end))
    there = [side * picture[k, side] for k in range(math.floor(along[0] / 0.1), math.floor(along[1] / 0.1) + 1) if (k, side) in picture]
    return bool(there) and jut.tip > min(there) - 0.025


def outermost(old: float, new: float) -> float:
    """Follows smaller values quickly and larger ones slowly."""

    return old + (0.6 if new < old else 0.1) * (new - old)


def jut_points(door: Door, out: dict, apart: float = 0.02, longer: float = 0.0) -> np.ndarray:
    """The juts as points in the frame of the path, so far apart, and each jut so much longer at both ends."""

    return np.array([door.world(direction * away, side * across) for (direction, side), jut in out.items()
                     for away in np.arange(jut.begin - longer, jut.end + longer + apart + 0.001, apart)
                     for across in (jut.tip, jut.tip + 0.03)]).reshape(-1, 2)


def not_reached(door: Door, out: dict, obstacles: np.ndarray, limits: Limits, depth: float) -> frozenset:
    """Those juts behind the door that the robot need not pass: before it comes to them there is room to turn on the spot.

    depth: of the posts. Shoes at the other wall of a hall, 0.93 m behind the door, counted as a handle, for a leaf may be that long. Straight
    on past them led into that wall. So there was no line, and the robot stood in front of an open door for three minutes (GitHub, 2026-12-25).
    That place lies on the way through the door, which keeps away from the leaf, and not on its axis. 1.10 m behind a door stood a desk. Past
    the handle, 0.80 m behind the door, there was no room to turn any more, and before it 3 cm were missing on the axis (calculated drive, home
    32, 2026-12-29).
    """

    behind = {key: jut for key, jut in out.items() if key[0] > 0}
    around = np.vstack([obstacles, jut_points(door, out)])
    way = Lane.through(door, around, limits, {key: jut for key, jut in out.items() if key[0] < 0}) or Lane(door)
    for along in np.arange(depth + limits.over_to, max((jut.begin for jut in behind.values()), default=0.0), 0.05):
        if clearance(way.point(along)[None], around) > limits.turning_radius + limits.margin:
            return frozenset(key for key, jut in behind.items() if jut.begin > along)
    return frozenset()


# m from the front of the wall: there the way past a handle ends in front of it and begins behind it; so long it is at most.
HELD_NEAR, ROLLS_ON = 0.03, 0.12        # m: so near to where it did not get round it does not begin to turn, and where its wheels spun
HOLDS_AFTER = 4                         # answers, a good second apart: so long it was told to turn, and did not
GENTLE = 0.065                          # m: with less room beside it, it comes back to its way only as fast as the motion gate lets it
STEERS_AT = 0.14                        # m: so far ahead the controller for doors looks (nav2.yaml, Through)
BENDS_FROM = 0.03                       # rad to the point there: a radius of 2 m and more, with which the governor of the L2 goes straight on
HARDLY = math.radians(3.5)              # with its casters at a threshold a path may ask for no more than that: 0.04 rad/s at 5 cm/s. With twice as much
                                        # they jammed. A curve of 15 degrees did that three times in a row, and the order ended there (home w6_3, 2026-12-30)
LETS_PASS = 0.035                       # m: with so much room the motion gate lets 97 scans of 100 pass (decision of 2026-12-29 on the steady scan)
ALL_ROUND = math.radians(100.0)          # turning by more than that to get out of somewhere forwards takes longer than going back
# Behind it the controller, which looks 0.14 m ahead, begins to turn about 7 cm earlier. When a threshold straightens the
# robot 0.24 m behind the front, the arms are just leaving the posts: then it must not be more than 1.5 cm beside the middle.
BEND_BEFORE, BEND_BEHIND, BEND_LONGEST = 0.05, 0.08, 0.60
ARMS_IN = -0.15                 # m along the way through a door: from there on the arms are between the posts, or soon will be
SHUT_FROM = 0.32                # m before a narrow place: from further away than that a way that does not lead through it can begin


def from_a_line(points: np.ndarray, line: tuple) -> np.ndarray:
    """m from each point to the line between these two ends."""

    a, along = np.asarray(line[0], dtype=float), np.subtract(line[1], line[0]).astype(float)
    part = np.clip((points - a) @ along / max(float(along @ along), 1e-9), 0.0, 1.0)
    return np.hypot(*(points - a - part[:, None] * along).T)


def crosses(robot, places: np.ndarray, line: tuple) -> np.ndarray:
    """Does the straight way from the robot to each of these places lead across that line?"""

    (ax, ay), (bx, by) = line
    side = lambda px, py, qx, qy, x, y: (qx - px) * (y - py) - (qy - py) * (x - px)                                         # noqa: E731
    x, y = places[:, 0], places[:, 1]
    return (side(ax, ay, bx, by, robot[0], robot[1]) * side(ax, ay, bx, by, x, y) < 0.0) & (
        side(robot[0], robot[1], x, y, ax, ay) * side(robot[0], robot[1], x, y, bx, by) < 0.0)
DEEPER = 0.12                   # m: posts that go further back than that are no usual ones, and then their depth counts


@dataclass(frozen=True)
class Lane:
    """The straight run through a door. Between the posts it is the axis of the door.

    In front of them and behind them it keeps away from an open leaf, as far as there is room on the other side: the
    leaf is long, and every centimetre by which the position drifts beside it counts. The bend is gentle (radius 4 m,
    at most 4 degrees), because the arms hang behind the axle and swing towards the leaf at first.

    Past a door handle a gentle bend comes too late. There the lane is two arcs between posts and handle: 7.5 cm to the
    side on 0.60 m (radius 1.2 m, 14 degrees). Turning away, the arms come 0.8 cm nearer to the leaf at first, and with
    the controller 1 cm beside the lane everything still stays 1.6 cm clear in a 0.68 m door.
    """

    door: Door
    before: float = 0.0                 # so far across it goes in front of the posts, m; > 0 to the left
    behind: float = 0.0
    bend_before: float = 0.0            # length of the arcs past a handle; 0: the gentle bend
    bend_behind: float = 0.0
    handle_from: float = 0.0            # a handle in front of the wall: from there ...
    handle_to: float = 0.0              # ... to there
    join: float = 0.0                   # and so far from the wall the robot must be on the lane; 0: no handle there
    leave: float = 0.0                  # a handle behind the wall: so far the robot must stay on the lane
    handle_behind: float = 0.0          # and there it begins; 0: none
    course: Optional[np.ndarray] = field(default=None, compare=False, repr=False)       # the roomiest line instead of arcs (door_line.py)
    apart: float = 0.0                  # so much more room than in a narrow door it needs beside posts and leaf

    @staticmethod
    def through(door: Door, obstacles: np.ndarray, limits: Limits, out: Optional[dict] = None, done: float = -math.inf) -> Optional["Lane"]:
        """None: what stands out beside the way (``out``, from ``juts``) leaves too little room.

        done: the arms have left the posts already, and what lies nearer to the wall than this is behind them. From inside a
        door is measured up to 2 cm too narrow, and then the robot stood behind the posts because it would not have fitted
        between them. Nor does a jut bar the way that the arms have passed (simulation, 2026-12-24).
        """

        q, room, bends = door.local(obstacles), [], []
        for direction, posts in ((-1, 0.15), (1, 0.25)):        # counted from the face of the wall; the posts are as deep as it
            beside = q[(direction * q[:, 0] > posts) & (direction * q[:, 0] < 0.90)]
            left, right = (np.sort(side * beside[side * beside[:, 1] > 0.0, 1]) for side in (1.0, -1.0))
            left, right = (min(float(s[2]), 0.60) if len(s) > 2 else 0.60 for s in (left, right))
            close = min(left, right) < limits.half_width + 0.10
            shift, bend = max(-0.05, min(0.05, (left - right) / 2)) if close else 0.0, 0.0
            handles = {side: jut for (where, side), jut in (out or {}).items() if where == direction and where * jut.end > done}
            if handles:
                # As far to the side as the handle asks for, and no nearer than 4 cm to what is there.
                past = limits.half_width + limits.past
                most = min([left - limits.half_width - 0.04, *(jut.tip - past for side, jut in handles.items() if side > 0)])
                least = max([limits.half_width + 0.04 - right, *(past - jut.tip for side, jut in handles.items() if side < 0)])
                shift = max(least, min(most, shift)) if least <= most else (least + most) / 2
                bend = min(BEND_LONGEST, max(0.35, min(jut.begin for jut in handles.values()) - (BEND_BEFORE if direction < 0 else BEND_BEHIND)))
                swing = 0.04 * abs(shift) / bend ** 2           # so far the arms swing towards the post at first
                if (any(jut.tip - side * shift < limits.half_width + limits.past_least for side, jut in handles.items())
                        or min(left - shift, right + shift) < limits.half_width + 0.015
                        or done == -math.inf and door.width / 2 < limits.half_width + limits.side_tight + swing):
                    return None
            room.append(shift)
            bends.append(bend)
        return Lane(door, *room, *bends).past(limits, out, done)

    def past(self, limits: Limits, out: Optional[dict], done: float = -math.inf) -> "Lane":
        """The same lane, and where along it the handles are."""

        lane = self
        if front := [jut for (where, _), jut in (out or {}).items() if where < 0]:
            end = max(jut.end for jut in front)
            lane = replace(lane, handle_from=min(jut.begin for jut in front), handle_to=end, join=end + limits.settle)
        if rear := [jut for (where, _), jut in (out or {}).items() if where > 0]:
            lane = replace(lane, handle_behind=min(jut.begin for jut in ([j for j in rear if j.end > done] or rear)),
                           leave=max(jut.end for jut in rear) + 0.30)       # the arms hang up to 0.14 m behind the axle
        return lane

    def room(self, obstacles: np.ndarray, limits: Limits, out: Optional[dict], begin: float, depth: float, end: float = 0.70, apart: float = 0.0) -> float:
        """The least room, m, that the real shape of the robot has on this line. A handle counts as 2.3 cm nearer than it is.

        depth: of the posts. Somewhere between them a threshold may turn the robot square to the door, and there it must fit as well,
        with 5 mm less, for most doors have none. end: so far behind the wall it counts. apart: see ``Lane``.
        """

        along = np.arange(max(begin, -0.60), max(end, self.leave), 0.025)
        if not len(along):
            return math.inf                             # it is through
        line = np.stack([along, self.across(along), np.arctan2(self.across(along + 0.02) - self.across(along - 0.02), 0.04)], axis=1)
        points, squared = self.door.local(obstacles), line[(along > limits.over_from) & (along < depth + limits.steers_from)] * (1.0, 1.0, 0.0)
        handles = room_along(line, self.door.local(jut_points(self.door, out)), limits.arms, limits.half_width) - limits.past_least + limits.side_tight if out else math.inf
        turned = room_along(squared, points, limits.arms, limits.half_width, limits.hands) + 0.005 if len(squared) else math.inf
        return min(handles, room_along(line, points, limits.arms, limits.half_width, limits.hands) - apart, turned - apart)

    @staticmethod
    def roomiest(door: Door, obstacles: np.ndarray, limits: Limits, out: Optional[dict], depth: float, robot=None, end: float = 0.70, apart: float = 0.0,
                 last: Optional["Lane"] = None, side: Optional[float] = None) -> Optional["Lane"]:
        """Through a measured door on the line with the most room, or None if the robot does not fit.

        depth: of the posts. robot: it is on its way through already, and the line begins where it is and as it looks.
        side: else so far across the robot is, from where it comes to the line.
        """

        begin = -max(limits.before, max((jut.end for (where, _), jut in (out or {}).items() if where < 0), default=0.0) + limits.settle + 0.10)
        start, lane = None, Lane(door).past(limits, out)
        if robot is not None:
            (begin, aside), turned = map(float, door.local([robot[:2]])[0]), math.remainder(robot[2] - door.yaw, 2.0 * math.pi)
            # In front of the door it can still turn on the spot, between the posts it cannot.
            start = (aside, turned if begin > -0.35 or abs(turned) <= STEEPEST * TURN else 0.0)
        end = max(end + 0.30, lane.leave + 0.15, begin + 0.20)
        course = roomiest(door.local(obstacles), door.local(jut_points(door, out or {})), limits.arms, limits.half_width, begin, end,
                          (limits.over_from, depth + limits.arms_behind, depth + limits.steers_from), start, limits.past_least - limits.side_tight, apart,
                          None if last is None else last.course, side, limits.hands)
        if course is None:
            return None
        aside = lambda to: float(np.interp(to, course[:, 0], course[:, 1]))            # noqa: E731
        return replace(lane, course=course, apart=apart, before=aside(-0.55) if begin < -0.40 else 0.0, behind=aside(lane.handle_behind + 0.09 if lane.handle_behind else 0.60))

    def steers_again(self, depth: float, limits: Limits) -> float:
        """So far along it the robot lets go of steering while its casters may be on a threshold.

        A searched line may begin to bend as soon as the arms have left the posts, where nothing else leads past a handle.
        """

        if self.course is None:
            return depth + limits.steers_from
        there = (self.course[:-1, 0] > depth + limits.arms_behind - 0.02) & (np.abs(np.diff(self.course[:, 2])) > 0.01)
        return min(depth + limits.steers_from, float(self.course[:-1, 0][there].min()) if there.any() else math.inf)

    def across(self, along) -> np.ndarray:
        along = np.asarray(along, dtype=float)
        if self.course is not None:
            return np.interp(along, self.course[:, 0], self.course[:, 1])
        # The arms, 4 to 14 cm behind the axle, are between the posts until 0.19 m behind the wall.
        found = np.zeros_like(along)
        for room, length, away, gentle, first in ((self.before, self.bend_before, -along, 0.25, BEND_BEFORE),
                                                  (self.behind, self.bend_behind, along, 0.10, BEND_BEHIND)):
            if length > 0.0:
                u = np.clip((away - first) / length, 0.0, 1.0)
                found = found + room * np.where(u < 0.5, 2.0 * u ** 2, 1.0 - 2.0 * (1.0 - u) ** 2)
                continue
            away = np.maximum(away - gentle, 0.0)
            bend = np.where(away < 0.28, away ** 2 / 8.0, 0.07 * (away - 0.14))
            found = found + math.copysign(1.0, room) * np.minimum(bend, abs(room))
        return found

    def slope(self, along: float) -> float:
        """Direction of the lane there, rad to the left of the door's axis."""

        a, b = self.across([along - 0.02, along + 0.02])
        return math.atan2(b - a, 0.04)

    def point(self, along: float) -> np.ndarray:
        return self.door.world(along, float(self.across(along)))

    def beside(self, points) -> np.ndarray:
        """Points as (along, across), across counted from the lane."""

        q = self.door.local(points)
        return np.stack([q[:, 0], q[:, 1] - self.across(q[:, 0])], axis=1)


def occupied(lane: Lane, obstacles: np.ndarray, limits: Limits, start: float = -0.30, end: float = 0.30) -> bool:
    """Something stands where the robot drives through this door. One point alone is noise."""

    if lane.course is not None:                         # worked out with these obstacles, and with the shape of the robot
        ahead = lane.course[(lane.course[:, 0] > max(start, lane.course[0, 0] + 0.04)) & (lane.course[:, 0] < end), 3]
        return bool(len(ahead) and ahead.min() < limits.side_tight)
    o = lane.beside(obstacles)
    return int(((np.abs(o[:, 1]) < limits.half_width + 0.005) & (o[:, 0] > start) & (o[:, 0] < end)).sum()) > 1


def tightness(lane: Lane, along: float, obstacles: np.ndarray, limits: Limits) -> float:
    """How much room is missing to turn on the spot there, m. Turning, the arms sweep 3 cm more than driving straight."""

    room = clearance(lane.point(along)[None], obstacles) - limits.turning_radius
    return max(0.0, limits.margin + limits.slack - room)


def doubles_back(path: np.ndarray, robot, reach: float = 0.60, by: float = math.radians(105.0)) -> Optional[int]:
    """The first point ahead, up to ``reach`` away from the robot, at which the path turns sharply: back the way it came, more or less. None: nowhere."""

    path = np.asarray(path, dtype=float)
    first = int(np.hypot(*(path - robot[:2]).T).argmin())
    for k in range(first + 1, len(path) - 2):
        if math.dist(path[k], robot[:2]) > reach:
            return None
        come, goes = path[k] - path[max(first, k - 2)], path[k + 2] - path[k]
        if np.hypot(*come) > 0.02 and abs(math.remainder(math.atan2(goes[1], goes[0]) - math.atan2(come[1], come[0]), 2.0 * math.pi)) > by:
            return k
    return None


HOOK = 0.35             # m: a way back that ends sooner is none. The controllers look up to 0.30 m ahead and leave it out


def approach(p: np.ndarray, keep: int, middle: int, lane: Lane, obstacles: np.ndarray, limits: Limits, standing: bool,
             last: Optional[float] = None, through: bool = False, heading: Optional[float] = None) -> Optional[tuple]:
    """(head of the path, start of the straight run) to the point on the lane from which the robot goes straight.

    standing: the robot is at ``keep``, and looks in direction ``heading``. last: the start of the last path; another
    one must be clearly better, or two ways that are about equally good take turns, and the robot turns on the spot.
    through: it is on its way through this door, not only to a place in front of it. Then it comes to the lane at a slant. As soon as
    the lane was less than 25 cm beside it, the path leapt there: the robot turned across, drove over and turned back, 60
    degrees too much and 9 s in front of every door that it did not come to from straight ahead (whole software, 2026-12-25).
    """

    q, at_once = lane.door.local(p), None
    if standing and lane.course is not None and abs(lane.course[0, 0] - q[keep, 0]) < 1e-6:
        return p[:keep], float(q[keep, 0])              # the line begins where the robot is
    if standing and -max(limits.before, lane.join + 0.10) < q[keep, 0] < limits.longest and abs(q[keep, 1]) < 0.25:
        # Already in front of the door, or in it: on the lane at once, if the route leads there too. Where the lane past a handle has
        # begun already also if the route swings out round the leaf, unless something stands on the lane. Back to its beginning it would
        # have to turn round beside the handle. And from 1 m in front of the wall that way was shorter than the controllers look ahead: with
        # one path back and the next one forwards the robot turned to and fro there, up to 1000 degrees, until the mission gave up (whole
        # software on GitHub, 2026-12-26).
        along, aside = float(q[keep, 0]), abs(float(lane.beside(p[keep][None])[0, 1]))
        begun = -lane.join < along < 0.0
        if np.all(np.abs(q[keep:middle + 1, 1]) < 0.30) or begun and not occupied(lane, obstacles, limits, along, 0.0):
            at_once = p[:keep], along
            # A handle in front of the wall: from ``join`` on it must be on the lane beside it. At a slant an arm would pass it at less
            # than the 2 cm at which the L2 stops the robot.
            if not through or aside < 0.08 or along > -max(0.45, lane.join):
                return at_once
    ways, hooks = [], []
    here = (-float(q[keep, 0]), float(lane.beside(p[keep][None])[0, 1])) if standing else (math.inf, 0.0)
    if middle < keep:
        return None                                     # behind the wall, but beside the lane
    for before in np.arange(0.35, max(limits.longest, lane.join + 0.10) + 0.01, 0.05):
        if occupied(lane, obstacles, limits, -before, 0.0):
            break
        if lane.handle_from - 0.25 < before < lane.join:
            continue
        way = join(p[keep:middle + 1], lane.point(-before), lane.door.yaw + lane.slope(-before), obstacles, limits, standing,
                   heading if standing else None, before < lane.handle_from)
        if way is not None:                             # 10 cm more of straight run are worth 17 degrees more of turning
            tight = tightness(lane, -before, obstacles, limits)             # there the motion gate would stop the turn
            other = 0.6 if last is not None and abs(before + last) > 0.03 else 0.0
            hook = before > here[0] + 0.02 and math.hypot(before - here[0], here[1]) < HOOK
            (hooks if hook else ways).append((way[0] + 3.0 * max(0.0, limits.before - before) + 1.0 * max(0.0, before - limits.before)
                                              + 40.0 * tight + other, float(before), way[1]))
    if not ways and (at_once is not None or not hooks):
        return at_once
    _, before, way = min(ways or hooks, key=lambda w: w[0])
    return np.vstack([p[:keep], way]), -before


def turns_there(route: np.ndarray, door: Door, depth: float, limits: Limits) -> float:
    """So far behind the wall the robot had best turn: where the route goes along the hall, but not further than usual.

    0.60 m behind the wall it turned right beside shoes at the other side of the hall, and the L2 held it 2 cm from them. The planner knows
    them, and its route goes 0.52 m behind the wall, half-way between them and the wall (calculated drives, 2026-12-25).
    route: from the door on. depth: of the posts.
    """

    q = door.local(route)
    beside = np.abs(q[:, 1]) > 0.40
    return min(limits.after, max(depth + limits.swings, float(q[int(beside.argmax()), 0]))) if beside.any() else limits.after


def way_out(lane: Lane, obstacles: np.ndarray, limits: Limits, start: float = 0.0, turns: Optional[float] = None) -> Optional[float]:
    """How far the robot goes straight on behind the door before it may turn. start: what lies before it is done. turns: ``turns_there``."""

    found, furthest = [], max(limits.longest, lane.leave + 0.10)
    if lane.course is not None:
        furthest = min(furthest, float(lane.course[-1, 0]))
    for after in np.arange(max(0.30, lane.leave), furthest + 0.01, 0.05):
        if occupied(lane, obstacles, limits, start, after):
            break
        tight = max(tightness(lane, after - early, obstacles, limits) for early in (0.0, limits.lookahead / 2, limits.lookahead))
        found.append((40.0 * tight + abs(after - (turns or limits.after)), float(after)))
    return min(found)[1] if found else None


def turns_off(lane: Lane, obstacles: np.ndarray, limits: Limits, start: float, depth: float, before: float) -> Optional[float]:
    """Where on this lane, before a handle that begins so far behind the wall, the robot has the most room to turn on the spot. None: nowhere.

    A coffee table stood 1.25 m behind a door. Past the handle, 1.05 m behind it, there was no room to turn any more, so the door counted as blocked,
    and the robot stood in front of it until the mission gave up, although its route turned away from the leaf right behind the posts (7 of 1186
    calculated drives, homes 37 and 70, 2027-01-01). Beside the leaf it cannot turn either, but where it has moved over as if to pass the
    handle, 5 cm away from the leaf, it can (``not_reached`` looks only where it has not).
    start: what lies before it is done. depth: of the posts.
    """

    places = np.arange(depth + limits.over_to, before, 0.05)
    rooms = [clearance(lane.point(along)[None], obstacles) for along in places]
    if not rooms or max(rooms) <= limits.turning_radius + limits.margin:
        return None
    after = float(places[int(np.argmax(rooms))])
    return None if occupied(lane, obstacles, limits, start, after) else after


NEAR = 2.0              # m from a door: there it is measured, and what the LiDAR sees counts, not the map


def straighten(path, door: Door, obstacles: np.ndarray, limits: Limits = Limits(), keep: int = 0,
               following: Optional[Door] = None, standing: bool = True, out: Optional[dict] = None,
               last: Optional[float] = None, through: Optional[float] = None, robot=None, depth: Optional[float] = None,
               last_line: Optional[Lane] = None, reach: float = 0.70, apart: float = 0.0, before: Optional[float] = None) -> Optional[tuple]:
    """(path, end of the straight run, how far it goes on behind the door, the run), or None if it does not fit.

    keep: the points before this one stay. standing: there the robot is, else there the way out of the door before ends.
    following: the next door; the way out of this one ends before it.
    through: so far behind the wall the robot is, if its arms have left the posts. What lies behind them is done.
    depth: of the posts of a door that the LiDAR has measured. Where the usual line leaves too little room there, or the
    robot is on a searched one already (last_line), the line with the most room is searched for (door_line.py): from the robot (x, y, yaw)
    on when it stands in front of the door or in it. reach: so far behind the wall a leaf stands beside the way. apart: see ``Lane``.
    before: it does not go past the handle that begins so far behind the wall, but moves over as if it did, and turns off there (``turns_off``).
    """

    p = np.asarray(path, dtype=float).reshape(-1, 2)
    p, keep = np.vstack([p[:keep], resample(p[keep:], limits.step)]), min(keep, len(p) - 1)
    middle = crossing(p, door, max(0, keep - int(limits.longest / limits.step)) if standing else keep)
    if middle is None:
        return None
    rest = crossing(p, following, middle + 1) if following is not None else None
    rest = len(p) - 1 if rest is None else rest
    turns = turns_there(p[middle:rest + 1], door, depth or 0.10, limits)
    # For the way there and on from it all of them count. With those around the door alone it left the path 4.6 m before one, straight
    # at it, across the corner of the hall: 20 cm beside that the robot stood fast (calculated drives, 2026-12-25).
    stretch = p[max(0, keep - 1):rest + 1]
    known = obstacles[np.all((obstacles > stretch.min(axis=0) - 1.0) & (obstacles < stretch.max(axis=0) + 1.0), axis=1)]
    obstacles = obstacles[np.hypot(obstacles[:, 0] - door.x, obstacles[:, 1] - door.y) < NEAR]
    begin = -0.30 if through is None else through - 0.14                        # the arms hang up to 0.14 m behind the axle
    lane = Lane.through(door, obstacles, limits, out, *(() if through is None else (begin - 0.02,)))
    lane = lane if before is None or lane is None else replace(lane, leave=0.0, handle_behind=0.0)
    usual = lane.room(obstacles, limits, out, begin, depth, reach, apart) if lane is not None and depth is not None else -math.inf
    searched_last = last_line if last_line is not None and last_line.course is not None else None
    searched, needs = searched_last is not None, limits.roomy
    if last_line is not None and standing and robot is not None:
        # Not on it yet, from further away posts and leaf are noisy: the usual line stays although it seems to have a little less room, and it
        # will do again as soon as it has enough. After one noisy view from 0.9 m away the robot had kept to searched lines for 22
        # answers, which began now to the left and now to the right: 20 s in front of one door (calculated drive, 2026-12-25).
        along, aside = map(float, last_line.beside([robot[:2]])[0])
        on_it = along > -0.35 or along > -limits.before and abs(aside) < 0.06
        searched, needs = searched and on_it, needs if searched or on_it else needs - 0.005

    def search() -> Optional[Lane]:
        """The line with the most room, if it is one."""

        here, across = None, None
        if standing and robot is not None:
            along, across = map(float, door.local([robot[:2]])[0])
            route = np.abs(door.local(p[keep:middle + 1])[:, 1])
            joined = max([limits.before, *(jut.end + limits.settle for (where, _), jut in (out or {}).items() if where < 0)])
            # In front of the wall only if the route leads there too, for another door may come first; a leaf may push it aside.
            leads = -joined - 0.10 < along <= 0.0 and len(route) > 0 and (float(route.max()) < 0.50 or abs(across) < 0.15)
            here = robot if (leads or 0.0 < along < limits.longest) and abs(across) < WIDEST - 0.01 else None
        found = Lane.roomiest(door, obstacles, limits, out, depth, here, reach, apart, searched_last, across)
        found = found if before is None or found is None else replace(found, leave=0.0, handle_behind=0.0)
        return None if found is None or occupied(found, obstacles, limits, begin, max(reach - 0.10, found.leave)) else found

    def driven(lane: Optional[Lane]) -> Optional[tuple]:
        """The whole path over this line, or None: no room beside a handle, something stands in the door, or no way leads to it."""

        around, further = (np.vstack([those, jut_points(door, out or {})]) for those in (obstacles, known))
        if lane is None or occupied(lane, around, limits, begin):
            return None
        after = (way_out(lane, around, limits, max(0.0, begin), turns) if before is None
                 else turns_off(lane, around, limits, max(0.0, begin), depth or 0.10, before))
        head = approach(p, keep, middle, lane, further, limits, standing, last, through=True, heading=robot[2] if robot is not None else None)
        if after is None or head is None or head[1] > after - limits.step:
            return None
        head, start = head
        line = np.array([lane.point(a) for a in np.arange(start, after, limits.step)])
        tail = join(p[rest:max(middle, keep):-1], line[-1], door.yaw + math.pi, further, limits, False)            # the same, seen from the goal
        if tail is None:
            return None
        onward = np.vstack([line[-1:], tail[1][::-1], p[rest + 1:]])
        if before is not None:                          # only if the way really turns off there, and does not go past the handle after all
            handles, there = jut_points(door, {key: jut for key, jut in out.items() if key[0] > 0}), np.hypot(*(onward - (door.x, door.y)).T) < NEAR
            if clearance(onward[there], handles) <= limits.turning_radius + limits.margin:
                return None
        return np.vstack([head, line, onward[1:]]), len(head) + len(line), after, lane, start

    if depth is None:
        return driven(lane)
    if not searched and usual >= needs:                 # the usual line, or where a hall as narrow as the door leaves no way onto it, another
        return driven(lane) or driven(search())
    better = search()
    if better is not None and (searched or better.room(obstacles, limits, out, max(begin, float(better.course[0, 0])), depth, reach, apart) > usual):
        return driven(better)
    # On a searched line it stays on the one that it had: the arc would lead against the post.
    return None if searched and usual < limits.side_tight else driven(lane)


def ease_in(path: np.ndarray, lane: Lane, robot, after: float, obstacles: np.ndarray, limits: Limits, narrow: bool = False) -> np.ndarray:
    """The same path, but where there is no room to turn it comes back to the straight line gently.

    A slip on the threshold puts the robot beside the line at once. A controller that then looks 0.20 m ahead turns on
    the spot, and between the posts or beside a leaf the arms have no room for that. In front of the door they have,
    and there every centimetre must be gone before the arms reach the posts.

    The way back begins in the direction in which the robot already drives (robot[2], if given). When it began parallel to
    the line, a path worked out anew every second never got there: on the bend round a handle the robot stayed 4 cm
    behind (simulation, 2026-12-23). narrow: then it is back on the line when its arms come between the posts (``turn_straight``).
    """

    along, across = lane.beside([robot[:2]])[0]
    if not (0.005 < abs(across) < 0.08 and -limits.before < along < after) or not tightness(lane, along, obstacles, limits):
        return path
    reach = min(limits.ease, max(0.35, -along), max(0.15, limits.arms[0] - along) if narrow else math.inf)
    course = math.remainder(robot[2] - lane.door.yaw - lane.slope(along), 2.0 * math.pi) if len(robot) > 2 else 0.0
    course = math.tan(max(-0.25, min(0.25, course)))
    p = np.array(path, dtype=float)
    q = lane.beside(p)
    here = int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin())
    for i in range(here, len(p)):
        u = (q[i, 0] - along) / reach
        if u >= 1.0 or abs(q[i, 1]) > 0.02:
            break
        u = max(u, 0.0)
        aside = across * (1.0 - u * u * (3.0 - 2.0 * u)) + course * reach * u * (1.0 - u) ** 2
        p[i] = lane.door.world(q[i, 0], float(lane.across(q[i, 0])) + q[i, 1] + aside)
    return p


def turn_straight(path: np.ndarray, lane: Lane, robot, after: float, depth: float, limits: Limits) -> np.ndarray:
    """The same path, but where the arms are between the posts of a narrow door, or about to come there, it leads straight on beside the line.

    It came back to the line there, 1 cm beside it, and was 7 degrees askew when the one drive wheel left the threshold before the other. That leans the
    robot by 0.7 degrees, 1.3 cm at the shoulders, and an arm brushed the wall (whole software, GitHub, 2027-01-01). So first it turns straight: if it
    looks towards the line, just where it gets there, if that is before its wheels leave a threshold. When the arms are out it comes back to the line.

    after: so far behind the wall the straight run ends. depth: of the posts.
    """

    along, across = map(float, lane.beside([robot[:2]])[0])
    course = math.tan(max(-0.25, min(0.25, math.remainder(robot[2] - lane.door.yaw - lane.slope(along), 2.0 * math.pi))))
    turning = STRAIGHTENS if across * course >= 0.0 else min(max(-2.0 * across / course, STRAIGHTENS), max(STRAIGHT_BY - along, STRAIGHTENS))
    p, out = np.array(path, dtype=float), depth + limits.arms[1]
    to = lane.door.local(p)[:, 0]
    here = int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin())
    for i in range(here, len(p)):
        if not along - limits.step <= to[i] < after:
            break
        u, back = min(1.0, max(0.0, (to[i] - along) / turning)), min(1.0, max(0.0, (to[i] - out) / max(0.10, min(limits.ease, after - out))))
        aside = (across + course * turning * (u - u * u / 2.0)) * (1.0 - back * back * (3.0 - 2.0 * back))
        p[i] = lane.door.world(to[i], float(lane.across(to[i])) + aside)
    return p


def straight_on(path: np.ndarray, lane: Lane, robot, after: float, depth: float, limits: Limits) -> np.ndarray:
    """The same path, but from where the robot is it leads on along the axis of the door until the arms have left the posts, and then back to the lane."""

    along, across = map(float, lane.door.local([robot[:2]])[0])
    p, out = np.array(path, dtype=float), depth + limits.arms[1]
    to = lane.door.local(p)[:, 0]
    for i in range(int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin()), len(p)):
        if not along - limits.step <= to[i] < after:
            break
        u = min(1.0, max(0.0, (to[i] - out) / max(0.10, min(limits.ease, after - out))))
        p[i] = lane.door.world(to[i], across + (float(lane.across(to[i])) - across) * u * u * (3.0 - 2.0 * u))
    return p


SETTLES = 0.10           # m before its arms come between the posts: from there on it does not come back to the line any more, for that it would turn askew
LEANS_ALL = math.radians(2.5)       # from so much askew on it leans that far: its one wheel is off the threshold when the other begins to go down
STRAIGHTENS, STRAIGHT_BY = 0.07, 0.07      # m: so gently it turns straight between them, at the latest so far behind the front of the wall
PAST = 0.20              # m behind the end of a low thing the arms are past it
CREEPS = 0.78            # m: in a narrower gap it goes at 0.05 m/s. Faster the L2 wants 3 cm beside the arms, slowly 2


def through_the_gap(path: np.ndarray, gap: Gap, robot, obstacles: np.ndarray, limits: Limits, last: Optional[float], doors: list) -> Optional[tuple]:
    """(path, where its straight run begins) through a narrow place that only the L2 shows (beside_low_things.py), or None if it does not fit.

    On the middle line, straight from up to 0.80 m before the thing until the arms are past it, as through a door.
    last: where the run of the last path began. doors: the passages on this path. Where the run of the next one begins, this one is over.
    """

    p, door, after = np.array(path, dtype=float), Door(gap.x, gap.y, gap.yaw, gap.width, True), gap.length + PAST
    lane, obstacles = Lane(door, leave=after), np.vstack([obstacles, gap.sides()])
    along, across = map(float, door.local([robot[:2]])[0])
    keep = int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin())
    p[keep] = robot[:2]
    middle = crossing(p, door, keep) if along < 0.0 else keep
    if middle is None or along > after - limits.step:
        return None
    rest = len(p) - 1
    for one in doors:
        its = one.used.door if one.fitted and one.used is not None else one.seen or one.door
        i = crossing(p, its, middle + 1)
        if i is not None:
            begins = np.flatnonzero(its.local(p[middle:i + 1])[:, 0] > (one.start if one.fitted and one.start is not None else -0.35) - 0.05)
            rest = min(rest, middle + int(begins[0]) if len(begins) else i)
    if door.local(p[middle:rest + 1])[:, 0].max() < after - 0.10 or occupied(lane, obstacles, limits, max(along, -0.30), after):
        return None
    if along > -0.35 and abs(across) < 0.20:
        head, start = p[:keep], along
    else:
        found = approach(p, keep, middle, lane, obstacles, limits, True, last, True, robot[2])
        if found is None or found[1] > after - limits.step:
            return None
        head, start = found
    line = np.array([lane.point(a) for a in np.arange(start, after, limits.step)])
    tail = join(p[rest:max(middle, keep):-1], line[-1], door.yaw + math.pi, obstacles, limits, False)          # seen from the goal
    if tail is None:
        return None
    return ease_in(np.vstack([head, line, tail[1][::-1], p[rest + 1:]]), lane, robot, after, obstacles, limits), start


def arm_passes(along: float, across: float, yaw: float, handle: Jut, limits: Limits) -> float:
    """How far the arm is from the handle beside it, m; inf while it is not beside it. Seen with the handle to the right."""

    c, s, wide, room = math.cos(yaw), math.sin(yaw), limits.half_width, [math.inf]
    for behind in limits.arms:                                  # the corners of the arm beside the handle
        if handle.begin <= along - behind * c + wide * s <= handle.end:
            room.append(across - behind * s - wide * c + handle.tip)
    for end in (handle.begin, handle.end):                      # the ends of the handle beside the arm
        dx, dy = end - along, -handle.tip - across
        if limits.arms[0] <= -(c * dx + s * dy) <= limits.arms[1]:
            room.append(s * dx - c * dy - wide)
    return min(room)


def to_the_side(path: np.ndarray, lane: Lane, robot, after: float, limits: Limits, handles: dict) -> tuple:
    """(the same path, but behind a threshold from where the robot is over to the lane beside the handle, how far an arm
    passes the handle on it).

    The threshold has turned it straight, a few centimetres beside the lane, and when it may steer again, 0.28 m are left
    until the arm is at the handle. So this is the quickest way over: turn in, go on at ``Limits.steepest``, turn back; and
    never so far that the rear of the arm swings into the leaf. What is left of the quickest way is the quickest way from
    there: a new path every second carries on with the last one, wherever the robot is by then and however late it comes.

    One S from here to the lane did not do that (simulation, 2026-12-24). Worked out afresh every second it never got to its
    steep part, and an arm touched the handle. Held fast where it had begun, nothing made up for what the controller cuts
    off, which looks 0.14 m ahead, and the L2 stopped the robot in front of the handle in every other door.
    """

    off = min((side for where, side in handles if where > 0), key=lambda side: handles[1, side].tip)
    handle, side, step = handles[1, off], -off, 0.01            # from here on seen with the handle to the right
    along, across = map(float, lane.door.local([robot[:2]])[0])
    yaw = side * math.remainder(robot[2] - lane.door.yaw, 2.0 * math.pi) if len(robot) > 2 else 0.0
    x, y, yaw, goal = along, side * across, max(-0.45, min(0.45, yaw)), side * float(lane.across(lane.handle_behind))
    keep = (limits.side_tight if lane.door.width < limits.tight else limits.side) + 0.004       # what the motion gate asks for, and noise

    def swings_free(to: float) -> bool:
        rear = y - limits.arms[1] * math.sin(to) - limits.half_width * math.cos(to)
        return rear + lane.door.width / 2 > keep and arm_passes(x, y, to, handle, limits) > keep

    ways, room = [(x, y)], math.inf
    while x < after + 0.05 and len(ways) < 300:
        turn, straightens = step / limits.bends, math.copysign(limits.bends * (1.0 - math.cos(yaw)), yaw)
        if abs(goal - y) < 0.001 and abs(yaw) <= turn:
            yaw = 0.0
        elif goal - y <= straightens:                           # turning back from here on it ends on the lane
            yaw = max(-limits.steepest, yaw - turn)
        elif yaw > limits.steepest:
            yaw = max(limits.steepest, yaw - turn)
        elif swings_free(to := min(limits.steepest, yaw + turn)):
            yaw = to
        x, y = x + step * math.cos(yaw), y + step * math.sin(yaw)
        ways.append((x, y))
        room = min(room, arm_passes(x, y, yaw, handle, limits))
    ways = np.array(ways)
    p = np.array(path, dtype=float)
    q, beside = lane.door.local(p), np.abs(lane.beside(p)[:, 1])
    here = int(np.hypot(p[:, 0] - robot[0], p[:, 1] - robot[1]).argmin())
    own = abs(float(lane.beside([robot[:2]])[0, 1])) + 0.03     # so far beside the lane it may still be on the way over
    for i in range(here, len(p) - 1):                           # the last point is the goal: it stays
        if q[i, 0] > after or beside[i] > (0.02 if q[i, 0] > along + 0.05 else own):
            break                                               # the path has left the lane, perhaps back towards the wall
        p[i] = lane.door.world(q[i, 0], side * float(np.interp(q[i, 0], *ways.T)))
    return p, room


def up_to(path, door: Door, obstacles: np.ndarray, limits: Limits, keep: int, standing: bool) -> np.ndarray:
    """The path only as far as the place in front of the door where the robot waits."""

    p = np.asarray(path, dtype=float).reshape(-1, 2)
    p, keep = np.vstack([p[:keep], resample(p[keep:], limits.step)]), min(keep, len(p) - 1)
    middle = crossing(p, door, keep)
    if middle is None:
        return p
    near = obstacles[np.hypot(obstacles[:, 0] - door.x, obstacles[:, 1] - door.y) < 2.0]
    # The posts do not count. The map may draw them closer together than the robot is wide, and thicker than they are.
    near = near[np.abs(door.local(near)[:, 0]) > (0.02 if door.measured else 0.15)] if len(near) else near
    lane = Lane.through(door, near, limits)
    found = approach(p, keep, middle, lane, near, limits, standing)
    if found is not None:                               # facing the door; at least two points, or it would be no path
        head, start = found
        return np.vstack([head if len(head) else lane.point(start), lane.point(start + 0.02)])
    # No room on the axis: stay 0.60 m away from the door. In a hall it is always nearer to the wall than that, but the door may be far
    # yet: the robot stopped where it was, and never got to where it could have measured the door (calculated drives, 2026-12-24).
    along, across = door.local(p).T
    here = (along > -0.60) & ((np.hypot(along, across) < 0.70) | (along > -0.34))
    stop = middle
    while stop > keep and here[stop - 1]:
        stop -= 1
    return p[:max(stop, 1) + 1]


@dataclass
class Passage:
    """A door on the present path."""

    door: Door                          # of the saved map
    seen: Optional[Door] = None         # as the LiDAR measured it
    left_out: int = 0                   # views since then, because the robot was turning
    doubted: list = field(default_factory=list)     # widths that the last views showed in a row and that did not count, for they say otherwise than all before
    entered: bool = False               # the robot has been in it
    passed: bool = False
    fresh: bool = False                 # measured in the last look
    fitted: bool = False                # the last path goes straight through it
    used: Optional[Lane] = None         # the line it goes on there
    start: Optional[float] = None       # where that line begins, m from the wall, < 0 in front of it
    after: float = Limits.after         # how far it goes on straight behind the door
    cell: float = 0.05                  # of the saved map
    picture: dict = field(default_factory=dict)     # what stands beside the lane, seen from in front of the door
    back: Optional[float] = None        # so far behind its front the back of the wall is, seen when the robot had just come through
    frame: Optional[float] = None       # so far behind its front the posts end, seen from in front of the door
    votes: Optional[np.ndarray] = None  # what all views from there say about its direction (axis)
    scene: Optional[np.ndarray] = None  # all that the robot saw between the posts, before its casters came to a threshold, from the door
    out: dict = field(default_factory=dict)         # what stands out there and only the L2 sees: juts
    wide: dict = field(default_factory=dict)        # the same further beside the way, on a leaf that stands wide open
    bent: dict = field(default_factory=dict)        # those that the last path was made for ...
    short_of: frozenset = frozenset()               # ... and of them those that it does not come to: it turns off before
    turns_off: bool = False             # the last path moves over as if past a handle and turns off before it (``turns_off``)
    careful: bool = False               # the robot was stuck in it and has gone back
    from_within: bool = False           # it was not measured yet when the robot was in it already (_begun_within)
    views_within: int = 0               # so many views from there have gone into the picture
    stuck: int = 0                      # so often it has gone back here since it last looked anew for handles
    tried: int = 0                      # so often altogether
    detour: Optional[tuple] = None      # m that the way to the goal is longer without it, any way and one without a narrow place, inf: there is none (leaves_alone)
    looked: int = 0                     # so often the L2 has looked through it from in front of it, standing or driving straight
    glanced: int = 0                    # the same, also from beside it, where a post may hide the handle
    holds: bool = False                 # the robot stands in front of it and turns towards it, so that the L2 can look ...
    place: Optional[float] = None       # ... so far from the wall, < 0: there it has the most room to turn
    squares: bool = False               # the motion gate held it for its lean: it turns straight there, and goes straight on (DoorPath._squares_up)
    real: bool = True                   # else it is a gap between furniture, and there the usual 3 cm hold (DoorPath.is_a_door)

    def far(self) -> float:
        """How far behind its front the back of the wall is, m: 0.10 as usual, unless the posts were seen to be clearly deeper.

        What was taken for the back may be another wall further on: the posts themselves know better.
        """

        if self.back is not None and (self.frame is None or abs(self.back - self.frame) < 0.05):
            return self.back
        return self.frame if self.frame is not None and self.frame > DEEPER else 0.10

    def width(self) -> float:
        """Clear width; the map draws a door about one cell too narrow."""

        return self.seen.width if self.seen is not None else self.door.width + self.cell

    def beside(self, limits: Limits) -> dict:
        """The juts that were seen often enough. The edge of a table is one as well, however long it is: for the line through this door nobody else
        looks at what only the L2 sees. Left out from 45 cm on, a hand with a mug touched a coffee table (calculated drive, home 1, 2026-12-30)."""

        return {key: jut for key, jut in self.out.items() if jut.views >= limits.views}

    def passes(self) -> dict:
        """Those that the last path goes past."""

        return {key: jut for key, jut in self.bent.items() if key not in self.short_of}

    def narrow(self, limits: Limits) -> bool:
        """Only on the measured line, slowly, and as close to the posts as the owner allows.

        A little wider one as well once the robot had to go back in it: with 7 cm on each side the usual 3 cm at the motion gate
        leave no more than what position and controller are off by (simulation, 2026-12-24).
        """

        return self.width() < (limits.narrow_if_stuck if self.careful else limits.narrow)

    def behind_it(self, robot) -> float:
        """How far behind the front of the wall the robot is at this door, m; -inf when it is not at it, but in a room beside.

        From the kitchen to the bathroom, both behind the same wall, the way to the bathroom was bent and its door taken for
        passed while the robot was still in the kitchen, and there it turned to and fro (simulation, 2026-12-24).
        """

        along, across = map(float, (self.seen or self.door).local([robot[:2]])[0])
        return along if abs(across) < 0.6 else -math.inf

    def left(self, robot, limits: Limits) -> bool:
        """The robot is through: its casters are off the threshold, and no handle is beside its arms any more. Here it may turn."""

        behind = self.behind_it(robot)
        return self.entered and (behind == -math.inf or behind > max(self.far() + limits.over_to, self.used.leave if self.used is not None else 0.0))

    def holds_the_arms(self, robot, limits: Limits) -> bool:
        """They are between the posts, or between an open leaf and what stands out of it: only the measured line leads on."""

        if self.seen is None:
            return False
        along, across = self.seen.local([robot[:2]])[0]
        beside = [jut.end + 0.10 for key, jut in self.beside(limits).items() if key[0] > 0 and key not in self.short_of]
        return ARMS_IN < along < max([0.30, self.far() + 0.20, *beside]) and abs(across) < 0.15

    def handle_unknown(self, limits: Limits) -> bool:
        """An arm could meet a handle here, and the L2 has not yet had a good look. One look in four does not show a handle that is there."""

        return (self.seen is not None and self.looked < self.looks_asked(limits)
                and self.width() < 2 * (limits.half_width + limits.past + limits.handle))

    def looks_asked(self, limits: Limits) -> int:
        return limits.views if self.beside(limits) else limits.looks

    def shows_handles(self, along: float, across: float, limits: Limits) -> bool:
        """From there no post hides the place where a leaf behind the door has its handle, neither on the left nor on the right.

        From the far end of the hall the L2 saw the leaf of the bathroom through the opening, but not its handle. One of the points on it was off by 8 cm
        and passed for the handle, those looks counted as well, and so the robot drove in without looking, from 25 cm beside the door. 8 cm in front of it
        it saw where the handle really was. It moved over between the posts, 15 degrees askew, and an arm touched the leaf (whole software, GitHub,
        2027-01-02)."""

        deep, half = self.far(), self.width() / 2.0
        to = deep + self.width() - 0.11 - along                             # as in ``where_handles_are``
        return all(abs(across + (place - across) * (edge - along) / to) < half
                   for place in (half - limits.handle, limits.handle - half) for edge in (0.0, deep))

    def exact(self, limits: Limits) -> bool:
        """Only slowly and on the measured line: the door is narrow, or the way leads round a handle or a leaf that leans into it."""

        return self.narrow(limits) or self.fitted and (bool(self.passes()) or self.used is not None and self.used.course is not None)

    def reach(self) -> float:
        """So far behind the wall something stands beside the way, m: an open leaf, or furniture right behind the door."""

        return 0.14 + max([0.56, *((k + 1) * 0.1 for (k, _), across in self.picture.items() if k >= 0 and abs(across) < 0.42)])

    def bends_otherwise(self, limits: Limits, along: float) -> bool:
        """The last path was made for other juts than those known now.

        along: where the robot is. While it is still on its way to the line, better knowledge of a handle behind the wall
        can wait: at every new path the robot stops and turns.
        """

        now = self.beside(limits)
        return now.keys() != self.bent.keys() or any(
            abs(now[key].tip - self.bent[key].tip) > 0.01 and (key[0] < 0 or along > -0.35) for key in now)


def is_one_door(a: Passage, b: Passage) -> bool:
    """On the map, or where both were measured. An old measurement may have moved on by now (``DoorPath._is_the_last_word``)."""

    return not apart(a.door, b.door) or a.seen is not None and b.seen is not None and not apart(a.seen, b.seen)


def as_it_goes_there(out: dict, then: Door, now: Door, thick: float) -> dict:
    """The juts seen on the way through a door then, for the way through it now. On the way back everything is on the other side, and it is measured
    from the other face of the wall. thick: of that, m."""

    back = math.cos(then.yaw - now.yaw) <= 0.0
    return {(-where, -side) if back else (where, side): Jut(jut.tip, jut.begin - back * where * thick, jut.end - back * where * thick, jut.views)
            for (where, side), jut in out.items()}


@dataclass(frozen=True)
class Spot:
    """Where the robot is at a door, as the LiDAR measures it, or ``on_the_floor``."""

    place: Optional[tuple]              # (x, y) of the door on the map, None: at no door
    door: Door                          # as measured, in the frame of the path
    pose: tuple                         # (along, across, yaw) of the robot relative to that door
    tight: bool = True                  # on the line through it, and not waiting in front of it: here it may go back
    most: float = Limits.back           # so far
    fresh: bool = True                  # measured just now, not while turning

    @property
    def in_a_door(self) -> bool:
        return self.place is not None and self.tight

    @property
    def between_the_posts(self) -> bool:
        """The arms are or soon would be: there only a fresh measurement of the door is exact enough to go back."""

        return self.place is not None and -0.30 < self.pose[0] < 0.30


FLOOR = Door(0.0, 0.0, 0.0, 0.0)          # no door: the frame of the map itself


def on_the_floor(robot, limits: Limits = Limits()) -> Spot:
    """The robot (x, y, yaw) is at no door. How it came is what the localization says."""

    return Spot(None, FLOOR, tuple(map(float, robot)), most=limits.back)


def driven(path: np.ndarray, robot, far: float, ahead: float = 0.14, as_it_begins: bool = False) -> np.ndarray:
    """Where the robot gets on this path in the next ``far`` m, one pose per centimetre: the controller Through (config/nav2.yaml) steers for the
    point 14 cm ahead. as_it_begins: with its first bend all the way, as the motion gate sees it, which knows no path, only the present command."""

    (x, y, yaw), poses, bend = map(float, robot[:3]), [], None
    fine = resample(path[: int((far + ahead) / 0.02) + 2], 0.01)
    for _ in range(round(far / 0.01)):
        to = fine - (x, y)
        away = np.hypot(to[:, 0], to[:, 1])
        on = int(away.argmin())
        to = to[on + int((away[on:] >= ahead).argmax()) if (away[on:] >= ahead).any() else -1]
        if bend is None or not as_it_begins:
            bend = 2.0 * (to[1] * math.cos(yaw) - to[0] * math.sin(yaw)) / max(float(to @ to), 1e-6)
        yaw += 0.01 * bend
        x, y = x + 0.01 * math.cos(yaw), y + 0.01 * math.sin(yaw)
        poses.append((x, y, yaw))
    return np.array(poses)


def backwards(robot, way: np.ndarray, seconds: float = math.inf) -> np.ndarray:
    """Where the robot gets on this way back, one pose every 0.2 s: the controller Back (config/nav2.yaml) steers for the point 20 cm further on."""

    x, y, yaw = map(float, robot)
    a, b, c = way[-1]
    points = np.vstack([way[:, :2], (a - 0.20 * math.cos(c), b - 0.20 * math.sin(c))])          # the path goes on for a little, or it would not reach the end
    points = resample(points, 0.02) if len(points) > 1 else points
    poses, dt, run = [(x, y, yaw)], 0.2, float(np.hypot(*np.diff(way[:, :2], axis=0).T).sum())
    while len(poses) * dt <= seconds and 0.05 * dt * len(poses) <= run + 0.03:
        off = np.hypot(points[:, 0] - x, points[:, 1] - y)
        first = int(off.argmin())
        far = np.flatnonzero(off[first:] >= 0.20)
        to = points[first + int(far[0]) if len(far) else -1] - (x, y)
        aside = to[1] * math.cos(yaw) - to[0] * math.sin(yaw)
        turning = max(-0.2, min(0.2, -0.05 * 2.0 * aside / max(float(to @ to), 1e-4)))
        yaw += turning * dt
        x, y = x - 0.05 * dt * math.cos(yaw), y - 0.05 * dt * math.sin(yaw)
        poses.append((x, y, yaw))
    return np.array(poses)


def cuts_corners(robot, path: np.ndarray, length: float = 0.60) -> np.ndarray:
    """Where the robot gets on this path in open rooms, one pose every 2 cm: the controller FollowPath (config/nav2.yaml) steers for the point 30 cm
    further on, and turns on the spot only until that lies less than 0.35 rad aside."""

    x, y, yaw = map(float, robot[:3])
    points = resample(path, 0.02) if len(path) > 1 else path
    poses, first = [(x, y, yaw)], int(np.hypot(points[:, 0] - x, points[:, 1] - y).argmin())
    for _ in range(round(length / 0.02)):
        off = np.hypot(points[first:, 0] - x, points[first:, 1] - y)
        first += int(off[:10].argmin())                                     # onwards, also where the path comes past here once more
        far = np.flatnonzero(np.hypot(points[first:, 0] - x, points[first:, 1] - y) >= 0.30)
        to = points[first + int(far[0]) if len(far) else -1] - (x, y)
        if np.hypot(*to) < 0.05:
            break
        aside = math.remainder(math.atan2(to[1], to[0]) - yaw, 2.0 * math.pi)
        if abs(aside) > 0.35:
            turn = aside - math.copysign(0.33, aside)
            poses += [(x, y, yaw + turn * part) for part in np.linspace(0.0, 1.0, math.ceil(abs(turn) / 0.10) + 1)[1:]]
            yaw, aside = yaw + turn, aside - turn
        yaw += 0.02 * 2.0 * math.sin(aside) / float(np.hypot(*to))
        x, y = x + 0.02 * math.cos(yaw), y + 0.02 * math.sin(yaw)
        poses.append((x, y, yaw))
    return np.array(poses)


TURNS_FROM = 0.10                       # rad: a smaller turn at the beginning belongs to a curve (rotate_to_heading_min_angle in nav2.yaml)
TURNS_ROUND = 1.2                       # rad: with a longer turn the controller might take the other way round, so it is told in pieces
SAME_EDGE = 0.04                        # m: the position moves by up to 3 cm. The end of a handle stands out further than that
RATHER_ON = 0.10                        # m: with less than that left of its way back, it does not try a second time what has not helped
BESIDE_ITS_TRACK = 0.08     # m: having gone back a little askew it stands so far beside the way it had come, and still knows it. With 4 cm it had lost its whole way
#                             in 15 of 78 places where it stood for good (counter-check, round 11). Whether it gets back onto it, _free looks before it goes
ARMS_BEHIND = 0.15                      # m from the back of a wall to the axle: then its arms have left the door in it
STAYS = 3                               # answers in a row, 1.3 to 1.6 s apart, that it has stood on its own way: something holds it
AIMS_FROM, AIMS_AT = 0.04, 0.05         # rad: from here on it turns onto its path on the spot, if the bend onto it has no room; and rad/s (Aim in nav2.yaml)
GATE_SEES = 0.52                        # rad that the motion gate looks ahead at 0.2 rad/s until the next answer: 1.6 s, and a second more
ROLLS_ON_FIRST = (0.14, 0.10, 0.06, math.inf)   # m: held beside an open leaf it first rolls so far straight on, then back into the door's direction ...
ROLLS_ON_WITH = 0.020                   # ... with so much room for its arms all the way: twice what the motion gate asks for in a measured door
STANDS_FIRST = 1.1                      # s after going back until it hears where to go on. With that in its 4 s it went back again before the latch of the L2 was open
JUST_BEGUN = 10.0                       # s: so long after an order it may take its run-up before anything else
SEES_IT_BY = 5.0                        # s: by then a door that it still sees has been measured afresh
MOVES = 0.7                             # s: its wheels have carried it a centimetre within this time, or turned it by 0.02 rad: it is not held
ON_THE_SPOT = 0.05                      # m that it may roll back meanwhile. More is no turn on the spot
TAKES_BACK = 0.15                       # rad: a turn on the spot by more than that it first takes back, before it goes back
STRAIGHT_BACK = 0.15                    # m that it goes back without turning, if there is no room to turn onto its way: 3 cm beside that at most
TOLD_RIGHT = math.radians(3.0)          # so askew to its own way it may be steered back before what the L2 remembers of that is wrong
STEERS_FOR = 50.0                       # s after it has come there: the L2 follows a way back that is steered for 60 s (its PROTECTION.md)


class WayBack:
    """Backs the robot out of a door in which it is stuck, or off the edge of a carpet at which its wheels spin, on the
    way it has just come and nowhere else (owner decisions, 2026-12-23).

    Where that way lies is measured against the door, not counted by the wheels. A threshold turns the robot without the
    wheels noticing, and wheels that slip report turns that never happened. On the way that the wheels remembered, the
    robot went back up to 25 degrees askew, with one arm against the post (simulation, 2026-12-23). Away from doors the
    localization says where it came from; there is more room.

    In a door it also goes back when it does not get on for ``stuck_after``. Elsewhere it does not: somebody may stand in
    front of it, and then it waits.

    When the robot leaves that way all the same, because its casters push it aside, it stops: behind and beside the arms
    no sensor sees everything.

    After going back it forgets what lies further back than ``Limits.back`` from there: however often it gets stuck, it never
    goes back further than that from where it was stuck first.
    """

    def __init__(self, limits: Limits = Limits()) -> None:
        self.limits = limits
        self.wheels: List[tuple] = []           # (time, x, y, yaw) of the odometry, one per centimetre or 0.02 rad
        self.track: List[tuple] = []            # (time, along, across, yaw) relative to the door, one every 3 cm or more
        self.place, self.door = None, FLOOR     # (x, y) of that door on the map and as measured last; None at no door
        self.asked_at = self.asked_since = self.begun = None    # begun: when this drive began
        self.stuck_at: Optional[float] = None   # time, while it goes back
        self.tries: List[tuple] = []            # ((x, y) of the robot on the map, and of the door or None), once for each time
        self.gone, self.most = 0.0, limits.back # so far back until now, and at most this time, m
        self.stood = False                      # it still stands at the end of the track, whatever its position says now
        self.rolled = 0.0                       # so far the wheels have turned backwards since it wants to go back, m
        self.rolls_since = 0.0                  # time at which it still stood
        self.off = self.off_at_first = (0.0, 0.0)       # beside its own way, m, and askew to it, rad: now, and so much more than usual it may be
        self.comes_near = False                         # it began to go back from further beside its way, or more askew
        self.turn_to: Optional[float] = None            # rad in the frame of the path: first it turns back on the spot until it looks there
        self.turned = 0.0, 0.0                          # when it last got on with that, and how much was left then, rad
        self.astray = False                     # it has left that way
        self.waits: Optional[float] = None      # since then it would go back, but the door has not been measured afresh
        self.wedged_since: Optional[float] = None       # since then it can neither turn nor get out forwards
        self.wedged = False                     # that is why it goes back
        self.straight = False                   # it goes back as it looks now, for it has no room to turn onto its way
        self.stands_by = False                  # it soon will: until then it must not turn away from its way
        self.steered = False                    # its way back is measured here, and this program steers along it, not the L2 (contracts: steers_back)
        self.runs_up = False                    # it goes back for a straight run, not because it is stuck
        self.was_late = False                   # the last answer said that it comes too late for a handle
        self.why = ""                           # why it does not go back, as of the last answer
        self.in_vain = 0                        # so often in a row it began to go back since it last moved, and did not roll
        self.led_on_since: Optional[float] = -math.inf  # since then it is told to go on; None: it stands there to look beside a door
        self.told_right = math.inf              # so far back the way is right that the L2 has made of its own commands, m

    def put_right(self, said, says) -> None:
        """``DoorPath.put_right``. The way in a door goes along with that door; elsewhere the localization says where it was.

        Not beside a wall: that way the wheels have told, a moment ago. When the position was put right by 4 cm while it went back there,
        it seemed to have left its way, stopped after 6 cm, and knew no way any more (calculated drive, 2026-12-25).
        """

        if self.place is not None:
            self.door = door_carried(self.door, said, says)
        elif self.going and self.wedged:
            self.track = [(t, *map(float, carried([(x, y)], said, says)[0]), yaw + says[2] - said[2]) for t, x, y, yaw in self.track]

    def forget(self) -> None:
        """Somebody has moved the robot while nobody counted its wheels: it came to where it stands now on none of the ways it knows."""

        self.wheels, self.track = self.wheels[-1:], []
        self.stuck_at = self.waits = self.wedged_since = None
        self.stood = self.wedged = False

    def begins(self, now: float) -> bool:
        """Is this the first question of a new drive? Before anything else is asked: how long it has stood before that does not count (``stands``).

        After an emergency stop somebody had rolled it back beside the handle of an open door. It had stood there for 35 s, so with the first answer
        it took the last way out instead of the usual one, into the corner between handle and leaf. On its way back out of there an arm touched the
        handle (whole software, GitHub, 2026-12-31)."""

        new = self.asked_at is None or now - self.asked_at > 3.0
        if new:
            self.begun = self.asked_since = now
            self.tries, self.was_late = [], False
        self.asked_at = now
        return new

    def has_another_way(self, now: float) -> None:
        """It was held, and now tries otherwise (``DoorPath.rolls``): from now on it gets as long for that as for the first."""

        self.asked_since = now

    def still_where_it_began(self, now: float) -> bool:
        """This drive is only a few seconds old, and the robot has not left the place where it got its order."""

        if self.begun is not None and (self.going or now - self.begun >= JUST_BEGUN or self._moved(now, now - self.begun)):
            self.begun = None                   # and that stays so, even if it comes back there
        return self.begun is not None

    def drive(self, now: float, x: float, y: float, yaw: float) -> None:
        """Position from the odometry, as often as it comes."""

        if self.wheels:
            _, a, b, c = self.wheels[-1]
            if math.hypot(x - a, y - b) < 0.01 and abs(math.remainder(yaw - c, 2.0 * math.pi)) < 0.02:
                return
            back = (a - x) * math.cos(c) + (b - y) * math.sin(c)
            self.rolled += max(0.0, back)
            self.told_right = max(0.0, self.told_right - back)
        self.wheels.append((now, x, y, yaw))
        if len(self.wheels) > 4000:             # it turns to and fro in a tight place for minutes, and must not forget how it got in
            del self.wheels[:2000]

    def _moved(self, now: float, seconds: float) -> bool:
        """Did the wheels get anywhere in the last seconds?"""

        if not self.wheels or self.wheels[0][0] > now - seconds:
            return True                         # not known for so long
        before = next(p for p in reversed(self.wheels) if p[0] <= now - seconds)
        here = self.wheels[-1]
        return (math.hypot(here[1] - before[1], here[2] - before[2]) > self.limits.progress
                or abs(math.remainder(here[3] - before[3], 2.0 * math.pi)) > self.limits.progress)

    def spun(self, since: tuple) -> Optional[float]:
        """The wheels have turned without moving the robot since the odometry said (x, y, yaw): it still stands there.

        So what was added to the way since then is no way. Returns the time at which that was.
        """

        if not self.wheels:
            return None
        there = next((i for i in range(len(self.wheels) - 1, -1, -1) if math.dist(self.wheels[i][1:3], since[:2]) < 0.015), len(self.wheels) - 1)
        began, left = self.wheels[there][0], self.wheels[min(there + 1, len(self.wheels) - 1)][0]
        if left - began > 1.0:                  # it had been standing there before the wheels began to turn
            began = left
        if self.stuck_at is None:
            self.track = [p for p in self.track if p[0] <= began + 0.5]
            self.stood = True
        return began

    def ask(self, now: float, spot: Optional[Spot], spinning: bool = False, allowed: bool = True, held: bool = False,
            wedged: bool = False, clear: bool = False, turns: bool = True, on_map: Optional[tuple] = None,
            free: Optional[Callable] = None, run_up: float = 0.0, at_once: bool = False,
            turns_round: Optional[Callable] = None, too_late: bool = False, patience: float = 0.0, looks: bool = False) -> Optional[np.ndarray]:
        """(x, y, yaw) of the way back, from here on, in the frame of the path, or None: drive on.

        Once a second while the robot navigates. spot: ``DoorPath.where``. spinning: its wheels spin
        (spin_watch.py), so it is stuck although the odometry moves. allowed: may it begin to go back here?
        held: the stop latch of the L2 waits for data. Then nothing is in the way, and going back would only lose what it has
        gained: on a slow computer it went back 24 cm again and again (simulation, 2026-12-24).
        wedged: right beside a wall it cannot turn, and nothing leads on forwards (``DoorPath.wedged``). clear: there it does have room to go
        on (``DoorPath.clear``). If it stands all the same, the motion gate sees it otherwise, and that is as good as wedged. turns: the way
        on leads elsewhere than it looks (``DoorPath.turns``). on_map: where the odometry begins on the map; so it also knows the way on
        which somebody has driven it there by hand. free: poses -> does the robot come nowhere closer to anything there than it stands
        (``DoorPath.free_on``)? Asked only outside doors, where nothing has been measured. run_up: m, so far back a way begins that leads on
        straight (``DoorPath.run_up``), 0: none. at_once: it has stood there long enough, or the L2 bars every way on: whoever stood in front has not left.
        turns_round: poses -> in which of them can it turn all the way round (``DoorPath.turns_round_in``)? For ``Limits.back_to_turn``.
        too_late: for the bend round a handle (``DoorPath.too_late``). Then it does not wait, but one answer alone does not count. It had 2.8 cm there,
        was told once that no line leads on, and went back to where it had less. From there it stuck three times more, until the order failed (whole
        software, GitHub, 2027-01-01).
        patience: s of a clear way that the stop latch of the L2 wants to see now before it opens. If it did not get away the last time, the latch lets it
        go back no further, and only that can help. It tried to go back again after 4 s, eleven times in 100 s. With each of them the latch began to wait
        anew, so it never opened, and the order failed in front of a clear way (whole software, GitHub, 2027-01-01).
        looks: it stands there so that the L2 can look beside a door (``DoorPath.looks_beside``). Nothing holds it then, and the clock begins when that is over.
        """

        self.why = ""
        self.led_on_since = None if looks else now if self.led_on_since is None else self.led_on_since
        if self.in_vain and self.stuck_at is None and self._moved(now, 1.5):
            self.in_vain = 0
        self.begins(now)
        late, self.was_late = too_late and self.was_late, too_late
        spinning = spinning or late
        if held:
            self.asked_since = self.rolls_since = now
        if spot is not None:
            self._seen_from(spot)
        # The localization puts the position right while the robot waits to go back. Until it rolls, it stands where it stood.
        self.stood = self.stood and (spinning or self.going and self.rolled < 0.02)
        if self.stood and spot is not None and spot.fresh and self.track:
            self.track = self._ends_here(spot)
        if spot is not None and self.stuck_at is None:
            self._remember(now, spot)
        if self.stuck_at is None:
            def stands(seconds: float) -> bool:
                return self.is_held(now, seconds)

            waits, self.waits, self.stands_by = self.waits, None, False
            # Straight ahead one answer may see too little room where the motion gate lets it pass. Beside a shoe rack, 6 cm on each side,
            # it stopped for that, went back 26 cm, and came past at the second attempt (GitHub, 2026-12-25). While it gets on, it drives on.
            wedged = wedged and (turns or not self._moved(now, 1.5))
            self.wedged_since = (now if self.wedged_since is None else self.wedged_since) if wedged else None
            not_yet = wedged and now - self.wedged_since < self.limits.wedged_for and not (spinning or run_up or at_once)
            wedged = wedged or clear and stands(self.limits.wedged_for)
            if spot is None or not allowed or not (spinning or wedged or run_up or stands(self.limits.stuck_after) and spot.in_a_door):
                self.why = "it need not" if allowed else "it may not"
                return None
            if self.in_vain and not spinning and not stands(patience):
                self.why = "the L2 takes its time to let it go on"
                return None
            as_it_was, already = (self.track, self.place, self.door), 0.0
            if not spot.fresh and not spot.between_the_posts and waits is not None and now - waits >= SEES_IT_BY and on_map is not None:
                # That door lies behind it. It had taken the edge of a table beyond for a handle, so the door seemed to last until 1.4 m behind the
                # wall. There the L2 held it beside the table, and it waited for ever for the door to be measured afresh (home w3_3, 2026-12-30).
                spot, self.waits = replace(on_the_floor((*spot.door.world(*spot.pose[:2]), spot.door.yaw + spot.pose[2]), self.limits), most=spot.most), waits
                self._seen_from(spot)
            if wedged and on_map is not None and (spot.place is None or len(self.track) < 3):       # it has not navigated on this way
                spot = on_the_floor((*spot.door.world(*spot.pose[:2]), spot.door.yaw + spot.pose[2]), self.limits)
                self._seen_from(spot)
                way, gone_back = self._driven_there(on_map)
                if len(way) > 1:
                    self.track, already = way, gone_back
            here, tried = self._tried(spot)
            if now - self.track[-1][0] > self.limits.back_age and not wedged or tried >= self.limits.back_tries:
                self.why = "it has tried that often enough here" if tried >= self.limits.back_tries else "it came here too long ago"
                return None
            if not spot.fresh:
                self.waits, self.why = now if waits is None else waits, "the door has not been measured afresh"
                return None
            # A short way back (DoorPath.spot) did not help: beside a handle that it saw too late, 9 cm were not enough to move over.
            self.most = max(0.0, min(self.limits.back if tried else spot.most, self.limits.back - already))
            self.runs_up = run_up > 0.0 and not spinning
            if self.runs_up:
                self.most = min(self.most, run_up / self.limits.back_enough)
            elif wedged and not spinning and turns_round is not None and self.limits.back_to_turn > self.limits.back:
                self.most = max(self.most, self._to_where_it_turns(spot, self.limits.back_to_turn - already, turns_round))
            self.stuck_at, self.gone, self.rolled, self.rolls_since, self.wedged = now, 0.0, 0.0, now, (wedged or self.runs_up) and not spinning
            # A few centimetres were left of its 30. The controller calls the goal reached 15 cm before the end, so it stood, and tried them eight times
            # (home w6_3, whole software, GitHub, 2026-12-30).
            least = RATHER_ON if self.in_vain else self.limits.back_least
            short, self.straight = len(way := self._way(spot)) < 2 or self._length(way) < least, False
            # Between posts as well. In front of the leaf it had turned by 22 degrees on the spot, went back so askew, and came round onto its way beside
            # the handle, which only the L2 sees (whole software, GitHub, 2026-12-31).
            first = None if short or spinning or self.in_vain % 2 else self._takes_back(spot, free)
            if not (short or (goes := first is not None or self._free(way, spot, free))):
                way = self._straight(way, spot)
                self.straight = goes = self._length(way) >= least and self._free(way, spot, free)
            if short or not goes:
                self.stuck_at, self.why = None, "there it would come closer to something" if not short else (
                    "what is left of its way back has not helped" if self.in_vain and len(way) > 1 else "it knows no way back")
                return None
            self.most = min(self.most, self._length(way)) if self.straight else self.most
            self.comes_near, self.off_at_first = not spot.between_the_posts, (math.inf, math.inf)
            self._nearer()
            self.turn_to = first if first is not None else (None if self.straight or spot.between_the_posts or spinning or self._lies_behind(spot) else
                                                            spot.door.yaw + self.track[-1][3])
            if self.turn_to is not None and not self._free(np.array([[*here[0], self.turn_to]]), spot, free):
                self.stuck_at = self.turn_to = None
                self.why = "it cannot turn to where it came from"
                return None
            self.turned = now, math.inf
            if not_yet:
                # Somebody who stands in front may just be leaving. Until then it stands: turned as far as the motion gate let it, 39 degrees in
                # four seconds, it was too askew to its way to go back, and stood there for good (calculated drive, 2026-12-25).
                self.stuck_at, self.turn_to, self.stands_by, self.why = None, None, True, "it soon will"
                self.track, self.place, self.door = as_it_was
                return None
            # Beside furniture the L2 let it go back only as its last commands had led there. The last one had been the beginning of a turn, by half
            # a degree. The motion gate looks a second ahead and saw no room to take that back: "went back 0 cm", again and again until the order
            # ended (full hands, whole software, 2026-12-29). The L2 follows for 60 s after the robot has come there.
            self.steered = not self.wedged or free is not None and now - self.track[-1][0] < STEERS_FOR
            if not self.steered and self.told_right < self.most:
                self.most = self.told_right
                if self.most < self.limits.back_least:
                    self.stuck_at, self.turn_to, self.why = None, None, "nobody steers it back any more, and what the L2 remembers is no longer its way"
                    return None
            self.waits = None
            self.tries.append(here)
            return way
        way = self._way(spot) if spot is not None else np.empty((0, 3))
        if self.steered and self.turn_to is None and self.rolled > 0.005 and self.off[1] > TOLD_RIGHT:
            # Without a word of this program the L2 drives its own commands backwards. It takes back what the robot is steered back here by distance, and so
            # it had lost a turn of 14 degrees on the spot that the robot had not taken back. Two minutes later it went back 18 cm straight on past its
            # way, with an arm against the corner of a wall (home w1_4, whole software, GitHub, 2026-12-30).
            self.told_right = 0.0
        way = self._straight(way, spot) if self.straight and len(way) > 1 else way
        if self.turn_to is not None and spot is not None:
            left = abs(math.remainder(self.turn_to - spot.door.yaw - spot.pose[2], 2.0 * math.pi))
            if left > 0.13 and len(way) > 1:
                if left < self.turned[1] - 0.05 and self.rolled < ON_THE_SPOT:
                    self.turned = now, left
                elif now - self.turned[0] > 6.0 or self.rolled >= ON_THE_SPOT:             # held, by whatever it is, or it leaves: this try counts
                    self.stuck_at, self.turn_to, self.asked_since = None, None, self._on_again(now)
                    self.in_vain += 1
                    return None
                return way
            self.turn_to, self.stuck_at, self.rolls_since, self.off_at_first = None, now, now, (math.inf, math.inf)
            self._nearer()
        if spot is not None and not self._free(way, spot, free, 2.5):        # what stands there, or comes there, was not seen when it began
            self.stuck_at, self.stood, self.asked_since = None, False, self._on_again(now)
            return None
        if self.stood:                          # the gate is shut until the position has been put right
            self.rolls_since, self.off_at_first, self.comes_near = now, self.off, False
        if self.comes_near:
            self._nearer()
        self.astray = (self.off[0] > self.off_at_first[0] + self.limits.back_beside
                       or self.off[1] > self.off_at_first[1] + self.limits.back_askew)
        if (self.gone >= self.limits.back_enough * self.most or self.astray or len(way) < 2 or now - self.stuck_at > 20.0 + max(0.0, self.most - self.limits.back) / 0.03
                or self.stood and now - self.stuck_at > self.limits.back_after_spin
                or now - self.rolls_since > 3.0 and not self._moved(now, 3.0)):
            self.stuck_at, self.stood = None, False
            self.asked_since = self._on_again(now)          # so long as at first: 8 s ago it was here as well, going back
            if self.rolled >= 0.02:             # what lies further back is over; if it did not get away, the way is still there
                self.track = self._still_behind(now, spot)
            else:
                del self.tries[-1:]             # that was none: the L2 held it, for example. It may still go back three times
                self.in_vain += 1
            if spot is not None:
                self._remember(now, spot)
            return None
        return way

    def _on_again(self, now: float) -> float:
        """From then on it may try to get on: from the next answer on if it has rolled, for first it stands (``DoorPathNode._fit``)."""

        return now + STANDS_FIRST * (self.rolled >= 0.02)

    def _tried(self, spot: Spot) -> tuple:
        """(where it stands: (x, y) on the map, and of its door; how often it has gone back there on this drive)."""

        here = tuple(map(float, spot.door.world(*spot.pose[:2]))), spot.place
        return here, sum(math.dist(here[0], there) < 0.5 or None not in (spot.place, door) and math.dist(spot.place, door) < 0.5
                         for there, door in self.tries)

    def behind(self, now: float, spot: Optional[Spot], free: Optional[Callable] = None) -> np.ndarray:
        """(x, y, yaw) of the way that it has just come, in the frame of the path, from right behind it to ``Limits.back`` further back: from there it
        may begin anew. Empty: it knows none, has left it, may go back here only once more, or something stands there now."""

        nothing = np.empty((0, 3))
        if (spot is None or self.going or self.place != spot.place or len(self.track) < 2 or now - self.track[-1][0] > self.limits.back_age
                or self._tried(spot)[1] >= self.limits.back_tries - 1):
            return nothing
        before, self.most = (self.gone, self.most, self.off), spot.most
        way = self._way(spot)
        off, (self.gone, self.most, self.off) = self.off, before
        if off[0] > self.limits.back_beside or off[1] > math.radians(25.0) or len(way) < 2 or not self._free(way, spot, free):
            return nothing
        return way[1:]

    def _straight(self, way: np.ndarray, spot: Spot) -> np.ndarray:
        """The first piece of that way without a turn: straight back as the robot looks now, as far as it has just come there.

        It had come 14 cm to the footrest of a wheelchair, and looked 4 degrees past its way in the end. Turning onto that, the hand with the mug would have
        come nearer to the footrest, 2 cm away. So it stood for two minutes (home w4_3, whole software, GitHub, 2026-12-30). In 10 of 16 places where
        it said "there it would come closer to something" the way straight back was free (counter-check, round 8)."""

        (x, y), looks = map(float, spot.door.world(*spot.pose[:2])), spot.door.yaw + spot.pose[2]
        far = np.arange(0.0, min(self._length(way), STRAIGHT_BACK) + 1e-9, 0.02)
        back = np.column_stack([x - far * math.cos(looks), y - far * math.sin(looks), np.full(len(far), looks)])
        away = np.hypot(back[:, None, 0] - way[None, :, 0], back[:, None, 1] - way[None, :, 1])
        askew = np.abs(np.angle(np.exp(1j * (way[away.argmin(axis=1), 2] - looks))))
        there = (away.min(axis=1) < 0.03) & (askew < math.radians(8.0))
        return back if there.all() else back[:int(there.argmin())]

    def _free(self, way: np.ndarray, spot: Spot, free: Optional[Callable], seconds: float = math.inf) -> bool:
        """Is there room for the robot where it gets on its way back in so many seconds, or for the turn on the spot before that (one pose)?

        Beside a clothes horse, 2.7 cm from an arm, it turned while it went back, and touched it. Twice, and only the L2 saw the frame at the
        height of the arms (home of an independent agent, whole software, 2026-12-29). In a doorway it stood 25 degrees askew after a turn on a
        threshold: it came round while it went back, 14 cm beside the way on which it had come, and touched a table there (the same day).
        """

        if free is None or len(way) == 0:
            return True
        x, y = map(float, spot.door.world(*spot.pose[:2]))
        looks = spot.door.yaw + spot.pose[2]
        if len(way) == 1:
            turn = math.remainder(way[0, 2] - looks, 2.0 * math.pi)
            turned = looks + turn * np.linspace(0.0, 1.0, max(2, math.ceil(abs(turn) / 0.05) + 1))
            poses = np.stack([np.full(len(turned), x), np.full(len(turned), y), turned], axis=1)
            came = poses if self._has_just_turned(turn) else None
        else:
            poses = backwards((x, y, looks), way, seconds)
            came = way[[int((np.hypot(way[:, 0] - a, way[:, 1] - b) + 0.10 * np.abs(np.angle(np.exp(1j * (way[:, 2] - c))))).argmin()) for a, b, c in poses]]
        return bool(free(poses, spot.in_a_door, came))

    def _takes_back(self, spot: Spot, free: Optional[Callable]) -> Optional[float]:
        """Where it looks after it has taken back the turn that it has just made on this spot, rad. None: it has made none, or has no room for that.

        It had come past the handle of a pram, and then turned by 14 degrees. Now that handle stood 7 cm straight behind its arm. It tried to steer back
        round that, onto the way on which it had come, but the L2, which looks straight back, did not let it roll, seven times in a row (home
        w2_4, with a mug and a bottle, GitHub, 2026-12-30)."""

        x, y, looks = spot.pose
        came = next((yaw for _, a, b, yaw in reversed(self.track) if math.dist((a, b), (x, y)) > 0.008), looks)
        turn = math.remainder(came - looks, 2.0 * math.pi)
        if abs(turn) <= TAKES_BACK or not self._has_just_turned(turn):
            return None
        there, turned = np.array([[*map(float, spot.door.world(x, y)), spot.door.yaw + looks + turn]]), replace(spot, pose=(x, y, looks + turn))
        as_it_is = self.gone, self.off
        if self._free(there, spot, free) and self._free(self._way(turned), turned, free):
            return float(there[0, 2])
        self.gone, self.off = as_it_is
        return None

    def _has_just_turned(self, turn: float) -> bool:
        """Has it come through all of this turn on this spot, the other way round? Then it may take it back with as little room as it had.

        In a hall of 74 cm it turned by 24 degrees to the kitchen door, 3.0 cm from the post, and was not allowed the 3.1 cm on the way back out of
        that (home w1_4, whole software, 2026-12-30)."""

        angle, now = 0.0, self.wheels[-1] if self.wheels else None
        last = now
        for then in reversed(self.wheels):
            if math.dist(then[1:3], now[1:3]) > 0.03:
                break
            angle, last = angle + math.remainder(then[3] - last[3], 2.0 * math.pi), then
            if math.copysign(1.0, turn) * angle >= abs(turn) - 0.05:
                return True
        return False

    def turns_back(self, robot) -> Optional[np.ndarray]:
        """The path for the turn on the spot that comes before going back, or None. The controller turns the shorter way: never told more
        than 100 degrees at once."""

        if self.turn_to is None:
            return None
        yaw = robot[2] + max(-1.75, min(1.75, math.remainder(self.turn_to - robot[2], 2.0 * math.pi)))
        return np.array(robot[:2]) + np.arange(0.0, 0.41, 0.05)[:, None] * (math.cos(yaw), math.sin(yaw))

    def _lies_behind(self, spot: Spot) -> bool:
        """The last 10 cm of its way lie behind it, or it knows less than that.

        It had come along a sofa and turned round at the end, by 145 degrees. Its way lay ahead of it then. It could neither turn on, for a rear
        corner was 4 cm beside the sofa, nor go back on its way, tried that for ever, and stood there for good (GitHub, home 50, 2026-12-29).
        Now it first takes that turn back, which leads through the same places, and then its way lies behind it.
        """

        (x, y, yaw), run = spot.pose, 0.0
        for newer, older in zip(self.track[::-1], self.track[-2::-1]):
            run += math.dist(newer[1:3], older[1:3])
            if run >= 0.10:
                return (older[1] - x) * math.cos(yaw) + (older[2] - y) * math.sin(yaw) < -0.5 * math.dist(older[1:3], (x, y))
        return True

    def _nearer(self) -> None:
        """Further beside its way or more askew to it than usual only as long as it comes nearer to it.

        Beside a table it had turned by 32 degrees on the spot. So askew it went back 2 cm, gave up, and stood there for good (calculated
        drive, home 6, 2026-12-29). Between posts it must not begin like that.
        """

        beside = self.off[0] + 0.30 * (1.0 - math.cos(self.off[1])) + 0.01      # coming round it gets further beside its way: 0.17 rad/s at 5 cm/s
        now = max(0.0, beside - self.limits.back_beside), max(0.0, self.off[1] + 0.05 - self.limits.back_askew)
        self.off_at_first = tuple(map(min, self.off_at_first, now)) if self.comes_near else (0.0, 0.0)

    def _driven_there(self, on_map: tuple) -> tuple:
        """(the way that the wheels tell, on the map, as far as it led forwards; m that it has already gone back on it).

        Also a way on which somebody has driven the robot. Turns on the spot at its end do not count as long as the robot still looks along it.
        Nor do the pieces that it has gone back and driven once more. After three tries at a door it knew the last 6 cm of its way, "no way back", and
        stood there for good, for three orders, 2 cm beside the post (home w4_2, whole software, GitHub, 2026-12-30).
        """

        way, run, already, again = [], 0.0, 0.0, False
        for t, *pose in reversed(self.wheels):
            if way:
                x, y, yaw = way[-1][1:]
                ahead, aside = (x - pose[0]) * math.cos(pose[2]) + (y - pose[1]) * math.sin(pose[2]), math.dist((x, y), pose[:2])
                beside = abs((y - pose[1]) * math.cos(pose[2]) - (x - pose[0]) * math.sin(pose[2]))
                along = abs(math.remainder(yaw - pose[2], 2.0 * math.pi)) < 0.8 or aside <= self.limits.back
                if ahead < -0.004 and aside <= self.furthest and along and (len(way) == 1 or beside < BESIDE_ITS_TRACK):
                    already, again = max(already, -ahead) if len(way) == 1 else already, True      # there it has just been, and gone back
                    continue
                if aside > 0.10 or aside > 0.004 and ahead < 0.7 * aside and not (again and beside < BESIDE_ITS_TRACK):
                    break                               # it was pushed, or came backwards
                again = False
                run += aside
                if aside < 0.004:
                    continue
            way.append((t, *pose))
            if run > self.furthest + 0.10:
                break
        if len(way) > 1 and abs(math.remainder(way[0][3] - way[1][3], 2.0 * math.pi)) > 0.10:
            way[0] = *way[0][:3], way[1][3]             # it has turned there on the spot, and had come looking elsewhere
        c, s = math.cos(on_map[2]), math.sin(on_map[2])
        return [(t, on_map[0] + c * x - s * y, on_map[1] + s * x + c * y, on_map[2] + yaw) for t, x, y, yaw in reversed(way)][::-3][::-1], already

    def further_back(self, on_map: tuple) -> Optional[tuple]:
        """(x, y, yaw) on the map, ``Limits.back`` behind the robot on the way that its wheels tell. None: it knows less than 10 cm of it.

        From there the planner may find a way when it finds none from here: with the nose at a wall the axle lies where no robot can be.
        """

        way, already = self._driven_there(on_map)
        run, there, way = 0.0, None, way[::-1]
        for newer, older in zip(way, way[1:]):
            if run + math.dist(newer[1:3], older[1:3]) > min(self.limits.back, self.furthest - already) + 0.001:
                break
            run, there = run + math.dist(newer[1:3], older[1:3]), older[1:]
        return there if run >= 0.10 else None

    @property
    def furthest(self) -> float:
        """So far behind the place where it was stuck first it ever goes, m."""

        return max(self.limits.back, self.limits.back_to_turn)

    def _to_where_it_turns(self, spot: Spot, most: float, turns_round: Callable) -> float:
        """m on its way back to the next place where it can turn round, and what it takes to get there (``back_enough``). 0: there is none so near."""

        as_it_was, self.most = (self.most, self.gone, self.off), max(0.0, most)
        way = self._way(spot)
        self.most, self.gone, self.off = as_it_was
        there = np.flatnonzero(turns_round(way)) if len(way) > 1 else ()
        if len(there) == 0:
            return 0.0
        return min(max(0.0, most), (self._length(way[:there[0] + 1]) + 0.02) / self.limits.back_enough)

    def _still_behind(self, now: float, spot: Optional[Spot]) -> List[tuple]:
        """What lies between here and ``Limits.back`` behind the place where it was stuck.

        It went back 3 cm, the motion gate held it for a moment, and it forgot the other 27. From then on it knew no way back, and stood
        there for good, 1 cm beside a wall (home w4_2, whole software, GitHub, 2026-12-30).
        """

        if self.astray or len(self.track) < 2 or self.gone >= self.limits.back_enough * self.furthest:
            return []                                   # it has left that way, or has gone as far as it may
        far = np.r_[0.0, np.cumsum([math.dist(a[1:3], b[1:3]) for a, b in zip(self.track[:0:-1], self.track[-2::-1])])][::-1]     # of each from its end
        here = self.gone if spot is None else float(far[int(np.argmin([math.dist(p[1:3], spot.pose[:2]) for p in self.track]))])
        return [p for p, run in zip(self.track, far) if here + 0.01 < run <= self.furthest and now - p[0] <= self.limits.back_age]

    def _ends_here(self, spot: Spot) -> List[tuple]:
        """The same way, but it ends where the robot is said to be now: its wheels have turned on, it has not moved.

        Its direction stays. At a door the posts tell it; elsewhere the localization did before the wheels spun, and it is
        put right before the gate opens again. When the way was turned along with the robot, which the caught casters had
        turned by 9 degrees, it went back askew, against an open door (simulation, 2026-12-23).
        """

        _, a, b, _ = self.track[-1]
        along, across = spot.pose[0] - a, spot.pose[1] - b if spot.place is None else 0.0
        return [(t, x + along, y + across, yaw) for t, x, y, yaw in self.track]

    def _seen_from(self, spot: Spot) -> None:
        """It has come to a door or left one: the same way, but in the frame of that door or of the map."""

        if self.place != spot.place:
            self.track = [(t, *map(float, spot.door.local([self.door.world(a, b)])[0]), yaw + self.door.yaw - spot.door.yaw)
                          for t, a, b, yaw in self.track]
        self.place, self.door = spot.place, spot.door

    def _remember(self, now: float, spot: Spot) -> None:
        if self.track and math.dist(self.track[-1][1:3], spot.pose[:2]) > 0.30:
            self.track = []                     # carried, driven by hand, or found again somewhere else: it did not come that way
        if self.track and not self._rolled(self.track[-1][0]):
            # Turning on the spot is no way, and neither is the noise of standing still. A way that begins here begins as the
            # robot looks when it leaves: with the direction from before the turn it seemed askew to its own way, and it
            # stopped going back after 12 cm, too near to a handle to move over (calculated drive, 2026-12-24).
            if len(self.track) == 1:
                self.track = [(self.track[0][0], *spot.pose)]
            return
        if self.track and math.dist(self.track[-1][1:3], spot.pose[:2]) < 0.03:
            return
        self.track = [*self.track[-99:], (now, *spot.pose)]

    def _rolled(self, since: float) -> bool:
        """Have the wheels carried it more than 2 cm since then? Turning on the spot they do not."""

        then = next((p for p in reversed(self.wheels) if p[0] <= since), None)
        return then is None or math.hypot(self.wheels[-1][1] - then[1], self.wheels[-1][2] - then[2]) > 0.02

    @staticmethod
    def _length(way: np.ndarray) -> float:
        return float(np.hypot(*np.diff(way[:, :2], axis=0).T).sum())

    def _way(self, spot: Spot) -> np.ndarray:
        """From here back to ``most`` behind the place where it was stuck."""

        track = np.array([p[1:] for p in reversed(self.track)])
        track[:, 2] = np.unwrap(track[:, 2])
        # One measurement is off by half a centimetre: the mean of up to five, symmetric, so that the ends stay.
        wide, first = np.minimum(np.minimum(np.arange(len(track)), np.arange(len(track))[::-1]), 2), int(spot.place is not None)
        track[:, first:] = [track[i - w:i + w + 1, first:].mean(axis=0) for i, w in enumerate(wide)]
        run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(track[:, :2], axis=0).T))]
        at = np.arange(0.0, min(self.most, run[-1]) + 1e-9, 0.02)
        way = np.column_stack([np.interp(at, run, track[:, i]) for i in range(3)])
        nearest = int(np.hypot(way[:, 0] - spot.pose[0], way[:, 1] - spot.pose[1]).argmin())
        self.gone = float(at[nearest])
        x, y, yaw = way[nearest]
        self.off = (abs((spot.pose[1] - y) * math.cos(yaw) - (spot.pose[0] - x) * math.sin(yaw)),
                    abs(math.remainder(spot.pose[2] - yaw, 2.0 * math.pi)))
        way = np.vstack([spot.pose, way[nearest + 1:]])
        return np.array([(*spot.door.world(along, across), spot.door.yaw + yaw) for along, across, yaw in way])

    @property
    def going(self) -> bool:
        return self.stuck_at is not None

    def stands(self, now: float, seconds: float) -> bool:
        """It has been asked for so long on this drive, and has not moved."""

        return self.asked_since is not None and now - self.asked_since >= seconds and not self._moved(now, seconds)

    def is_held(self, now: float, seconds: float) -> bool:
        """The same, and it was told to go on all the time.

        It had turned round in front of a bathroom door and stood for 4.4 s until the L2 had looked beside it. As soon as the way led on, that counted as
        being held: it turned all the way back and went back 28 cm, to where it could neither turn nor go on, and the order failed (long drive "runde",
        GitHub, 2027-01-02). On a faster computer those looks take less than 4 s."""

        return self.led_on_since is not None and now - self.led_on_since >= seconds and self.stands(now, seconds)

    def stood_for(self, now: float) -> float:
        """Whole seconds of that, 4 at most: then it goes back (``Limits.wedged_for``). None while it moves.

        Beside the handle of a door it had turned onto its path by itself, and was rolling again for half a second. In that second it had come less than
        3 cm, which counted as held: it left its way past the handle for the short one of ``DoorPath._rolls_on``. That bent away too early, and there
        the gate held it indeed, until the order failed (long drive "nothalt", GitHub, 2027-01-01)."""

        if self.wheels and now - self.wheels[-1][0] < MOVES:
            return 0.0
        return next((seconds for seconds in (4.0, 3.0, 2.0, 1.0) if self.is_held(now, seconds)), 0.0)

    def soon(self, now: float) -> bool:
        """It will go back as soon as the door is measured afresh. Not for ever: turning on, it may never be."""

        return self.waits is not None and now - self.waits < SEES_IT_BY


@dataclass(frozen=True)
class Margin:
    """How close the robot may come at its sides until the next answer, wherever it is then (contracts/ros/motion-gate.md).

    Nothing that is worked out meanwhile changes it, so it can be told all the time. While it was told only between two answers and a slow
    computer took half a second for one, the motion gate fell back to its usual 3 cm in the middle of a door 68 cm wide and shut 25 times,
    until the mission gave up (GitHub, 2026-12-25).
    """

    doors: Tuple[Tuple[Door, Lane, float, float, float], ...]   # the narrow ones ahead: as measured, the line through it, along that from where to where,
    #                                                             and how deep its posts are
    creeps: bool                        # beside a wall or furniture, at 0.05 m/s at most
    back: bool                          # it goes back on the way it has just come. However askew it is then, it comes no closer to anything
    #                                     than it has already been; with the usual margin it was wedged in at 31 degrees (simulation, 2026-12-24)
    limits: Limits
    way: Optional[np.ndarray] = None    # the rest of a way of its own (DoorPath.way)
    even: Tuple[Door, ...] = ()         # those of the doors that have no threshold, as its wheels have felt: nothing leans it there

    def on_its_way(self, robot) -> Optional[float]:
        """``Limits.own_way`` while the robot is on a way of its own, None everywhere else, or if that is what holds anyway."""

        if self.way is None or self.limits.own_way >= self.limits.margin or len(self.way) == 0:
            return None
        off = np.hypot(self.way[:, 0] - robot[0], self.way[:, 1] - robot[1])
        turned = np.abs(np.angle(np.exp(1j * (self.way[:, 2] - robot[2]))))
        k = int((off + 0.10 * turned).argmin())
        return self.limits.own_way if off[k] < 0.045 and turned[k] < math.radians(14.0) else None

    def leans(self, robot) -> bool:
        """It is about to leave a threshold askew, or may be, and will lean: what ``in_a_door`` says then has to be free before it drives on."""

        return self._beside(robot)[1]

    def in_a_door(self, robot) -> Optional[float]:
        """Only on the measured line through a narrow door, None everywhere else. The motion gate decides whether it follows."""

        return self._beside(robot)[0]

    def _beside(self, robot) -> Tuple[Optional[float], bool]:

        for seen, lane, begins, ends, deep in self.doors:
            along, across = lane.door.local([robot[:2]])[0]
            # On the bend round a handle it may be on the line, on the axis of the door, or anywhere between, and look
            # along one of them: a threshold turns it straight again, and then it has to get back to the line beside the leaf.
            turned, bend, aside = math.remainder(robot[2] - lane.door.yaw, 2.0 * math.pi), lane.slope(along), float(lane.across(along))
            right, left = min(0.0, bend) - self.limits.askew, max(0.0, bend) + self.limits.askew
            if self.limits.over_from < along < lane.handle_behind:          # there it moves over as steeply as it may (to_the_side)
                most = self.limits.steepest + self.limits.turns_over
                right, left = (right, max(left, most)) if lane.behind > 0.0 else (min(right, -most), left)
            straight = right < turned < left or self.back and abs(turned) < math.radians(45.0)
            room = seen.width / 2 - self.limits.half_width + 0.01
            if begins < along < ends and min(0.0, aside) - room < across < max(0.0, aside) + room and straight:
                margin = self.limits.side_tight if seen.width < self.limits.tight else self.limits.side
                # Askew, one drive wheel leaves a threshold before the other, and the robot leans to the side on which its arms swing out.
                leans = self.limits.leans * min(1.0, abs(turned) / LEANS_ALL) if -0.05 < along - deep < 0.03 and not self.back else 0.0
                return max(margin, leans), leans > margin and seen not in self.even
        return None, False

    def at(self, robot) -> Optional[float]:
        """What the motion gate and the L2 are told: ``in_a_door``, or the full 3 cm while the robot manoeuvres at 0.05 m/s at most.

        That is no more than the motion gate allows anyway. But then the L2 leaves to it what the small LiDAR sees (PROTECTION.md of
        homemy_l2, owner decision 2026-12-25), instead of holding the robot a second time for the same wall.
        """

        margin = self.in_a_door(robot)
        margin = self.on_its_way(robot) if margin is None else margin
        return self.limits.margin if margin is None and (self.creeps or self.back) else margin


class DoorPath:
    """Keeps the doors of the present path and what the LiDAR has measured of them."""

    def __init__(self, walls: np.ndarray, half_cell: float, limits: Limits = Limits()) -> None:
        self.walls, self.half_cell, self.limits = np.asarray(walls, dtype=float).reshape(-1, 2), half_cell, limits
        self.planned, self.path, self.last, self.passages = None, None, None, []    # the planner's path, the same from in front of the door
        self.asked: List[float] = []            # when it asked for a new one because something stands beside it
        self.made = None                                # the last path where it was worked out: since then put_right may have moved it
        self.fine, self.at = None, 0                    # the path in steps of 5 cm, and how far the robot has come on it
        self.precise, self.inside, self.over, self.waiting = False, False, False, ""
        self.creeps = False                             # beside a wall or furniture, at 0.05 m/s at most: here it manoeuvres
        self.clear = False                              # beside something it has room to go on, by its own reckoning
        self.turns = False                              # and for that it first has to turn on the spot
        self.waits_at: Optional[Passage] = None         # the door that it waits for
        self.too_late = False                           # to move over in front of the handle: only back leads on
        self.over_for = 0.0                             # m straight on until it may steer again, while ``over``
        self.faced: Optional[tuple] = None              # ((x, y), looks) in front of a door in which no line fits from there (_stands_before)
        self.feels = False                              # its drive wheels tell every edge that they climb (homemy_state_estimation, floor_edge_core) ...
        self.sills: List[tuple] = []                    # ... (a door as it goes through it, [where they did, m behind the face of the wall])
        self.handles: List[tuple] = []                  # (door, its juts, thickness of the wall) where it has driven through or up to
        self.behind: List[Passage] = []                 # measured doors of earlier paths: their handles are still there
        self.with_l2 = False                            # look_beside comes regularly: in front of a door the robot waits for it
        self.looking = 0                                # so many answers in a row it has stood and waited for the L2 to look at a door ...
        self.stood_at: Optional[tuple] = None           # ... there
        self.still, self.still_at = 0, None             # so many answers in a row it has not moved at all, nor turned; since then it stands there
        self.renew = False                              # the last path was made before the threshold turned the robot
        self.steady: Optional[np.ndarray] = None        # the scan with less noise, for the room beside the outline (calm_scan.with_neighbours)
        self.alone = np.empty((0, 2))                   # what only the L2 sees or has seen near it: beside that it wants room to turn (_may_turn)
        self.came: Optional[np.ndarray] = None          # poses of the way that it has just come and may go back on (WayBack.behind)
        self.run_up = 0.0                               # so far back on that a way begins that leads on, m; until it has gone there it stands
        self.shut: List[tuple] = []                     # ((x, y), (x, y)) across the narrow places that it leaves alone in this drive
        self.by_choice: List[tuple] = []                # those of them where it would get through: the way round is only a little longer
        self.needed: List[tuple] = []                   # and those where in the end no other way led to this goal: it does not leave them alone again
        self.given_up: List[tuple] = []                 # and those where it did not get through again and again: they stay closed for this goal (gives_up)
        self.lines: List[tuple] = []                    # the last ones that it has drawn into the map
        self.floor: Optional[Floor] = None              # where the map shows free floor; without it every way is the only one
        self.rooms: List[np.ndarray] = []               # outlines of the rooms that are drawn on the map (is_a_door)
        self.edges = np.empty((0, 2))                   # what the L2 sees near the robot a little in front of what the scan shows (look_near)
        self.near_views: List[np.ndarray] = []          # the same in the last three clouds: only what two of them show counts
        self.low: List[List[Gap]] = []                  # narrow places that only the L2 shows, each with its last views ...
        self.unseen: List[int] = []                     # ... and how many looks since
        self.gap: Optional[Gap] = None                  # the one that the last path goes through ...
        self.gap_from: Optional[float] = None           # ... and where its straight run begins
        self.off: Optional[np.ndarray] = None           # poses out of a place where there is no room to turn (way_off.py) ...
        self.off_at = 0                                 # ... and how far the robot has come on them
        self.way: Optional[np.ndarray] = None           # poses through a tight place, for the true outline (true_shape.py) ...
        self.way_at, self.way_keeps = 0, 0.0            # ... how far the robot has come on them, and what stays free beside it there
        self.was_on: Optional[tuple] = None             # (the last of them, also after it was lost, what stayed free there)
        self.then = np.empty((0, 2))                    # the path that it takes again behind its own way
        self.since_new = 0                              # so many answers ago it was looked for: a search takes half a second, and meanwhile it drives on
        self.lost = False                               # it was not at the end of them, and now they are not free, or the robot is beside them
        self.turns_at: Optional[int] = None             # the pose on that way where this piece ends, and it turns on the spot next
        self.outwards: Optional[np.ndarray] = None      # that way, if it only leads out of here, to a place where it can turn round ...
        self.only_out = False                           # the present path only leads out of here, too: nobody knows how to go on from its end
        self.outside = False                            # ... it has just come there: whoever plans is asked for the way from there ...
        self.left_from: List[tuple] = []                # ... and from these places it has left like that on this drive
        self.none_from: Optional[tuple] = None          # (x, y, yaw) from which it has found no such way, and for how many answers it does not search again
        self.around = np.empty((0, 2))                  # everything that stands around the robot as far as anybody knows
        self.told_to, self.told_for = 0, 0              # 1 it was told to turn left, -1 right, and for how many answers it has stood there like that
        self.turned_there = False                       # so far that it does so on the spot
        self.held: List[tuple] = []                     # (x, y, yaw, (side, m), for how many answers more): there it did not get round to that side
        self.spun: List[tuple] = []                     # and here its wheels spun while it turned (tries_otherwise)
        self.rolled_on: List[tuple] = []                # and from here it has rolled straight on past a leaf that held it (_rolls_on) ...
        self.rolls, self.straight_way = False, None     # ... which it has begun with this answer; and its way then
        self.stood_for = 0.0                            # s that it has not moved although it is on its way (WayBack.stood_for)
        self.begins_otherwise = False
        self.waits_for_data = False                     # or for the localization: then nothing stands in its way
        self.things: Optional[tuple] = None             # (what stands around the robot, where that stands): of the last answer
        self.certain: Optional[Things] = None           # the same without the handles that are only supposed on the leaf of a measured door
        self.others: Optional[Things] = None            # what of it only the L2 shows or has shown, without the handles of the doors
        self.before = np.empty((0, 2))                  # what the L2 has shown where it cannot look now (seen_before.py)
        self.looked: Optional[tuple] = None             # (from where it found no way for its outline, so many answers it does not search again)
        self.no_way: Optional[tuple] = None             # (the two things between which the path does not fit, how often it has found that)
        self.left_alone: Optional[float] = None         # m: so wide is the narrow place that it has just closed for whoever plans ...
        self.waits_since: Optional[tuple] = None        # (the narrow place in front of which it waits, where it stands there, for so many answers)
        self.width_left = 0.0                           # ... and the last one of which it has told (``leaves_alone``)
        self.wedged = False                             # nothing leads out of there forwards: only back on its own way
        self.turns_behind: Optional[tuple] = None       # (door, along): it goes on through that one first, to turn round from there on

    def is_a_door(self, gap: Door) -> bool:
        """Or only a gap between furniture? There the owner has allowed nothing less than 3 cm."""

        joins = joins_two_rooms(gap, self.rooms)
        return in_a_wall(gap, self.walls, self.floor) if joins is None else joins

    def knows_rooms(self, outlines: List[np.ndarray]) -> None:
        """The rooms as they are drawn on this map now."""

        self.rooms = outlines
        for p in self.passages:
            p.real = self.is_a_door(p.door)

    def other_walls(self, walls: np.ndarray) -> None:
        """Something of the map is gone, or back again (gone.py). The robot goes on from where it is: only the doors that it has not measured yet
        are looked for anew on the same path. What the LiDAR has measured stays, whatever the map says, and so does what lies behind."""

        self.walls = self._without_lines(np.asarray(walls, dtype=float).reshape(-1, 2))
        for p in self.passages:
            p.detour = None
        if self.path is None:
            return
        known, before = [p for p in self.passages if p.passed or p.seen is not None], self.passages
        ahead = [d for d in doors_on(self.path, self.walls, self.half_cell, self.limits) if apart(d, *(p.door for p in known))]
        self.passages = known + [next((p for p in before if p.door == d), None) or Passage(d, cell=2 * self.half_cell, out=self._remembered(d),
                                                                                                   real=self.is_a_door(d)) for d in ahead]
        self.passages.sort(key=lambda p: int(np.hypot(*(self.fine - (p.door.x, p.door.y)).T).argmin()))
        self.renew = self.renew or [id(p) for p in self.passages] != [id(p) for p in before]

    def set_path(self, path, robot=None, scan: Optional[np.ndarray] = None) -> None:
        path = np.asarray(path, dtype=float).reshape(-1, 2)
        if self.planned is not None and np.array_equal(self.planned, path):
            # The same path once more, and the robot is back at its beginning, driven there by hand: all doors lie ahead again.
            if robot is None or not any(p.passed for p in self.passages) or math.dist(robot[:2], path[0]) > 0.30:
                return
        if self.planned is None or math.dist(self.planned[-1], path[-1]) > 0.5:
            self.needed = []                            # to another goal another way may do
        known, self.planned, self.path, self.last, self.passages = self.passages, path, path, None, []
        for k in known:
            if k.seen is not None:
                self.behind = [b for b in self.behind if not is_one_door(b, k)][-20:] + [k]
            if k.seen is not None and (out := k.beside(self.limits)):
                self.handles = [h for h in self.handles if math.hypot(h[0].x - k.door.x, h[0].y - k.door.y) > 0.3][-20:]
                self.handles.append((k.door, out, k.far()))
        for k in known:                                 # planned anew while the robot is in the door: the path begins behind the wall
            door = k.seen or k.door
            q = door.local(path[[0, min(6, len(path) - 1)]])
            if (not k.passed and 0.0 <= q[0, 0] < k.after and abs(q[0, 1]) < 0.10 and q[1, 0] > q[0, 0] and not self._leads_back(path, door)
                    and not self._comes_out_backwards(door, robot, scan, known)):
                self.path = np.vstack([door.world(-0.30), door.world(-0.05), path])
        if self.path is path and robot is not None and len(robot) > 2 and scan is not None:
            self.path = self._from_in_front(path, robot, scan, [k.door for k in known if k.seen is not None])
        self.turns_behind = None
        if robot is not None and len(robot) > 2 and scan is not None and (through := self._on_through(path, robot, scan, known)) is not None:
            self.path, self.turns_behind = through
        self.fine, self.at = resample(self.path, self.limits.step), 0
        for door in doors_on(self.path, self.walls, self.half_cell, self.limits):
            if self._comes_out_backwards(door, robot, scan, known):
                continue
            same = next((k for k in known if k.seen is not None and math.hypot(k.door.x - door.x, k.door.y - door.y) < 0.3
                         and math.cos(k.door.yaw - door.yaw) > 0.9), Passage(door))
            self.passages.append(Passage(door, same.seen, cell=2 * self.half_cell, picture=same.picture, back=same.back, scene=same.scene,
                                         out=same.out or self._remembered(door), wide=same.wide, frame=same.frame,
                                         real=self.is_a_door(door),
                                         **({} if same.passed else dict(looked=same.looked, glanced=same.glanced, careful=same.careful, stuck=same.stuck, tried=same.tried,
                                                                          detour=same.detour))))
        self.behind = [b for b in self.behind if not any(p.seen is not None and is_one_door(b, p) for p in self.passages)]

    def _from_in_front(self, path: np.ndarray, robot, scan: np.ndarray, known: List[Door]) -> np.ndarray:
        """The path from in front of the narrow door in which the robot stands, if that is not one of the measured ones: this program has
        just started, or somebody has driven the robot there.

        A path that begins behind the wall leads through no door. So none was measured, no margin was told, and the motion gate held the
        robot between the posts until the mission gave up (whole software, 2026-12-26).
        It stands in it only if the LiDAR sees a door there that it fits through, it looks along it, and has a post or the leaf at its side.
        With its back to the kitchen table, 0.5 m away, it took the gap between the legs for a door, too narrow for it, and waited until
        the mission gave up (1 of 40 calculated drives, 2026-12-26).
        """

        ahead = path[min(6, len(path) - 1)] - path[0]
        for yaw in (math.atan2(ahead[1], ahead[0]), robot[2]):
            back = path[0] - np.arange(0.70, 0.02, -self.limits.step)[:, None] * (math.cos(yaw), math.sin(yaw))
            for door in doors_on(np.vstack([back, path[:40]]), self.walls, self.half_cell, self.limits):
                (along, across), (further, _) = door.local(path[[0, min(6, len(path) - 1)]])
                # The map knows the middle of the wall, and the path has to begin in front of its front: up to there it counts as in it.
                if (not -0.15 <= along < 0.60 or abs(across) > 0.15 or further <= along or self._leads_back(path, door) or math.cos(robot[2] - door.yaw) < 0.8
                        or not Passage(door, cell=2 * self.half_cell).narrow(self.limits)
                        or any(math.dist((door.x, door.y), (k.x, k.y)) < 0.3 for k in known)):
                    continue
                seen = measure(door, scan, self.limits, straight=True)
                if seen is None or seen.width < self.limits.narrowest:
                    continue
                q = np.abs(seen.local(scan) - (seen.local([robot[:2]])[0, 0], 0.0))
                if np.any((q[:, 0] < 0.35) & (np.abs(q[:, 1] - seen.width / 2) < 0.10)):
                    return np.vstack([door.world(-0.50), door.world(-0.25), path])
        return path

    def _on_through(self, path: np.ndarray, robot, scan: np.ndarray, known: List[Passage]) -> Optional[tuple]:
        """(path, (door, along)): on through the narrow door in which the robot is, to where it may turn, and from there on it is behind it.
        None unless the path leads back out of that door and there is no room here to turn round.

        Somebody had stopped it between the posts and sent it back to where it came from. No path in that direction knows the door, the
        motion gate held the robot, and it stood there until the mission gave up (7 of 30 calculated drives, stopped 8 to 37 cm behind the
        front of the wall, 2026-12-26). Backwards it may go 30 cm, and from there that is not enough.
        """

        if self._can_turn_round(robot, scan, known):
            return None
        way = resample(path, self.limits.step)
        for k in known:
            if k.passed or k.seen is None or not k.narrow(self.limits):
                continue
            along, across = map(float, k.seen.local([robot[:2]])[0])
            before = max([jut.end + self.limits.arms[1] for (where, _), jut in k.beside(self.limits).items() if where < 0], default=0.0)
            # Between the posts, or beside the handle of a leaf in front of them. Else it finds a way to turn by itself (way_off.py).
            if not (k.holds_the_arms(robot, self.limits) or -before < along <= 0.0 and abs(across) < 0.25) or math.cos(robot[2] - k.seen.yaw) < 0.7:
                continue
            # Behind the front of the wall it comes back through the door. In front of it, it leads away at once.
            if crossing(way, k.seen) is not None or along > 0.0 and not self._leads_back(path, k.seen) or k.seen.local(way[:20])[:, 0].max() > max(along, 0.0) + 0.30:
                continue
            around = np.vstack([scan, self._handles_near(robot, scan), self.walls, jut_points(k.seen, k.beside(self.limits))])
            line = k.used if k.used is not None else Lane(k.seen)
            if along <= 0.05 and clearance(line.point(along - 0.28)[None], around) > SWEEP + KEEPS:
                continue                                # as far as it may go back there is room, and that is quicker (WayBack)
            free = k.far() + self.limits.swings                              # nearer to the posts it does not turn
            for there in np.arange(max(along, self.limits.after), self.limits.longest + 0.21, 0.05):
                if clearance(k.seen.world(there)[None], around) > SWEEP + KEEPS + 0.01:
                    # The controller calls a goal reached 0.15 m before it.
                    return np.array([k.seen.world(at) for at in (-0.50, -0.25, there + 0.15)]), (k.seen, free)
        return None

    def _comes_out_backwards(self, door: Door, robot, scan: Optional[np.ndarray], passages: List[Passage]) -> bool:
        """It stands in this door and looks against the way through it. So it does not drive through: it goes back out of it (WayBack), or on
        and turns behind it (_on_through).

        Stopped 5 cm behind the front of the wall and sent back, it was that near to the middle of it that the door counted as ahead or as
        behind for lack of a centimetre. Ahead, it was blocked, for there the robot cannot turn. It went back 24 cm all the same, then the
        door told it to go straight on over the threshold, back into it, and so for 5 minutes (whole software, GitHub, 2026-12-27).
        """

        if robot is None or len(robot) < 3 or scan is None or math.cos(robot[2] - door.yaw) > -0.7:
            return False
        along, across = map(float, door.local([robot[:2]])[0])
        return abs(across) < 0.25 and (0.0 < along < 0.60 or -0.30 < along <= 0.0 and not self._can_turn_round(robot, scan, passages))

    def _can_turn_round(self, robot, scan: np.ndarray, passages: List[Passage]) -> bool:
        """On the spot, past everything that the LiDARs see, and past the handles of these doors."""

        handles = [jut_points(p.seen, p.beside(self.limits)) for p in passages if p.seen is not None]
        return bool(clearance(np.array([robot[:2]], dtype=float), np.vstack([scan, self._handles_near(robot, scan), *handles])) > SWEEP + KEEPS)

    def _leads_back(self, path: np.ndarray, door: Door) -> bool:
        """The path comes back through this door. Then it is the way out that matters, and it begins in front of that.

        The robot stood at its goal, 1 m behind a door, and its next one lay behind the same door. The first 10 cm of the path led 2 cm deeper
        into the room, so it seemed to be on its way in still. The door was not found a second time in the other direction, and the robot
        followed the planner's path, which knows neither leaf nor handle, to the wall beside it (1 of 32 calculated drives, 2026-12-26).
        """

        return crossing(resample(path, self.limits.step)[::-1], door) is not None

    def _remembered(self, door: Door) -> dict:
        """The handles seen at this door earlier. They count at once."""

        for d, out, thick in self.handles:
            if math.hypot(d.x - door.x, d.y - door.y) < 0.3:
                return {key: replace(jut, views=self.limits.sure) for key, jut in as_it_goes_there(out, d, door, thick).items()}
        return {}

    def _is_the_last_word(self, p: Passage) -> None:
        """This door has just been measured: what an earlier way has measured of it, mostly from its other side, counts no longer.

        Nobody looks at that any more, but with every correction of the position it moves on along with the robot (``put_right``). When the robot had
        come back out of a bathroom and turned, it was 12 cm beside the door and 6 degrees askew. By that one its casters were still on the threshold
        46 cm behind it. So it turned square to it there, towards the handle, went back, and tried again, 13 times, until the order failed (long
        drive "tueren_probe_3", GitHub, 2027-01-01). Only what was seen on a leaf that stands wide open stays: where it turns beside that, the L2 does
        not show it any more.
        """

        for b in [b for b in self.behind if is_one_door(b, p)]:
            p.wide = {**as_it_goes_there(b.wide, b.door, p.door, b.far()), **p.wide}
        self.behind = [b for b in self.behind if not is_one_door(b, p)]

    def put_right(self, said, says) -> bool:
        """The localization puts the robot at says on the map, no longer at said (x, y, yaw). Did what it has measured go along?

        The robot has not moved for that, and neither have the doors. When its position leapt 6 cm aside between the posts,
        the door was looked for where it had been on the map and never found again: the L2 guarded the posts, nothing led back,
        and the way on counted as blocked until the mission gave up (simulation, 2026-12-24).
        After a larger leap it was not where it thought, and what it thinks to have measured there is worth nothing.
        """

        if math.dist(said[:2], says[:2]) > self.limits.max_shift or abs(math.remainder(says[2] - said[2], 2.0 * math.pi)) > self.limits.max_turn:
            return False
        for p in self.passages:
            p.seen = p.seen and door_carried(p.seen, said, says)
            p.used = p.used and replace(p.used, door=door_carried(p.used.door, said, says))
        for b in self.behind:
            if math.dist((b.seen.x, b.seen.y), said[:2]) < 2.0:
                b.seen = door_carried(b.seen, said, says)
        self.low = [[replace(v, **dict(zip("xy", map(float, carried([(v.x, v.y)], said, says)[0]))), yaw=v.yaw + says[2] - said[2]) for v in views]
                    for views in self.low]
        if self.last is not None and self.last is not self.path:
            self.last = carried(self.last, said, says)
        if self.off is not None:
            self.off = np.column_stack([carried(self.off[:, :2], said, says), self.off[:, 2] + says[2] - said[2]])
        # Its own way was found between things that it had measured, with 4 cm to spare. When it stayed where it was on the map, the position came
        # 3 cm aside and back again in a half-open door, and it lost the way three times and stood there (home w3_4, whole software, 2026-12-29).
        for way in {id(way): way for way in (self.way, self.was_on and self.was_on[0]) if way is not None}.values():
            way[:, :2], way[:, 2] = carried(way[:, :2], said, says), way[:, 2] + says[2] - said[2]
        return True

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
            p.fresh = False
            if p.passed or math.hypot(along, across) > 2.0:
                continue
            if turning and p.seen is not None and p.left_out < 2:
                p.left_out += 1
                continue
            before, further, tracked = p.seen, 0.0, along >= 0.0
            if along > 0.0 and len(p.picture) > 2:
                seen = follow(before, p.picture, scan, self.limits, robot)
                # Wheels that slip carry the position on while the robot stands. The back of the wall tells how deep it is.
                back = back_of_the_wall(seen, scan) if seen is not None and along > 0.05 else None
                if back is not None and p.back is None and back > 0.04 and along < self.limits.over_from:
                    p.back = back                       # before the casters reach a threshold
                if back is not None and p.back is not None and abs(back - p.back) > 0.02:
                    further = back - p.back
            else:
                # The leaf stands to the door as it did before, however the robot has moved since. In front of the door every view
                # adds what it tells of the direction; from between the posts it hardly sees the wall any more.
                now, yaw = follow(before, p.picture, scan, self.limits, robot) if before is not None and len(p.picture) > 5 else None, None
                if now is not None:
                    before, yaw, tracked = now, now.yaw, True
                    if along < -0.35:
                        near = scan[np.hypot(scan[:, 0] - now.x, scan[:, 1] - now.y) < 1.4]
                        turn, p.votes = axis(now, near, p.votes, math.remainder(p.door.yaw - now.yaw, 2.0 * math.pi))
                        yaw = now.yaw + 0.5 * (turn or 0.0)
                        if p.votes is not None:         # they count from the new direction
                            p.votes = np.interp(TURNS + 0.5 * (turn or 0.0), TURNS, p.votes)
                p.from_within = p.from_within or before is None and along > -0.12 and abs(across) < 0.30
                seen = (measure(p.door, scan, self.limits, yaw, along < -0.30 and abs(across) < 0.4 * -along or p.from_within)
                        if along < 0.20 or p.from_within and before is None and p.narrow(self.limits) else None)
                if seen is not None and before is None and p.from_within:
                    seen = self._begun_within(p, seen, along, scan)
            if seen is None or before is not None and not self._believes(p, seen.width, before.width, along, across):
                continue
            if before is not None:
                turn = math.atan2(math.sin(seen.yaw - before.yaw), math.cos(seen.yaw - before.yaw))
                deep, aside = map(float, before.local([(seen.x, seen.y)])[0])
                if not tracked and (abs(turn) > math.radians(4.0) or abs(aside) > 0.05):
                    # It was somewhere else than thought: from beside it, two walls became handles 0.1 m from its axis, and the
                    # robot waited in front of an open door until the mission gave up (calculated drive, 2026-12-24).
                    p.picture, p.out, p.wide, p.votes, p.frame, p.scene, p.looked, p.glanced = {}, {}, {}, None, None, None, 0, 0
                if p.scene is not None and along > 0.0:     # still better: all that it saw before
                    level = replace(seen, x=seen.x - deep * math.cos(seen.yaw), y=seen.y - deep * math.sin(seen.yaw))
                    slip = slipped(p.scene, level.local(scan))
                    further = further if slip is None else slip if abs(slip) > 0.01 else 0.0
                # In front of the wall it sees its front, and that is what the robot needs. Later, which face it saw does not matter.
                deep = 0.0 if along < -0.20 else deep - further
                x, y = seen.x - deep * math.cos(seen.yaw), seen.y - deep * math.sin(seen.yaw)
                # Noise is averaged. More than 1 cm to the side is no noise: the robot slipped on a threshold, or the
                # position was corrected. Then the new line counts at once (Amadeus, 2026-12-23), as it does when the
                # opening is narrower now: until then an edge was hidden (``_believes``). The same for the direction.
                new = 1.0 if further or abs(aside) > 0.01 or abs(turn) > math.radians(1.5) or abs(seen.width - before.width) > 0.02 else 0.5
                seen = replace(seen, x=before.x + new * (x - before.x), y=before.y + new * (y - before.y), yaw=before.yaw + new * turn,
                               width=before.width + new * (seen.width - before.width))
            p.seen, p.left_out, p.fresh = seen, 0, True
            self._is_the_last_word(p)
            if along < -0.20:
                p.scene = None                          # from here on it sees the front of the wall again
            elif 0.0 < along < self.limits.over_from and not further:
                p.scene = seen.local(scan)
            # From within only the first views: they stand for the many from in front of it. With one alone that was off by 1 cm the way
            # between the posts counted as blocked for good (3 of 107 calculated drives, 2026-12-26).
            if along < 0.0 or p.from_within and p.views_within < 8:
                p.views_within += along >= 0.0
                for key, value in sides(seen, scan).items():
                    p.picture[key] = 0.7 * p.picture.get(key, value) + 0.3 * value
                if along < -0.35 and (deep := depth_of_the_frame(seen, scan)) is not None:
                    p.frame = deep if p.frame is None else 0.7 * p.frame + 0.3 * deep

    def _believes(self, p: Passage, now: float, before: float, along: float, across: float) -> bool:
        """Does this view of a door count, which shows it so wide? before: as wide as it was so far.

        A hidden edge makes the opening look wider, and hardly ever narrower (3000 views). But once, seen from 1 m beside it, a door of 69 cm was 62 wide.
        That counted at once, and everything wider after it did not: for the rest of the drive the door was too narrow (3 of 250 calculated drives to such
        doors, 2027-01-01). So one view alone makes no door more than 2 cm narrower, the next one has to say the same. And one that seems too narrow for the
        robot is wider after all if three views in a row say so, seen from in front of it."""

        near, told = along > -0.35, [*(p.doubted[-2:] if p.doubted and abs(p.doubted[-1] - now) < 0.02 else []), now]
        if now > before + 0.02:
            counts = before < self.limits.narrowest and not near and abs(across) < -0.4 * along and len(told) >= 3
        else:
            counts = near or now >= before - 0.02 or len(told) >= 2
        p.doubted = [] if counts else told
        return counts

    def _begun_within(self, p: Passage, seen: Door, along: float, scan: np.ndarray) -> Door:
        """The door as it begins at its front, seen for the first time when the robot was in it already: this program has just started anew.

        From behind the wall the LiDAR sees its back, and between the posts neither side, but the map knows where the middle of the wall is.
        With the back taken for the front the robot moved over for the handle 10 cm too late and stood there until the mission gave up
        (whole software, GitHub, 2026-12-26). Deeper than 20 cm it was not measured at all.
        """

        deep, aside = map(float, p.door.local([(seen.x, seen.y)])[0])
        behind = along > 0.02 and deep > 0.0 or along > 0.12        # there it is the back, wherever the position on the map puts it
        p.back = max(0.10, 2.0 * deep) if behind else None
        # 25 to 40 cm deep its own strut hides a post, and the opening seems to reach to where the wall comes out of its shadow, 8 cm further.
        # The map tells how wide the door can be: it draws every one 6 to 10 cm too narrow. That is on the side without the leaf, or without
        # any leaf on that where the door reaches further out than on the map. The arms are past that post already.
        hidden = max(0.0, seen.width - max(p.door.width + 0.09, self.limits.narrowest + 0.03)) if behind else 0.0
        q = seen.local(scan)
        left, right = (np.count_nonzero((q[:, 0] > 0.05) & (q[:, 0] < 0.60) & (np.abs(side * q[:, 1] - seen.width / 2) < 0.03)) > 5 for side in (1, -1))
        x, y = seen.world(-p.back if behind else -0.05 - deep, math.copysign(hidden / 2, left - right if left != right else -aside))
        return replace(seen, x=float(x), y=float(y), width=seen.width - hidden)

    def look_beside(self, robot, points: np.ndarray, scan: np.ndarray = np.empty((0, 2))) -> None:
        """points: what only the L2 sees, in the frame of the path. Not while turning: then it smears by up to 4 cm.

        A handle is thin, and one view alone may be noise. It is forgotten only when the views from in front of it no longer
        show it, for from beside it the robot itself hides it, and when the small LiDAR (scan) does not see the leaf there
        either: from one place the L2 did not show a handle for 10 s that it had seen before (simulation, 2026-12-24).
        """

        # Also of the doors behind it: some handles the L2 shows only when the robot has come through, and then it turns beside them.
        for p in [*self.passages, *self.behind]:
            if p.seen is None:
                continue
            along, across = p.seen.local([robot[:2]])[0]
            if math.hypot(along, across) > 2.5:
                continue
            ahead = along < 0.0 and (len(robot) < 3 or math.cos(robot[2] - p.seen.yaw) > 0.3)      # the tower hides what is behind it
            p.glanced += ahead
            p.looked += ahead and (p.holds or p.shows_handles(along, across, self.limits))         # where it holds to look there is no better place
            standing = off_the_leaf(p.seen, points, scan, p.picture)
            for out, fresh in ((p.out, juts(p.seen, standing, self.limits, scan, deep=p.far())),
                               (p.wide, juts(p.seen, standing, self.limits, scan, wide=True, deep=p.far()))):
                for found in (fresh, out):
                    for key in [key for key, jut in found.items() if is_the_surface(key, jut, p.picture)]:
                        del found[key]
                for key in set(out) | set(fresh):
                    old, new = out.get(key), fresh.get(key)
                    if new is None:
                        stays = old.views >= self.limits.views and leaf_behind(p.seen, key, old, scan)
                        if ahead and along < (0.0 if key[0] > 0 else -0.25 - old.end) and not stays:
                            old.views -= 1
                            if old.views <= 0:
                                del out[key]
                    elif old is None:
                        out[key] = new
                    else:
                        out[key] = old.seen_again(new, self.limits.sure)

    def look_near(self, robot, points: np.ndarray, scan: np.ndarray) -> None:
        """What the L2 sees near the robot 3 cm or more in front of everything that the small LiDAR and the map show there: a table top over
        its legs. With every new cloud, also while the robot turns.

        For the way through a door such points do not count within 8 cm of what is known (``seen_by_the_l2_alone``), or its noise would make
        it look too narrow. For a turn beside a table they do. Its top stuck out by 4 cm: beside the legs the robot had 3.8 cm to turn, and
        beside the corner of the top none. It turned until its own L2 held it, and stood there for good (calculated drive, home 6,
        2026-12-29).
        """

        near = [q[np.hypot(q[:, 0] - robot[0], q[:, 1] - robot[1]) < 1.3] for q in (points, scan, self.walls)]
        edges = seen_by_the_l2_alone(near[0], np.vstack(near[1:]), 0.03, 0.01)
        # Beside a post, 3 cm from an arm, single clouds had points in between, or on the arm itself, and no two of them at the same place.
        # The way through the gap was lost for each of them (whole software, 2026-12-29).
        if len(robot) > 2:
            edges = edges[self._not_on_it(robot, edges)]
        before, self.near_views = np.vstack([np.empty((0, 2)), *self.near_views]), [*self.near_views, edges][-3:]
        if len(self.near_views) > 1 and len(edges):
            edges = edges[np.array([len(before) > 0 and np.hypot(*(before - e).T).min() < 0.025 for e in edges])]
        self.edges = edges

    def _handles_near(self, robot, scan: np.ndarray, all_: bool = True) -> np.ndarray:
        """The handles on open leaves near the robot, also of doors that lie behind it, as points: where it turns they are in its way.

        Out of the bathroom door it turned towards a leaf that stood wide open. Nothing told it of the handle 7 cm beside its arm: too far
        from the axis for the way through the door, too near to the leaf for ``seen_by_the_l2_alone``. The L2 held it there for good, and it
        did not know why (calculated drive in the owner's lab apartment, 1 of 11, 2026-12-25). The same beside a handle that the L2 showed
        only when the robot had come through (calculated drive, second home).
        scan: they count as long as the small LiDAR sees their leaf there. Somebody may have moved it. all_: also those within the way
        through a door whose line is not in use. That line leads round them (Jut), so for it they are no obstacles.
        """

        in_use, found = [p.seen for p in self.passages if p.seen is not None and p.fitted], [np.empty((0, 2))]
        for p in [*self.passages, *self.behind]:
            if p.seen is not None and math.hypot(p.seen.x - robot[0], p.seen.y - robot[1]) < 2.0:
                within = 0.0 if all_ and apart(p.seen, *in_use) else self.limits.half_width + self.limits.past
                found.append(jut_points(p.seen, {key: jut for key, jut in {**p.wide, **p.out}.items()
                                                 if jut.tip > within and jut.views >= self.limits.views and leaf_behind(p.seen, key, jut, scan)}))
        return np.vstack(found)

    def _perhaps_handles(self, robot, scan: np.ndarray) -> np.ndarray:
        """Where handles are on the leaves near the robot on which the L2 has shown none. Not within 1 cm of an arm: there is none.

        Somebody had rolled the robot back beside the handle of the bathroom door. The L2 had shown it once, or never, and where it turned
        an arm passed it at 2.7 and 3.5 mm. Now it first goes on by 5 cm, and it never comes nearer than it stood, 16 mm (whole software,
        2026-12-26). In 350 random places beside a leaf an arm came nearer than 5 mm 30 instead of 47 times, 26 times with a handle that is
        known: there the arm stood beside it, and only the way back leads out.
        """

        doors = [p for p in [*self.passages, *self.behind] if p.seen is not None and math.hypot(p.seen.x - robot[0], p.seen.y - robot[1]) < 1.5]
        eye = robot[0] + EYE * math.cos(robot[2]), robot[1] + EYE * math.sin(robot[2])
        points = np.vstack([np.empty((0, 2)), *(where_handles_are(p.seen, scan, self.limits, p.beside(self.limits), eye, self.walls) for p in doors)])
        turned = np.array([[math.cos(robot[2]), -math.sin(robot[2])], [math.sin(robot[2]), math.cos(robot[2])]])
        (ahead, aside), (begin, end) = ((points - robot[:2]) @ turned).T, self.limits.arms
        return points[(ahead < -end - 0.01) | (ahead > -begin + 0.01) | (np.abs(aside) > self.limits.half_width + 0.01)]

    def _on_slanted_leaves(self, robot, scan: np.ndarray) -> np.ndarray:
        """Where handles are supposed on half open leaves near the robot. Not within 1 cm of an arm: there is none."""

        doors = [p for p in [*self.passages, *self.behind] if p.seen is not None and math.hypot(p.seen.x - robot[0], p.seen.y - robot[1]) < 2.5]
        eye = robot[0] + EYE * math.cos(robot[2]), robot[1] + EYE * math.sin(robot[2])
        points = np.vstack([np.empty((0, 2)), *(handles_on_slanted_leaves(p.seen, scan, self.limits, eye, self.walls) for p in doors)])
        return points[self._beside_it(robot, points) > 0.01]

    def _not_on_it(self, robot, points: np.ndarray) -> np.ndarray:
        """Which of these points are neither inside the outline of the robot nor within 1.5 cm of it: there it sees itself, or nothing."""

        if len(points) == 0:
            return np.zeros(0, dtype=bool)
        c, s = math.cos(robot[2]), math.sin(robot[2])
        to = points - np.asarray(robot[:2], dtype=float)
        x, y = to[:, 0] * c + to[:, 1] * s, np.abs(to[:, 1] * c - to[:, 0] * s)
        begin, end = self.limits.arms
        arm = (x > -end - 0.015) & (x < -begin + 0.015) & (y < self.limits.half_width + 0.015)
        base = (x > EDGE[:, 0].min() - 0.015) & (x < EDGE[:, 0].max() + 0.015) & (y < 0.25 + 0.015)
        return ~(arm | base)

    @staticmethod
    def _beside_it(robot, points: np.ndarray) -> np.ndarray:
        """m from each point to the outline of the robot where it stands."""

        if len(points) == 0:
            return np.empty(0)
        c, s = math.cos(robot[2]), math.sin(robot[2])
        to = points - np.asarray(robot[:2], dtype=float)
        own = np.stack([to[:, 0] * c + to[:, 1] * s, to[:, 1] * c - to[:, 0] * s], axis=1)
        return np.hypot(own[:, None, 0] - EDGE[None, :, 0], own[:, None, 1] - EDGE[None, :, 1]).min(axis=1)

    def spot(self, robot) -> Optional[Spot]:
        """Where the robot (x, y, yaw) is at the door that it drives through, or None."""

        for p in self.passages:
            if p.passed or p.seen is None:
                continue
            fits = p.fitted and p.used is not None
            along, across = (p.used if fits else Lane(p.seen)).beside([robot[:2]])[0]
            held = p.holds_the_arms(robot, self.limits)
            if not (-1.5 < along < p.after + 0.05 and abs(across) < 0.6) or not fits and not held:
                continue
            before = max(self.limits.before, p.used.join if fits else 0.0) + 0.05 if p.exact(self.limits) else 0.40     # a wide one only right in front of it
            # Where no way leads through, it waits in front of the door, or it stands in it: from there it may go back.
            tight = (not self.waiting or self.waits_at is not p or held) and -before < along and abs(across) < 0.15
            pose = (*map(float, p.seen.local([robot[:2]])[0]), math.remainder(robot[2] - p.seen.yaw, 2.0 * math.pi))
            # Casters that have left the threshold do not go back onto it: there it has turned the robot by 20 degrees. And
            # arms that have left the posts do not go back in between. Stuck at the threshold itself, both are still there.
            most = next((min(self.limits.back, room) for away in (self.limits.over_to, self.limits.arms_behind)
                         if (room := pose[0] - p.far() - away) >= self.limits.back_least), self.limits.back)
            return Spot((p.door.x, p.door.y), p.seen, pose, tight, most, p.fresh)
        return None

    def in_a_narrow_door(self, robot) -> bool:
        """Its arms are between the posts of a door that it only gets through on the measured line, or are about to be."""

        spot = self.spot(robot)
        return (spot is not None and spot.between_the_posts and spot.pose[0] > ARMS_IN
                and any(p.seen is spot.door and p.exact(self.limits) for p in self.passages))

    def where(self, robot, spinning: bool = False) -> Spot:
        """``spot``, or the floor: at no door, wedged in beside one, or its wheels spin beside one that cannot be measured just now."""

        spot = self.spot(robot)
        if spot is None or self.wedged and not spot.in_a_door:
            return on_the_floor(robot, self.limits)
        if spinning and not spot.fresh and not spot.between_the_posts:
            return replace(on_the_floor(robot, self.limits), most=spot.most)        # no further back into the door than otherwise
        return spot

    def start_again(self, runs_up: bool = False) -> None:
        """The robot has gone back: the path begins anew where it stands now. runs_up: it was not stuck, it takes a straight run, or it did not get away
        from there at all.

        Stuck in the same door once more, it no longer trusts the handles that it remembers there, and the L2 looks again. Six times in a
        row it had tried the same way round a handle that did not exist (whole software, GitHub, 2026-12-26).
        """

        for p in self.passages:
            p.careful = p.careful or p.entered and not p.passed
        if not runs_up and (here := next((p for p in self.passages if not p.passed), None)):
            here.stuck, here.tried = here.stuck + 1, here.tried + 1
            if here.stuck > 1:
                here.out, here.wide, here.looked, here.glanced, here.stuck = {}, {}, 0, 0, 0
                self.handles = [h for h in self.handles if math.hypot(h[0].x - here.door.x, h[0].y - here.door.y) > 0.3]
        self.last, self.at = None, max(0, self.at - int(0.6 / self.limits.step))

    def margin(self, back: bool = False) -> Margin:
        """How close the robot may come at its sides, from this answer to the next one. back: it goes back on its own way (WayBack)."""

        doors = []
        for p in self.passages:
            if p.passed or p.seen is None or not p.narrow(self.limits) or not p.real:
                continue
            if p.fitted and p.used is not None:
                doors.append((p.seen, p.used, -self.limits.before, p.after + 0.05, p.far()))
            elif p.fresh:
                # No way leads on, and it stands between the posts: there as well. While this was silent, the L2 guarded the
                # posts, its latch stayed closed, and the robot could not go back to look again from in front of the door: a
                # post seen in the wrong place for a moment kept it there until the mission gave up (simulation, 2026-12-24).
                doors.append((p.seen, Lane(p.seen), ARMS_IN, 0.30, p.far()))
        return Margin(tuple(doors), self.creeps, back, self.limits, self._its_way(), tuple(p.seen for p in self.passages if p.seen is not None and self._is_even(p)))

    def _is_even(self, p: Passage) -> bool:
        """Its drive wheels have come through this door, whichever way, and felt no threshold."""

        felt = [edges for edges in (self._edges(p, False), self._edges(p, True)) if edges is not None] if self.feels else []
        return bool(felt) and not any(felt)

    def _its_way(self) -> Optional[np.ndarray]:
        """The way of its own on which it is, or has just been. In the middle of a gap it was lost for the noise of one scan, the usual 3 cm held
        again, and there the robot stood and could go neither on nor back (whole software, with 1 cm for a trial, 2026-12-29)."""

        return self.way if self.way is not None else self.was_on[0] if self.was_on is not None and self.was_on[1] < TIGHT else None

    def side_margin(self, robot, back: bool = False) -> Optional[float]:
        """``Margin.in_a_door`` as things are now."""

        return self.margin(back).in_a_door(robot)

    def margin_to_tell(self, robot, back: bool = False) -> Optional[float]:
        """``Margin.at`` as things are now."""

        return self.margin(back).at(robot)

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
            if not p.fitted or p.used is None or p.bends_otherwise(self.limits, p.behind_it(robot)):
                return False
            (deep, across), turn = p.used.door.local([(door.x, door.y)])[0], math.sin(door.yaw - p.used.door.yaw)
            if abs(across) > 0.007 or abs(turn) > math.radians(0.8) or abs(deep) > 0.03:
                return False
            if p.seen is not None:
                now = replace(p.used, door=door)
                if now.course is None and occupied(now, np.vstack([scan, more]), self.limits, -0.30, p.after):
                    return False
                if now.course is not None and room_along(now.course[now.course[:, 0] < p.after], door.local(calm(door, scan, p.picture)),
                                                         self.limits.arms, self.limits.half_width, self.limits.hands) - now.apart < self.limits.side_tight:
                    return False
                q = door.local(scan)
                lane &= (np.abs(q[:, 0]) > 0.35) | (np.abs(q[:, 1]) > 0.70)
        here = int(np.hypot(self.last[:, 0] - robot[0], self.last[:, 1] - robot[1]).argmin())
        ahead_of_it = slice(here, here + int(2.0 / self.limits.step))
        coming = self.last[ahead_of_it]
        if np.hypot(*(coming - self.made[ahead_of_it]).T).max() > 0.007:
            return False                                # the door went along with the robot, the rooms of the map did not
        close = np.vstack([scan[lane], more])
        close = close[np.hypot(close[:, 0] - robot[0], close[:, 1] - robot[1]) < 2.0]
        return clearance(coming, close) > self.limits.half_width - 0.01

    def result(self, robot, scan: np.ndarray, more: np.ndarray = np.empty((0, 2))) -> np.ndarray:
        """The path to drive now: through the doors on it, and where there is no room to turn towards it, first out of there. And with its casters
        at the threshold of a door it does not turn at all, but goes on until they are off it."""

        path = self._answer(robot, scan, more)
        # Not if another rule has found a way on. On that one it drove for a second or two past the posts, went back 20 cm, and began again, four
        # times, although it came past the handle that way in the end (calculated drive, home 40, 2026-12-30).
        self.too_late = self.too_late and self.waiting == "blocked"
        self.faced = self.faced if self.waiting == "blocked" else None
        if len(robot) > 2 and self.things is not None and self.precise:
            path = self._straight_on(path, robot)
        turn = float(towards(np.array([robot[:3]], dtype=float), path, STEERS_AT)[0]) if len(robot) > 2 and len(path) > 1 else 0.0
        side = 0 if abs(turn) < BENDS_FROM or math.dist(path[-1], robot[:2]) < 0.05 else 1 if turn > 0.0 else -1
        self.told_to, self.told_for = side, self.told_for if side == self.told_to else 0
        self.turned_there = side != 0 and abs(turn) > math.radians(20.0)
        if len(robot) < 3 or self.things is None or self.still >= STAYS:
            return path                                                     # or it stands there for good: then the others may try
        on, askew = self._at_a_threshold(robot)
        # Where nothing feels a threshold there may be none, and nobody gives up room or a way for it. Only a turn on the spot has to wait.
        sure, line = on and self.feels, self._line_through(robot) if on else None
        if sure and self.way is not None and self._meets_square(self.way[self.way_at:], robot):
            return path                                 # its own way knows of it, and meets it square
        if sure and abs(askew) > HARDLY and line is not True and (square := self._comes_square(robot, askew, on)) is not None:
            return square
        if not on or self.over or abs(self._asks_to_turn(path, robot)) < (HARDLY if sure and line is None else math.radians(20.0)):
            return path
        steps = np.arange(0.0, on + 1e-6, 0.03)[:, None]
        ahead = np.array([math.cos(robot[2]), math.sin(robot[2])])
        poses = np.column_stack([np.array(robot[:2]) + steps * ahead, np.full(len(steps), robot[2])])
        least = np.minimum(self.things[0].parts(poses[:1]) - 0.003, for_each_part(self.things[0], TIGHT))
        if not self.things[0].good(poses, least).all():
            return path
        self.way, self.off, self.waiting, self.wedged = None, None, "", False
        self.precise, self.inside, self.creeps, self.clear = True, True, True, True
        return np.array(robot[:2]) + np.arange(0.0, on + 0.31, self.limits.step)[:, None] * ahead

    def _straight_on(self, path: np.ndarray, robot) -> np.ndarray:
        """The same path, but straight on from here to where the L2 lets the robot steer again, if it asks for a little now and here it may not.

        Where it may not turn beside what only the L2 sees (``_may_turn``), its governor lets only 2 m of radius and more pass, as
        a straight line, and stops everything that bends more, without a word. The search knows places a centimetre apart and directions 3 degrees
        apart, so its ways begin with a little bend. 2 cm beside a handle the robot stood for two minutes, although its way was free (home w5_4,
        whole software, 2026-12-30)."""

        turn = float(towards(np.array([robot[:3]], dtype=float), path, STEERS_AT)[0]) if len(path) > 1 else 0.0
        if not BENDS_FROM < abs(turn) < math.radians(12.0) or self._may_turn(robot, turn):
            return path
        steps, ahead = np.arange(0.0, 0.41, 0.01), np.array([math.cos(robot[2]), math.sin(robot[2])])
        poses = np.column_stack([np.array(robot[:2]) + steps[:, None] * ahead, np.full(len(steps), robot[2])])
        least = np.minimum(self.things[0].parts(poses[:1]) - 0.003, for_each_part(self.things[0], TIGHT))
        free = self.things[0].good(poses, least)
        until = next((k for k in range(5, len(steps)) if self._may_turn(poses[k], turn)), None)
        if until is None or not free[:until + 1].all():
            return path                                                     # it leads nowhere where it may steer
        straight = poses[:until + 1:5, :2] if until % 5 == 0 else np.vstack([poses[:until:5, :2], poses[until, :2]])
        rest = path[(path - robot[:2]) @ ahead > steps[until] + 0.10]
        return np.vstack([straight, rest]) if len(rest) else np.vstack([straight, straight[-1] + np.arange(0.05, 0.31, 0.05)[:, None] * ahead])

    def _meets_square(self, way: np.ndarray, robot) -> bool:
        """The casters get over every threshold that it has felt without being turned. The way behind them does not count."""

        return all(meets_askew(way, sill) < NEARLY_SQUARE for sill in self._sills(robot) if sill.felt)

    def _line_through(self, robot) -> Optional[bool]:
        """Is it on the measured line through a door? None: it follows none. That line may lead through at a slant, where a leaf or a handle leaves
        the most room, and there is none to come square."""

        for p in self.passages if self.way is None else ():
            if p.used is not None and p.fitted and not p.passed and p.exact(self.limits):
                along, beside = map(float, p.used.beside([robot[:2]])[0])
                looks = math.remainder(robot[2] - p.used.door.yaw - p.used.slope(along), 2.0 * math.pi)
                if -0.30 < along < p.after:
                    return abs(beside) < 0.03 and abs(looks) < math.radians(8.0)
        return None

    def _comes_square(self, robot, askew: float, on: float) -> Optional[np.ndarray]:
        """The path in the direction of the door from where the robot is: with its casters at the threshold it turns square to it. None: no room for that.

        The threshold turns it square anyway: at 20 degrees askew by 20 degrees, and its wheels, that notice nothing, run 9 cm ahead. The controller
        steered against that and jammed for 5 s, 25 cm ahead of itself (home w6_3, whole software). Steering along with it that is 2 degrees and 2 cm
        (calculated in 3D, 30 mm of wheel, thresholds of 4 to 6 mm, up to 40 degrees askew, 2026-12-30)."""

        for turn in (-askew, -0.5 * askew):
            poses = comes_square(robot, turn, on)
            # Where it stands it may be nearer to something, but not further on: a little closer with each answer it came within 2.9 cm of a leaf.
            enough = for_each_part(self.things[0], ENOUGH)
            least = np.where((np.arange(len(poses)) < 2)[:, None], np.minimum(self.things[0].parts(np.array([robot[:3]], dtype=float)) - 0.003, enough), enough)
            if self.things[0].good(poses, least).all():
                self.over, self.over_for, self.waiting, self.wedged = True, on, "", False
                self.precise, self.inside, self.creeps, self.clear = True, True, True, True
                ahead = np.array([math.cos(robot[2] + turn), math.sin(robot[2] + turn)])
                return np.array(robot[:2]) + np.arange(0.0, 0.35 + 1e-6, self.limits.step)[:, None] * ahead
        return None

    @staticmethod
    def _asks_to_turn(path: np.ndarray, robot) -> float:
        """rad from where the robot looks to where the next 20 cm of the path lead."""

        rest = path[int(np.hypot(*(path - robot[:2]).T).argmin()):]
        far = np.hypot(*(rest - robot[:2]).T)
        if len(rest) == 0 or far.max() < 0.03:
            return 0.0
        to = rest[int((far >= min(0.20, far.max())).argmax())] - robot[:2]
        return math.remainder(math.atan2(to[1], to[0]) - robot[2], 2.0 * math.pi)

    def turns_tight(self, path: np.ndarray, robot=None) -> bool:
        """The path begins with a turn on the spot, and before its end, or a little beyond, something is near: so it has to turn slowly.

        The motion gate looks a second ahead along every command. At 0.2 rad/s those are 11 degrees, even if only 7 are left to turn. In a
        half-open door it held the robot for two minutes, although it would have come past with 4 cm to spare (home w3_4, found by the L2 session,
        whole software, 2026-12-29). In recorded drives the gate let 92 of 107 such turns pass to their end, and at half the speed all of them.

        robot: where it stands now, if that is not where it stood when it was asked."""

        if self.things is None or len(path) < 2:
            return False
        robot = self.things[1] if robot is None else robot
        if abs(turn := self._asks_to_turn(path, robot)) <= TURNS_FROM:
            return False
        ahead = np.arange(0.0, min(abs(turn) + TURNS_FROM, GATE_SEES) + 0.03, 0.03)
        poses = np.column_stack([np.tile(robot[:2], (len(ahead), 1)), robot[2] + math.copysign(1.0, turn) * ahead])
        return bool(self.things[0].parts(poses).min() < KEEPS)

    def turns_first(self, path: np.ndarray, robot=None) -> bool:
        """The path leads on a little askew to where the robot looks. The bend onto it comes closer to something than the motion gate lets it, and on the
        spot there is more room to turn onto it first.

        In a hall of 74 cm, with something in both hands, it stood 3.5 degrees askew to its way through the kitchen door, 4.2 cm from the post. The bend
        came to 2.9 cm, the turn and then straight on to 3.4. The gate stayed shut for five minutes, until the order failed (home w1_4, whole software,
        2026-12-30). robot: as for ``turns_tight``."""

        if self.things is None or len(path) < 3 or self.over:
            return False
        things, robot = self.things[0], self.things[1] if robot is None else robot
        if any(p.squares for p in self.passages if not p.passed):
            return abs(self._asks_to_turn(path, robot)) > AIMS_FROM
        if not AIMS_FROM < abs(turn := self._asks_to_turn(path, robot)) <= STAGE or self._at_a_threshold(robot)[0]:       # there the casters do not turn
            return False
        bend = things.parts(np.vstack([driven(path, robot, 0.08), driven(path, robot, 0.06, as_it_begins=True)])).min()
        if bend >= LETS_PASS:
            return False
        ahead = np.arange(0.0, abs(turn) + AIMS_AT + 0.01, 0.01)           # and what the gate sees a second later
        spot = np.column_stack([np.tile(robot[:2], (len(ahead), 1)), robot[2] + math.copysign(1.0, turn) * ahead])
        return bool(things.parts(np.vstack([spot, driven(path, (*robot[:2], robot[2] + turn), 0.08)])).min() > bend + 0.001)

    def _at_a_threshold(self, robot) -> tuple:
        """(m straight on until its casters are off the threshold of the door in which it stands, 0: they are not at one; rad that it looks further to
        the left than the door leads through).

        A caster climbs over 5 mm from in front, but not from the side: in a door of 87 cm the robot turned on the spot for a new path, the wheels
        spun, and it lost its position and the order. The rules for thresholds knew only narrow doors, where it cannot turn anyway (home of
        an independent agent, three times in one run, whole software, 2026-12-29). Nobody sees a threshold, so every door may have one."""

        for p in [*self.passages, *self.behind]:
            if p.seen is not None and p.seen.width <= self.limits.door_width and (found := self._still_to_climb(p, robot)):
                return found
        return 0.0, 0.0

    def _still_to_climb(self, p: Passage, robot) -> Optional[tuple]:
        """``_at_a_threshold`` for this door alone, None: there its casters are at none.

        The drive wheels go over a threshold 24 cm before them, and the gyro feels that (homemy_state_estimation, floor_edge_core). Without the gyro
        it may lie anywhere in the door."""

        along, across, looks, back = self._comes_in(p, robot)
        if abs(across) > p.width() / 2 or abs(looks) > math.radians(50.0):
            return None
        begin, end = 0.0, p.far()
        if self.feels:
            climbed = [edge for edge in self._edges(p, back) or () if edge < along + 0.03]
            if not climbed:
                return None
            begin, end = -math.inf, max(climbed) - 0.01
        behind = [CASTERS[0] * math.cos(looks) + side * CASTERS[1] * math.sin(looks) for side in (1, -1)]           # m behind the axle
        if not any(begin - 0.05 < along - b < end + 0.04 for b in behind):
            return None
        return max(0.0, (end + 0.05 + max(behind) - along) / math.cos(looks)), looks

    @staticmethod
    def _comes_in(p: Passage, pose) -> tuple:
        """(m behind the face of the wall where it comes in, m beside the middle, rad to the left of straight through, does it come from behind)."""

        door = p.seen or p.door
        (along, across), looks = map(float, door.local([pose[:2]])[0]), math.remainder(pose[2] - door.yaw, 2.0 * math.pi)
        if abs(looks) <= math.radians(90.0):
            return along, across, looks, False
        return p.far() - along, -across, math.remainder(looks + math.pi, 2.0 * math.pi), True

    def _edges(self, p: Passage, back: bool) -> Optional[List[float]]:
        """What its drive wheels have climbed in this door on this way, m from where it comes in. None: it has not come through that way yet."""

        door = turned_about(p.door, (p.door.x, p.door.y), math.pi) if back else p.door
        return next((edges for d, edges in self.sills if math.hypot(d.x - door.x, d.y - door.y) < 0.3 and math.cos(d.yaw - door.yaw) > 0.7), None)

    def _learns(self, p: Passage, back: bool) -> List[float]:
        if (edges := self._edges(p, back)) is None:
            edges = []
            door = turned_about(p.door, (p.door.x, p.door.y), math.pi) if back else p.door
            self.sills = [*self.sills[-40:], (door, edges)]
        return edges

    def feel(self, robot, climbed) -> None:
        """climbed: what its drive wheels have climbed since the last answer, (x, y, where the robot looked). It is kept with the door, for this time and
        for the next one. Its odometry would not do: while the casters jam at that edge, the wheels run ahead."""

        around = [p for p in [*self.passages, *self.behind] if p.width() < self.limits.door_width] if self.feels else []
        for pose in climbed:
            for p in around:
                along, across, _, back = self._comes_in(p, pose)
                if abs(across) < p.width() / 2 + 0.05 and -0.06 < along < p.far() + 0.06:
                    if not self._still_to_climb(p, robot) and all(abs(along - edge) > 0.05 for edge in self._edges(p, back) or ()):
                        self._learns(p, back).append(along)
                    break
        for p in around:                                # through a door without a threshold it knows that, too
            along, across, looks, back = self._comes_in(p, robot)
            if p.seen is not None and abs(across) < p.width() / 2 and abs(looks) < math.radians(50.0) and p.far() + 0.05 < along < p.far() + 0.30:
                self._learns(p, back)

    def _sills(self, robot) -> tuple:
        """The doors around, for the search: where its casters may have to climb something it should go square. None if nothing feels that."""

        found = []
        for p in [*self.passages, *self.behind] if self.feels else ():
            if p.width() < self.limits.door_width:
                door, back = p.seen or p.door, self._comes_in(p, robot)[-1]
                edges = self._edges(p, back)
                if edges is None:                       # at the face of the wall, until it knows better
                    found.append(Sill(*map(float, door.world(p.far() if back else 0.0)), door.yaw, 0.0, p.width()))
                for edge in edges or ():
                    found.append(Sill(*map(float, door.world(p.far() - edge if back else edge)), door.yaw, 0.0, p.width(), True))
        return tuple(found)

    def _answer(self, robot, scan: np.ndarray, more: np.ndarray) -> np.ndarray:
        path, self.wedged, self.creeps, self.clear, self.turns = self._through_the_doors(robot, scan, more), False, False, False, False
        self.run_up = 0.0
        stands = self.stood_at is not None and math.dist(self.stood_at, robot[:2]) < 0.03
        self.looking = self.looking + 1 if stands and self.waiting == "not looked beside" else 0
        self.stood_at = tuple(map(float, robot[:2]))
        stays = len(robot) > 2 and self.still_at is not None and math.dist(self.still_at[:2], robot[:2]) < 0.01 and abs(
            math.remainder(robot[2] - self.still_at[2], 2.0 * math.pi)) < 0.02
        self.still, self.still_at = (self.still + 1, self.still_at) if stays else (0, tuple(map(float, robot)))
        if self.inside and not self.over and self._turns_round(path, robot, np.vstack([scan, more, self.edges, self._handles_near(robot, scan)])):
            self.inside = False
        everything, supposed, hidden = self._all_around(robot, scan, more)
        steady = scan if self.steady is None else self.steady
        self.rolls = len(robot) > 2 and (on := self._rolls_on(robot)) is not None
        if self.rolls:
            self.rolled_on.append(tuple(map(float, robot[:2])))
            self.way, self.straight_way, self.way_at, self.way_keeps, self.was_on = on, on, 0, ROLLS_ON_WITH, (on, ROLLS_ON_WITH)
            self.since_new, self.still, self.waiting, self.too_late = 0, 0, "", False
            self.precise, self.creeps, self.clear, self.off, self.gap, self.gap_from = True, True, True, None, None, None
            self.then = np.vstack([[robot[:2]], self.fine[self.at + 1:]])
            return self._next_piece(robot)
        if len(robot) > 2 and (self._does_not_get_round(robot) or self.begins_otherwise):
            self.begins_otherwise = False
            before, self.way, self.looked, self.none_from = (self.way, self.way_at, self.way_keeps), None, None, None
            if (way := self._as_it_really_is(path, robot, self.around, last=True, wedged=True)) is not None:
                self.off, self.gap, self.gap_from = None, None, None        # that way began with a turn which it cannot do here: another one
                return way
            self.way, self.way_at, self.way_keeps = before
        if len(robot) > 2 and (way := self._as_it_really_is(path, robot, self.around)) is not None:
            self.off, self.gap, self.gap_from = None, None, None
            return way
        path = self._beside_low_things(path, robot, scan, more)
        # On the measured line through a narrow door it may come much closer, and there the way back has its own rules (WayBack).
        if len(robot) < 3 or self.inside or self.over:
            self.off = None
            # The line answers for the posts and the handles beside it, not for what comes then. Behind a door whose leaf stood open at a slant it
            # led into the corner between the leaf and its handle, and from there nothing led on or back. For 25 s before that the outline
            # knew a way with 4.2 cm to spare, and nobody asked (home w1_2, whole software, 2026-12-29).
            if len(robot) > 2 and not self.over and (way := self._as_it_really_is(path, robot, self.around, last=True)) is not None:
                return way
            return path
        seen, on_its_line = np.vstack([scan, more, self._handles_near(robot, scan)]), self.side_margin(robot) is not None
        if on_its_line:                                 # the line leads round the handles of its door, but where it turns they are in its way
            # The L2 knows the end of a handle to a centimetre. 2 cm apart, a corner of an arm would pass between two points.
            handles = np.vstack([*(jut_points(p.seen, p.beside(self.limits), 0.005, 0.01)
                                   for p in self.passages if p.seen is not None and not p.passed), self._perhaps_handles(robot, scan)])
            self.off = None
            if (way := self._ahead_and_then_turn(path, robot, seen, handles)) is not None:
                path, goes_on = way
                if goes_on:
                    self.creeps, self.clear, self.precise, self.inside = True, True, True, True
            return path
        path = self._between_things(path, robot, np.vstack([scan, self.edges, self._handles_near(robot, scan)]), more)
        seen = np.vstack([steady, more, self._handles_near(robot, scan)])
        if (way := self._as_it_really_is(path, robot, np.vstack([seen, self.edges, self.before, supposed, hidden]), last=True)) is not None:
            self.off = None
            return way
        path = self._out_of_here(path, robot, np.vstack([seen, self.edges, self.before, supposed]))
        if self.off is not None and self.came is not None and len(self.came):
            # Out of there forwards, but all the way round: in front of a gap it did that again and again. A little further back it can turn as well.
            turns = float(np.abs(np.diff(np.unwrap(self.off[self.off_at:, 2]))).sum())
            back = float(np.hypot(*np.diff(np.vstack([[robot[:2]], self.came[:, :2]]), axis=0).T).sum())
            if turns > ALL_ROUND and back > 0.10:
                self.off = None
                return self._goes_back_first(robot, Ahead(back=min(back, self.limits.back_enough * self.limits.back)))
        # In front of a gap it stood 8 degrees askew. The path fitted, but there was no room to turn to it on the spot: it went back, three times,
        # and gave up. A curve would have led onto the path, with 4 cm to spare (home w6_4, whole software, 2026-12-29).
        if self.wedged and (way := self._as_it_really_is(path, robot, np.vstack([seen, self.edges, self.before, supposed, hidden]), last=True, wedged=True)
                            ) is not None:
            self.off = None
            return way
        # Back to where the line past a handle begins, and then along it. As soon as it was less than 30 cm from that corner, the controllers looked round
        # it, now at one side of it and now at the other. It turned to and fro for two minutes in the middle of a bedroom, with 23 cm free all round,
        # until the order failed (home w3_1, whole software, GitHub, 2026-12-30). So the search leads it onto what comes behind the corner.
        if not self.waiting and len(robot) > 2 and (corner := self._back_to_the_line(path, robot)) is not None and (way := self._as_it_really_is(
                path, robot, np.vstack([seen, self.edges, self.before, supposed, hidden]), last=True, wedged=True, onto=path[corner:])) is not None:
            self.off = None
            return way
        self.clear = self.clear and math.dist(path[-1], robot[:2]) > 0.20   # at its end it stands because it has come there, or waits for a door
        # Behind a door the path led round two corners, with room enough for the outline. The controller for open rooms cut the first of them by
        # 5 cm, and there the robot could neither turn nor go on (home w1_4, whole software, 2026-12-29).
        if len(robot) > 2 and not self.precise and len(path) > 1 and self.things[0].parts(cuts_corners(robot, path)).min() < KEEPS + AS_BEFORE:
            self.precise = True
        return path

    def _back_to_the_line(self, path: np.ndarray, robot) -> Optional[int]:
        """The corner at which the path, right ahead, has come back to where the straight run through a door begins, and doubles back (``approach``).

        Not every sharp corner. Behind a wide door one led round the post, and the search, asked again with each answer, held the robot there for 45 s
        (calculated drive, home 32, 2026-12-30)."""

        if (corner := doubles_back(path, robot)) is None:
            return None
        begins = [p.used.point(p.start) for p in self.passages if p.fitted and not p.passed and p.used is not None and p.start is not None and p.start < 0.0]
        return corner if any(math.dist(path[corner], begin) < 0.12 for begin in begins) else None

    def _rolls_on(self, robot) -> Optional[np.ndarray]:
        """Held beside the open leaf of a narrow door, behind its posts: poses straight on as it looks, and then back into the direction of the door,
        until its arms are past the handle. Where something stands in that direction, as in a small room, straight on all the way. None: it is not held
        there, or has no room for that.

        Turning beside a leaf, its rear and its arms swing towards that. For a turn the L2 wants 4 cm beside them, straight on 3. It knew only to turn on
        or to go back, and went back: with 3 to 5 cm to spare ahead, to where 2 or 3 were left. Each new run began a little closer to the leaf, until
        the order failed (long drives "motor" and "andere_wohnung", GitHub, 2026-12-31 and 2027-01-01). At 20 places in six runs the L2 had held it for an
        arm or its rear. Played back with the program of the L2 itself, three times each, it gets on from there in 24 of 60 cases, and in 6 if it is told
        the same as before. Twice at one place, then it goes back after all."""

        # By the clock, not by the number of answers: on a slow computer the third one comes after 4 s, and then it would have gone back already. On a way
        # of its own it first looks for another one. Where it waits for the next door, nothing holds it.
        if (self.stood_for < (1.0 if self.way is None else 3.0) or self.way is not None and self.way is self.straight_way or self.over
                or self.waits_for_data or self.waiting not in ("", "blocked")
                or sum(math.dist(there, robot[:2]) < 0.03 for there in self.rolled_on) >= 2):
            return None
        # Also if that door counts as passed: on a way of its own it does from 50 cm behind it on, and the handle comes after that ("runde").
        p = next((p for p in [*self.passages, *self.behind] if p.seen is not None and p.real and p.exact(self.limits)
                  and p.holds_the_arms(robot, self.limits) and math.cos(robot[2] - p.seen.yaw) > 0.5), None)
        if p is None:
            return None
        along, turn = p.behind_it(robot), math.remainder(p.seen.yaw - robot[2], 2.0 * math.pi)
        if along < p.far() + ARMS_BEHIND or abs(turn) > math.radians(45.0):
            return None
        past = max([along + 0.10, *(jut.end for (where, _), jut in p.beside(self.limits).items() if where > 0)]) + ARMS_BEHIND
        things = self.things[0]
        enough, now = for_each_part(things, ROLLS_ON_WITH), things.parts(np.array([robot[:3]], dtype=float)) - 0.003
        for first in ROLLS_ON_FIRST:
            for radius in (0.8, 0.5)[:1 if math.isinf(first) else 2]:
                poses = straight_then_round(robot, first, turn, radius, (past - along) / math.cos(turn))
                # Where it stands it may be nearer to something, but not further on.
                least = np.where((np.arange(len(poses)) < 2)[:, None], np.minimum(now, enough), enough)
                if things.good(poses, least).all():
                    return poses
        return None

    def _does_not_get_round(self, robot) -> bool:
        """It was told to turn or to bend to one side for some seconds, and stands as it did. So something holds it: the governor of the L2, which lets it
        not turn beside what only the L2 sees and says nothing, or the motion gate. Then its next way begins otherwise.

        Beside a chest it was to turn by 7 degrees, and got the same answer for 90 seconds (home w5_4, whole software, 2026-12-30)."""

        self.held = [(x, y, yaw, (side, near), left - 1) for x, y, yaw, (side, near), left in self.held
                     if left > 1 and math.dist((x, y), robot[:2]) < 2.0 * near and abs(math.remainder(yaw - robot[2], 2.0 * math.pi)) < 0.15]
        self.told_for = self.told_for + 1 if self.told_to and self.still and not self.waits_for_data else 0
        if self.told_for < HOLDS_AFTER or any(side == self.told_to for *_, (side, _), _ in self.held):
            return False
        c, s = math.cos(robot[2]), math.sin(robot[2])
        ahead, aside = (self.around - robot[:2]) @ (c, s), (self.around - robot[:2]) @ (-s, c)
        if ((ahead > 0.10) & (ahead < 0.45) & (np.abs(aside) < 0.18)).any():
            return False                                                    # perhaps somebody stands there: for them it waits
        self.held.append((*map(float, robot[:3]), (self.told_to, HELD_NEAR), 20))
        self.told_for = 0
        return True

    def tries_otherwise(self, robot) -> bool:
        """Its wheels spun while it turned, and it does not go back: it knows no way back, or that has not helped. Then its next way does not turn, to
        neither side, before it has rolled on a little. Twice at one place, else a person has to help.

        Its casters stood at the edge of a coconut mat. On the spot they catch there, straight on they roll over it (home w1_4, 2026-12-30)."""

        if not self.turned_there or sum(math.dist(there, robot[:2]) < 0.40 for there in self.spun) >= 2:
            return False
        self.spun.append(tuple(map(float, robot[:2])))
        self.held += [(*map(float, robot[:3]), (side, ROLLS_ON), 40) for side in (1, -1)]
        self.told_for, self.begins_otherwise = 0, True
        return True

    def _all_around(self, robot, scan: np.ndarray, more: np.ndarray) -> tuple:
        """(what stands around the robot, handles that are only supposed on the leaves of doors, walls of the map that something hides)"""

        perhaps, slanted = (self._perhaps_handles(robot, scan), self._on_slanted_leaves(robot, scan)) if len(robot) > 2 else (np.empty((0, 2)),) * 2
        supposed, handles = np.vstack([perhaps, slanted]), self._handles_near(robot, scan)
        # What it remembers lies where the localization had it then. An edge that the L2 had shown stood 3 cm inside a door of 70 cm a minute later, and
        # the door was closed (home w4_4, whole software, 2026-12-29). Where the small LiDAR sees that edge now, it need not be remembered.
        self.before = apart_from(self.before, scan, SAME_EDGE)
        steady = scan if self.steady is None else self.steady
        everything = np.vstack([steady, more, self.edges, self.before, handles, supposed])
        self.certain = Things(np.vstack([steady, more, self.edges, self.before, handles, slanted]), self.limits.hands)
        self.alone = np.vstack([more, self.edges, self.before, handles])
        eye = (robot[0] + EYE * math.cos(robot[2]), robot[1] + EYE * math.sin(robot[2])) if len(robot) > 2 else robot[:2]
        hidden = out_of_view(eye, scan, self.walls)
        self.things = (Things(everything, self.limits.hands), tuple(map(float, robot[:3]))) if len(robot) > 2 else None
        self.others = Things(apart_from(np.vstack([self.edges, self.before]), handles, 0.08), self.limits.hands)
        self.around = np.vstack([everything, hidden])
        return everything, supposed, hidden

    def way_out_of_here(self, robot, scan: Optional[np.ndarray] = None, more: np.ndarray = np.empty((0, 2))) -> Optional[Ahead]:
        """To the next place where it can turn all the way round, wherever its path leads (``to_an_open_place``). None: it knows none, it stands in one,
        or it has left from around here twice on this drive. Without a scan: with what the last answer has seen."""

        if scan is not None:
            self._all_around(robot, scan, more)
        if sum(math.dist(robot[:2], there) < 0.5 for there in self.left_from) >= 2 or (
                self.none_from is not None and self.none_from[3] > 0 and math.dist(robot[:2], self.none_from[:2]) < 0.03
                and abs(math.remainder(robot[2] - self.none_from[2], 2.0 * math.pi)) < 0.05):
            self.none_from = self.none_from and (*self.none_from[:3], self.none_from[3] - 1)
            return None
        tight = min(TIGHT, self.limits.own_way + 0.012)
        found = to_an_open_place(robot, self.around, self.limits.hands, tight, self.alone, self._sills(robot), lambda places: self._may_begin(places, robot),
                                 tuple(held for *_, held, _ in self.held))
        if found.way is None or float(np.hypot(*np.diff(found.way[:, :2], axis=0).T).sum()) < 0.05 and turned(found.way) < math.radians(5.0):
            self.none_from = *map(float, robot[:3]), 5                      # a search in vain takes up to a second
            return None
        self.none_from = None
        return found

    def _may_begin(self, places: np.ndarray, robot) -> np.ndarray:
        """Can a way begin there? On free floor, and not right in front of a narrow place that is closed for whoever plans, or behind it.

        After it had given a place up it still stood in front of it. Its own line went by 10 cm from its axle, so no way began there: "too close to
        something", for this order and the next, with 8 cm of room all round (homes w4_1, w4_4 and w6_3, whole software, GitHub, 2026-12-30)."""

        fine = self._on_the_floor(places)
        for line in self.shut:
            fine &= (from_a_line(places, line) >= SHUT_FROM) & ~crosses(robot, places, line)
        return fine

    def turns_round_in(self, poses: np.ndarray) -> np.ndarray:
        """In which of these poses can it turn all the way round, with ``OPEN`` to spare, and a way begin? For its way back."""

        poses = np.asarray(poses, dtype=float).reshape(-1, 3)
        if self.things is None or self.things[0].tree is None:
            return np.zeros(len(poses), dtype=bool)
        room = self.things[0].tree.query(poses[:, :2])[0] - float(np.hypot(*self.things[0].edge.T).max())
        return (room >= OPEN) & self._may_begin(poses[:, :2], self.things[1])

    def near_a_line(self, robot) -> bool:
        """It stands so near to a narrow place that it has closed that no way begins here (``shut``)."""

        return any(from_a_line(np.array([robot[:2]], dtype=float), line)[0] < SHUT_FROM for line in self.shut)

    def drawn(self, lines: List[tuple]) -> None:
        """These are closed on the map from now on. Until it is drawn anew it shows the last ones as well."""

        self.lines = [*lines, *(line for line in self.lines if line not in lines)][:20]

    def _without_lines(self, points: np.ndarray) -> np.ndarray:
        """What stands on the map, without the lines that this program has drawn across narrow places: they are no things. What is at their ends stays."""

        for a, b in self.lines:
            if (long := math.dist(a, b)) > 0.20 and len(points):
                on = np.subtract(b, a) / long
                along, beside = (points - a) @ on, (points - a) @ (-on[1], on[0])
                points = points[~((along > 0.08) & (along < long - 0.08) & (np.abs(beside) < 0.05))]
        return points

    def _on_the_floor(self, places: np.ndarray) -> np.ndarray:
        """Does the map show free floor there?"""

        if self.floor is None:
            return np.ones(len(places), dtype=bool)
        i = np.floor((places - np.asarray(self.floor.origin)) / self.floor.cell).astype(int)
        known, free = ((i >= 0) & (i < self.floor.free.shape)).all(axis=1), np.zeros(len(places), dtype=bool)
        free[known] = self.floor.free[tuple(i[known].T)]
        return free

    def leave_here(self, found: Ahead, robot, only: bool = False) -> np.ndarray:
        """The first piece of that way. only: from its end no way is known either."""

        self.only_out = only
        self.left_from.append(tuple(map(float, robot[:2])))
        self.way = self.outwards = found.way
        self.way_at, self.way_keeps, self.since_new, self.still, self.waiting, self.was_on = 0, found.keeps, 0, 0, "", (found.way, found.keeps)
        self.precise, self.creeps, self.clear, self.wedged, self.off, self.gap, self.run_up = True, True, True, False, None, None, 0.0
        return self._next_piece(robot)

    def _beside_low_things(self, path: np.ndarray, robot, scan: np.ndarray, more: np.ndarray) -> np.ndarray:
        """The path, through the next narrow place that only the L2 shows, on its middle line and with a straight run before it."""

        self.gap, start = None, self.gap_from
        if len(robot) < 3 or len(path) < 6:
            return path
        walls = self.walls[np.hypot(self.walls[:, 0] - robot[0], self.walls[:, 1] - robot[1]) < 3.5]
        at = int(np.hypot(path[:, 0] - robot[0], path[:, 1] - robot[1]).argmin())
        seen, self.unseen = narrow_place(path[at:], scan, low_things(more, scan, walls)), [n + 1 for n in self.unseen]
        if seen is not None and not self._at_a_door(seen):
            k = next((k for k, views in enumerate(self.low) if is_the_same(views[-1], seen)), None)
            if k is None:
                self.low, self.unseen = [*self.low, [seen]], [*self.unseen, 0]
            else:
                self.low[k], self.unseen[k] = [*self.low[k], seen][-KEPT:], 0
        places, ahead = [middle_of(views) for views in self.low], []
        for k, place in enumerate(places):
            along, across = place.local([robot[:2]])[0]
            there = -0.60 < along < place.length + PAST and abs(across) < 0.25          # from close by the L2 looks over low things
            if self.unseen[k] <= (30 if there else 4) and along < place.length + PAST:
                ahead.append((abs(along), k))
        keep = sorted(k for _, k in ahead)
        nearest = next((places[k] for _, k in sorted(ahead) if len(self.low[k]) > 1), None)
        self.low, self.unseen = [self.low[k] for k in keep], [self.unseen[k] for k in keep]
        # In the run of a door that one decides alone.
        busy = self.inside or self.over or any(not p.passed and p.fitted and -0.30 < p.used.door.local([robot[:2]])[0, 0] < p.after for p in self.passages)
        made = None if nearest is None or busy else through_the_gap(
            path, nearest, robot, np.vstack([scan, more]), self.limits, start, [p for p in self.passages if not p.passed])
        if made is None:
            self.gap_from = None
            return path
        path, self.gap_from, self.gap = *made, nearest
        self.precise = self.precise or bool(nearest.width < CREEPS and nearest.local([robot[:2]])[0, 0] > -0.50)
        return path

    def _at_a_door(self, gap: Gap) -> bool:
        """What narrows the way between the posts or beside the leaf is the business of the door. Taken for a low thing it moved the line 1.5 cm
        aside, and the robot stood fast at the handle behind the door (1 of 32 calculated drives, 2026-12-25)."""

        for p in self.passages:
            door = p.seen or p.door
            ends = door.local([(gap.x, gap.y), gap.world(gap.length, 0.0)])
            if abs(math.cos(door.yaw - gap.yaw)) > 0.7 and np.abs(ends[:, 1]).min() < 0.5 and ends[:, 0].min() < 1.0 and ends[:, 0].max() > -0.5:
                return True
        return False

    @staticmethod
    def _turns_round(path: np.ndarray, robot, seen: np.ndarray) -> bool:
        """The way leads somewhere else than the robot looks, and there is room to turn on the spot, although it is between two posts.

        In a gap of 0.99 m beside a handle it was not to turn on the spot. The way led back, so it drove a curve, 20 cm to the side,
        and there it stood 3 cm beside the wall for good (calculated drive, Zuhause 3 with closed doors in the hall, 2026-12-25).
        """

        if len(robot) < 3 or len(path) < 2 or clearance(np.array([robot[:2]], dtype=float), seen) < SWEEP + KEEPS + 0.005:
            return False
        return abs(float(towards(np.array([robot], dtype=float), path, 0.20)[0])) > math.radians(45.0)

    def _ahead_and_then_turn(self, path: np.ndarray, robot, seen: np.ndarray, handles: np.ndarray) -> Optional[Tuple[np.ndarray, bool]]:
        """(straight on for a few centimetres, True), if an arm has more room there to turn towards the path than here. (the path, False): it
        turns here, away from a leaf, and all the way. None: the path as it is.

        In front of a narrow door the robot stands straight, so nobody looked whether it may turn. Somebody had rolled it back and askew beside
        the handle of the open leaf, and turning on the spot an arm passed that at 3 to 5 mm; 5 cm further on there are 27 mm (whole software,
        2026-12-26). Only what is better than turning here counts: the L2 knows the end of a handle to a centimetre. A turn that leaves it three
        quarters of the room that it has where it stands is good enough. handles: 1 m above the floor, over the base plate.
        """

        def least(poses: np.ndarray) -> float:
            return min(float(room.parts(poses).min()), float(beside.at(poses, UP_THERE).min()))

        def turning(at: np.ndarray) -> float:
            """The least room while it turns there towards its path, a little too far, and then begins to go on."""

            turn = float(towards(at, path, 0.20)[0])
            turn += math.copysign(0.05, turn)
            # Fine enough that no corner of an arm gets past the handle between two of the poses.
            turned = np.vstack([moved(at, turn * share, 0.0, 0.0) for share in np.linspace(0.0, 1.0, 2 + int(abs(turn) / 0.01))])
            return least(np.vstack([turned, moved(turned[-1:], 0.0, 0.04, 0.0)]))

        here = np.array([robot], dtype=float)
        if abs(towards(here, path, 0.20)[0]) < 0.10 or clearance(here[:, :2], np.vstack([seen, handles])) > SWEEP + 0.03:
            return None
        room, beside = Room(seen, *robot[:2], self.limits.hands), Room(handles, *robot[:2])
        best, far, free, stands = turning(here), None, math.inf, least(here)
        for step in np.arange(0.01, 0.121, 0.01):
            on = moved(here, 0.0, step, 0.0)
            room_on = least(on)
            free = min(free, math.inf if room_on > stands - 0.003 else room_on)     # no narrower than where it already stands
            if best > min(0.03, 0.75 * stands) or free < best + 0.003:              # 3 cm are enough, as everywhere else
                break
            if min(free, turning(on)) > best + 0.003:
                best, far = min(free, turning(on)), step
        if far is not None:                             # the controller calls a goal reached 0.15 m before it
            return here[0, :2] + np.linspace(0.0, far + 0.15, 6)[:, None] * (math.cos(robot[2]), math.sin(robot[2])), True
        # The controller ends a turn 6 degrees too early (Door in nav2.yaml) and takes the rest while it drives. Away from a leaf that led an arm
        # to 18 mm from it, and there the noise of the small LiDAR kept the motion gate shut, for a minute (whole software, 2026-12-28).
        turn, away = float(towards(here, path, 0.20)[0]), np.hypot(*(path - here[0, :2]).T)
        yaw, later = robot[2] + turn + math.copysign(0.09, turn), path[(np.arange(len(path)) > away.argmin()) & (away > 0.35)]
        aside = (handles - here[0, :2]) @ (-math.sin(robot[2]), math.cos(robot[2]))                 # > 0: the leaf is on its left
        if not len(later) or not len(handles) or np.median(aside) * turn > 0.0:
            return None
        return np.vstack([here[0, :2] + np.linspace(0.0, 0.25, 6)[:, None] * (math.cos(yaw), math.sin(yaw)), later]), False

    def _between_things(self, path: np.ndarray, robot, seen: np.ndarray, more: np.ndarray) -> np.ndarray:
        """The path, for the next 2.5 m further away from what stands beside it, where there is room (in_the_middle.py). Not on the measured
        line through a door and in front of it, nor on the last half metre to the goal or to where it waits. more: seen by the L2 alone."""

        if self.gap is not None:                                            # the middle line past something low
            return path
        fine = resample(path, self.limits.step)
        away = np.hypot(fine[:, 0] - robot[0], fine[:, 1] - robot[1])
        first = int(away.argmin())
        last = min(len(fine), first + int(2.5 / self.limits.step))
        part = fine[first:last]
        to_the_end = (len(fine) - 1 - np.arange(first, last)) * self.limits.step
        fixed = (to_the_end < 0.50) | (np.arange(len(part)) >= len(part) - 1)
        for p in self.passages:
            # A door that is only on the map may be the gap between a leaf and a desk. Its line lay 35 cm beside the leaf and 45 cm beside the desk,
            # and with something in its hands the robot did not get past the leaf (GitHub, home 84, 2026-12-29).
            if p.fitted and p.used is not None and p.seen is not None and not p.passed:
                along, across = p.used.door.local(part).T
                # Its line itself, and everything right in front of the posts. On the way there the path was 32 cm beside the end of the leaf, with
                # 41 cm to a wardrobe and to the leaf in the middle, and three times the robot got no further there (GitHub, home 59, 2026-12-29).
                on_it = np.abs(p.used.beside(part)[:, 1]) < 0.03
                fixed |= (along > -max(0.90, p.used.join + 0.10)) & (along < p.after + 0.10) & (np.abs(across) < 0.50) & (on_it | (along > -0.40))
        near, perhaps = (q[np.hypot(q[:, 0] - robot[0], q[:, 1] - robot[1]) < 3.2] for q in (seen, more))
        # Beside a wall it cannot turn away at once: a rear corner would swing towards it. Then it goes on as it stands, and the path bends later.
        on = part[min(3, len(part) - 1)] - part[0]
        off = float((on[0] * (robot[1] - part[0, 1]) - on[1] * (robot[0] - part[0, 0])) / max(np.hypot(*on), 1e-9))
        tight = clearance(np.array([robot[:2]]), near) < SWEEP + KEEPS + 0.005
        moved_over = to_the_middle(part, near, fixed, perhaps, off, 7 if tight else 1)
        return path if moved_over is part else np.vstack([fine[:first], moved_over, fine[last:]])

    def _between_the_posts(self, poses: np.ndarray) -> np.ndarray:
        """The same while the robot is there: its whole path as far as the rule for this door leads it, also where it only comes back to the line.
        Where it leads past a handle that it has measured, it does so by half a centimetre. If it knows of none, it needs the room that the door
        promises, and behind the posts as much as anywhere.

        Until now nothing was wrong until something really stood in its way. Behind a door of 74 cm with a leaf half open the line led to 7 mm from the
        handle, and there the robot stuck, five times, with a way of 3.3 to 4.5 cm to be found from between the posts each time. Of 60 drives on the
        test rig 12 had such places (home w1_4, whole software, 2026-12-30)."""

        led = np.zeros(len(poses), dtype=bool)
        for p in self.passages:
            if p.fitted and p.used is not None and not p.passed:
                along = p.used.door.local(poses[:, :2])[:, 0]
                here = along < p.after
                if not p.passes() and self.certain is not None:
                    promised = np.where(along < p.far() + ARMS_BEHIND, self._promised(p), ENOUGH)
                    here &= ~self.certain.struck(poses) & (self.certain.parts(poses).min(axis=1) >= promised)
                led |= here
        return led

    def _promised(self, p: Passage) -> float:
        """So much room the measured line through this door leaves at its posts and its handles, m."""

        if not p.real:
            return ENOUGH
        promised = (p.seen or p.door).width / 2 - self.limits.half_width - 0.02
        return min(max(promised, 0.003), 0.003 if p.passes() else 0.02 if p.beside(self.limits) else ENOUGH)

    def _at_a_measured_door(self, poses: np.ndarray) -> np.ndarray:
        """Which of these poses are on the measured line through a door, or on the middle line past a low thing: that line answers for them. It
        leads round the handles, in a narrow door with less room (``Limits.side``), and beside a shoe rack it comes from many views.

        Only while the outline finds on that line what the width of the door promises. Not beside a handle that nobody has seen: for that the robot
        waits in front of the door until the L2 has looked. Between the corner of a hall and the wall opposite, 73 cm
        apart, the rule had measured a door that was none. Its line led the robot to 1 cm from the corner, and there it stood (home of an
        independent agent, whole software, 2026-12-29)."""

        on_it = np.zeros(len(poses), dtype=bool)
        if self.gap is not None:
            along, across = self.gap.local(poses[:, :2]).T
            on_it |= (along > -0.35) & (along < self.gap.length + PAST) & (np.abs(across) < 0.03)
        for p in self.passages:
            if p.fitted and p.used is not None and p.seen is not None and not p.passed:
                along = p.used.door.local(poses[:, :2])[:, 0]
                on_line = np.abs(p.used.beside(poses[:, :2])[:, 1]) < (0.08 if p.exact(self.limits) else 0.04)
                mine = np.flatnonzero((along > -max(0.90, p.used.join + 0.10)) & (along < p.after) & on_line)
                if self.certain is not None and len(mine):
                    mine = mine[self.certain.parts(poses[mine]).min(axis=1) >= self._promised(p)]
                on_it[mine] = True
        return on_it

    def _as_it_really_is(self, path: np.ndarray, robot, seen: np.ndarray, last: bool = False, wedged: bool = False,
                         onto: Optional[np.ndarray] = None) -> Optional[np.ndarray]:
        """The next piece of a way for the true outline, where the path does not fit it (true_shape.py), or None: the path fits, or nothing does.

        On such a way the robot stays while it is free, whatever the other rules say: they only know straight lines through doors. A new one is
        looked for in front of a door in which these rules find no line, and at the end (last), when all of them have had their say. wedged: they
        know no way out of here. onto: the path that it is to reach, if that is not the planned one."""

        planned = np.vstack([[robot[:2]], self.fine[self.at + 1:]])
        way, self.way, self.turns_at, self.lost = self.way, None, None, False
        at, held = None if way is None else self._still_on(way, planned, robot, seen), False
        if at is None and self.only_out and self.outside:
            return None                                 # it has come out
        self.since_new += 1
        if at is not None and ((stands := self.still >= STAYS) or self.since_new >= STAYS and self._closes(way[at + 1:], robot, seen)):
            # It stands on its way, so the motion gate sees less room there. In a doorway it was 3 cm beside it. The curve back onto it led within
            # 1 cm of a post, and it stood for 37 s before it went back (home w1_4, whole software, 2026-12-29). A way from where it really is, or back.
            # Or the gap lies a little further aside than it seemed from far away: the way had 3.7 cm there, from close by 2.7, and the gate was shut.
            # One with 3.5 was there to be found all the time (home w4_4, the same day).
            found = self._look_ahead(planned, robot, seen, None, True)
            if found.back:
                return self._goes_back_first(robot, found)
            if found.way is not None:
                way, self.way_keeps, at, self.still = found.way, found.keeps, 0, 0
            else:
                held = stands
            self.since_new = 0
        if at is None:
            # Lost in the middle of it, by a post that one scan shows a centimetre nearer: at once a new one from here. The other rules knew only the
            # straight line through the middle of the gap, and there was no room to turn to that (home w6_4, whole software, 2026-12-29).
            at, before = 0, (self.waiting in ("blocked", "too narrow") or self.waits_long() or self.lost) and not self.over
            if not last and not before:
                return None
            if onto is not None:
                path = onto
            elif not last or wedged:
                path = planned
            found = self._look_ahead(path, robot, seen, None if not last else self._between_the_posts if self.inside else self._at_a_measured_door, wedged)
            if not last and found.fits and self.waits_long():
                # Wherever a handle may be, it fits. In a hall 95 cm wide the robot turned to and fro to look first (as above).
                self.waiting, self.precise, self.renew = "", True, True
                return planned
            if not last and found.keeps < KEEPS and not self.lost:          # with so little room only a measured line leads through a door
                return None
            if found.back:
                return self._goes_back_first(robot, found)
            way, self.way_keeps, self.since_new = found.way, found.keeps, 0
        else:
            path = planned
        if way is None:
            return None
        self.way, self.way_at, self.waiting, self.was_on = way, at, "", (way, self.way_keeps)
        if self.only_out:
            self.outwards = way                         # it goes to its end, however near that is, and there everything is planned anew
        self.precise, self.creeps, self.clear, self.wedged = True, True, True, held
        self.then = path
        return self._next_piece(robot)

    def _goes_back_first(self, robot, found: Ahead) -> np.ndarray:
        """From where it stands nothing leads on, or only a long way round, but from a little further back something does. Until it is there it stands."""

        self.run_up, self.waiting, self.precise, self.creeps, self.clear, self.wedged = found.back, "", True, True, False, False
        return self._stands(robot)

    def _next_piece(self, robot) -> np.ndarray:
        """The path along its way from pose ``way_at`` on, as far as it goes without a stop: first a turn on the spot, where one comes, then a curve."""

        way, at, path = self.way, self.way_at, self.then
        spot, curve, end = stage(way, at)
        yaw, last = curve[-1, 2], curve[-1, :2]
        self.turns_at = None
        if turns := abs(spot) > TURNS_FROM:
            # Between posts, too. The controller for doors drives only curves: it cut this corner and came out 3 cm beside the way (as above).
            self.inside = False
            if abs(spot) > TURNS_ROUND or float(np.hypot(*np.diff(curve[:, :2], axis=0).T).sum()) < 0.12:
                return self._turned(robot, spot)
            # It has turned before the next answer comes, and drives on. It was told a straight line in the new direction, but its way went on in
            # small turns: each time it got a centimetre or two further beside it, and in front of a door of 70 cm it was 4 (home w4_4, the same day).
        else:
            self.inside = True                                              # that controller only drives curves
        if end < len(way) - 1 or way is self.outwards:                      # there it stops and turns, or its way ends
            self.turns_at = end if end < len(way) - 1 else None
            on = last + np.arange(self.limits.step, 0.31, self.limits.step)[:, None] * (math.cos(yaw), math.sin(yaw))
        else:
            on = path[int(np.hypot(*(path - last).T).argmin()) + 1:]
            on = on[(on - last) @ (math.cos(yaw), math.sin(yaw)) > 0.02] if len(on) < 3 else on
        told = resample(curve[:, :2], self.limits.step) if len(curve) > 1 else curve[:, :2]
        told = np.vstack([told, on]) if len(on) else told
        return told if turns else self._gently(told, robot, way[at], None if self.turns_at is None else self.left_to_the_turn(robot))

    def _closes(self, rest: np.ndarray, robot, seen: np.ndarray) -> bool:
        """What is left of its way has less room than a way needs to be found at all (``TIGHT``)."""

        rest = rest[np.hypot(rest[:, 0] - robot[0], rest[:, 1] - robot[1]) >= 0.15]
        return len(rest) > 0 and bool(Things(seen, self.limits.hands).parts(rest).min() < min(self.way_keeps, TIGHT) - 0.002)

    def _gently(self, path: np.ndarray, robot, pose: np.ndarray, until: Optional[float]) -> np.ndarray:
        """The same path, but where something is close beside the robot now it comes back to it only as fast as its arms have room to swing out.

        In a door of 70 cm it was 4 mm beside its way and one degree askew. The controller, which looks 14 cm ahead, wanted all of that back at once,
        with 0.03 rad/s. So one arm swung out, by 4 mm in the second for which the motion gate looks ahead, and the gate held the robot for 8 s until
        it went back (home w4_4, whole software, 2026-12-29). Always taking half a metre for it was too gentle: that began anew with every answer, and
        in a lane beside a clothes horse the robot stayed 8 mm beside its way until something held it (home w5_4, 2026-12-30). So it takes the
        quickest of several ways back on which the gate keeps its room, or else the one with the most. Up to ``GENTLE`` of room, for the gate looks a
        second ahead: with 4.9 cm on each side of a hall the first bend of its way, 5 mm and 3 degrees that only came from rounding, made 0.09 rad/s, and
        the gate held it for 13 to 50 s (home w1_4, 2026-12-30). pose: the one of its way beside which it is.
        until: m to where it has to turn."""

        here = np.array([robot[:3]], dtype=float)
        if self.things is None or len(path) < 3 or (now := self.things[0].parts(here).min()) > GENTLE:
            return path
        c, s = math.cos(pose[2]), math.sin(pose[2])
        x, y = robot[0] - pose[0], robot[1] - pose[1]
        along, across, askew = c * x + s * y, c * y - s * x, math.remainder(robot[2] - pose[2], 2.0 * math.pi)
        if abs(across) > 0.02 or abs(askew) > math.radians(6.0):
            return path                                                     # so far beside it, it has to get back
        best = 0.0, path
        for reach in (0.15, 0.20, 0.27, 0.36, self.limits.ease):
            if reach > (math.inf if until is None else until):
                break
            u = np.clip(((path - pose[:2]) @ (c, s) - along) / reach, 0.0, 1.0)
            aside = across * (1.0 - u * u * (3.0 - 2.0 * u)) + math.tan(askew) * reach * u * (1.0 - u) ** 2
            back = path + aside[:, None] * (-s, c)
            room = float(self.things[0].parts(np.vstack([driven(back, robot, 0.06), driven(back, robot, 0.06, as_it_begins=True)])).min())
            if room > best[0]:
                best = room, back
            if room >= min(now, LETS_PASS) - 0.0005:
                break
        return best[1]

    def _turned(self, robot, spot: float) -> np.ndarray:
        """The path for a turn on the spot, from where the robot stands. The controller turns the shorter way: never told more than 100 degrees."""

        yaw = robot[2] + max(-1.75, min(1.75, math.remainder(self.way[self.way_at, 2] - robot[2], 2.0 * math.pi) + spot))
        return np.array(robot[:2], dtype=float) + np.arange(0.0, 0.41, self.limits.step)[:, None] * (math.cos(yaw), math.sin(yaw))

    def left_to_the_turn(self, robot) -> Optional[float]:
        """m until the robot has to stop on its own way, to turn on the spot. None: before the end of this piece it need not."""

        if self.way is None or self.turns_at is None:
            return None
        x, y, yaw = self.way[self.turns_at]
        return float((x - robot[0]) * math.cos(yaw) + (y - robot[1]) * math.sin(yaw))

    def turn_there(self, robot) -> np.ndarray:
        """It has come there: the path for the turn, from where it stands now."""

        self.way_at = self.turns_at
        return self._next_piece(robot)

    def waits_long(self) -> bool:
        """In front of a door that the L2 is to look at, and for longer than that takes: there is no place from which it could."""

        return self.waiting == "not looked beside" and self.looking > self.limits.looks_long

    def looks_beside(self) -> bool:
        """It stands in front of a door for that, or turns towards it, and not for longer than it takes."""

        return self.waiting == "not looked beside" and not self.waits_long()

    def _look_ahead(self, path: np.ndarray, robot, seen: np.ndarray, spare, wedged: bool = False) -> Ahead:
        """way_through, but not again and again where it has just found nothing: that takes a quarter of a second, and longer on a slow computer."""

        if self.looked is not None:
            there, left = self.looked
            if left > 0 and math.dist(there[:2], robot[:2]) < 0.05 and abs(math.remainder(there[2] - robot[2], 2.0 * math.pi)) < 0.10:
                self.looked = there, left - 1
                return Ahead()
        tight = min(TIGHT, self.limits.own_way + 0.012)             # the noise of the small LiDAR on top
        # With its casters at a threshold it goes on before it turns: no way that turns there, and nothing better than a path that fits is looked for.
        # If it has felt it, the search knows where it is (_sills).
        on = 0.0 if self.feels else self._at_a_threshold(robot)[0]
        found, self.looked = way_through(robot, path, seen, self.limits.hands, spare, tight, wedged, ENOUGH if on else KEEPS,
                                         None if on else self.came, self.alone, self._sills(robot), tuple(held for *_, held, _ in self.held)), None
        if on and found.way is not None and not wedged:
            spot, curve, end = stage(found.way, 0)
            straight = float(np.hypot(*np.diff(curve[:, :2], axis=0).T).sum())
            if abs(spot) > TURNS_FROM or end < len(found.way) - 1 and straight < on:
                return Ahead()
        if found.stuck is not None:
            self.looked = tuple(map(float, robot[:3])), 2
            if not self.inside and not wedged:                      # in a door it does not close the door behind itself
                self._no_way_there(found.stuck, robot, seen)
        elif found.fits or found.way is not None:
            self.no_way = None
            if found.fits and found.keeps < KEEPS:                  # nothing better was found: not each second again
                self.looked = tuple(map(float, robot[:3])), 2
        return found

    def _no_way_there(self, stuck: np.ndarray, robot, seen: np.ndarray) -> None:
        """The path leads between two things where the outline does not fit in any direction. Found three times, that is no way any more (``shut``):
        whoever plans finds another one, or says that there is none. Before, it tried until somebody had to fetch it."""

        line = closed_across(stuck, seen)
        if line is None or math.dist(stuck[:2], robot[:2]) > 1.5:           # from further away it does not see enough of it
            return
        for p in self.passages:                                             # a door in line with it is the business of ``leaves_alone``
            if p.seen is not None and not p.passed and p.exact(self.limits) and p.seen.width >= self.limits.no_door:
                along, across = p.seen.local(stuck[None, :2])[0]
                if -0.35 < along < 0.35 and abs(across) < 0.15:
                    return
        before, often = self.no_way or (line, 0)
        same = max(math.dist(a, b) for a, b in zip(before, line)) < 0.25 or max(math.dist(a, b) for a, b in zip(before[::-1], line)) < 0.25
        self.no_way = line, often + 1 if same else 1
        middle = (line[0][0] + line[1][0]) / 2, (line[0][1] + line[1][1]) / 2
        if self.no_way[1] >= 3 and math.dist(middle, robot[:2]) > SHUT_FROM:
            self.shut.append(line)
            self.no_way, self.left_alone = None, math.dist(*line) - 0.10

    def way_room(self, robot) -> float:
        """m beside the outline at the narrowest place of the way that it is on, not counting where it stands now."""

        if self.way is None or self.things is None:
            return math.inf
        ahead = self.way[np.hypot(self.way[:, 0] - robot[0], self.way[:, 1] - robot[1]) >= 0.15]
        return float(self.things[0].parts(ahead).min(initial=0.5))

    def free_on(self, poses: np.ndarray, in_a_door: bool = False, came: Optional[np.ndarray] = None) -> bool:
        """In none of these poses does the robot come closer to anything than it stands now, or than it may.

        in_a_door: it has come between these posts and past these handles by a centimetre, and the motion gate sees the posts. There only the
        other things that the small LiDAR does not show count. came: for each of them the pose next to it that it has had on its way here. There
        it was as close to something as it was, and may be again: beside a leaf it knew no way on, and was not allowed the one back (whole
        software, 2026-12-29)."""

        if self.things is None:
            return True
        (things, robot), keeps, poses = self.things, KEEPS - AS_BEFORE, np.asarray(poses, dtype=float)
        if in_a_door:
            things, keeps = self.others, 0.02
        # What lies inside its outline already is lower or higher than what the robot has there, such as a handle over the mug in its hand. From inside
        # every way out leads across the edge, and so every one came closer: it stood there for 40 s (home w1_4, whole software, 2026-12-30).
        now = things.depth(np.array([robot], dtype=float), things.points)[0]
        if (inside := now < 0.0).any():
            if (things.depth(poses, things.points[inside]) < now[inside] - 0.003).any():
                return False                            # further in it does not go
            things = Things(things.points[~inside], things.hands)
        least = np.minimum(things.parts(np.array([robot], dtype=float)) - 0.003, keeps)
        if came is not None:
            least = np.minimum(least, np.maximum(things.parts(np.asarray(came, dtype=float)) - 0.007, 0.012))
        return bool((things.parts(np.asarray(poses, dtype=float)) >= least).all())

    def _still_on(self, way: np.ndarray, path: np.ndarray, robot, seen: np.ndarray) -> Optional[int]:
        """How far the robot has come on this way, None: it is not on it any more, has come to its end, or something else stands there now."""

        rest = way[self.way_at:self.way_at + 25]
        off = np.hypot(*(rest[:, :2] - robot[:2]).T)
        turned = np.abs(np.angle(np.exp(1j * (rest[:, 2] - robot[2]))))
        at = self.way_at + int((off + 0.10 * turned).argmin())
        # Its poses lie up to 6 cm apart. In the middle between two of them, 3 cm beside the way, the robot seemed to have left it.
        rest = np.column_stack([rest[:, :2], np.unwrap(rest[:, 2])])
        between = np.vstack([*((1.0 - part) * rest[:-1] + part * rest[1:] for part in (0.25, 0.5, 0.75)), rest])
        if not ((np.hypot(*(between[:, :2] - robot[:2]).T) <= 0.045) & (np.abs(np.angle(np.exp(1j * (between[:, 2] - robot[2])))) <= math.radians(14.0))).any():
            self.lost = True
            return None
        # A way that only turns, the longer way round because the shorter one is not free, ends where it begins: not before it has turned.
        if np.hypot(*(way[-1, :2] - robot[:2])) < 0.08 and abs(math.remainder(way[-1, 2] - robot[2], 2.0 * math.pi)) < math.radians(8.0):
            self.outside = way is self.outwards
            return None
        # It leads to another path: the other rules had moved that aside.
        if way is not self.outwards and np.hypot(*(path - way[-1, :2]).T).min() > 0.35:
            return None
        things = Things(seen, self.limits.hands)
        if not (way is self.outwards and self.only_out) and things.good(
                poses_on(path, robot, AHEAD)[0], np.full((1, len(things.starts)), KEEPS + AS_BEFORE)).all() and self._meets_square(
                poses_on(path, robot, REACH)[0], robot):
            return None                                 # what stood beside the path has gone, or the robot is past it
        if self.feels and not self._meets_square(way[at:], robot):
            self.lost = True                            # its drive wheels have just climbed something that this way crosses askew
            return None
        # One with 3.8 cm was given up as soon as one scan showed 3.1, for one that began the other way round (home w5_4, whole software, 2026-12-30).
        ahead = way[at + 1:at + 60]
        keeps = for_each_part(things, min(self.way_keeps, TIGHT)) - AS_BEFORE
        least = np.minimum(things.parts(np.array([robot], dtype=float)) - 0.005, keeps)
        near = np.hypot(ahead[:, 0] - robot[0], ahead[:, 1] - robot[1]) < 0.15
        fine = np.where(near, things.good(ahead, least, HELD - AS_BEFORE), things.good(ahead, keeps, HELD - AS_BEFORE))
        self.lost = not fine.all()
        return None if self.lost else at

    def _out_of_here(self, path: np.ndarray, robot, seen: np.ndarray) -> np.ndarray:
        """The path, or the next piece of the way out: a turn on the spot as far as there is room, or a curve forwards.

        Beside a door post, 36 cm from its axle, the robot had waited for somebody. The way on was 6 degrees to the right, for
        that the controller turned on the spot, the motion gate held it, and it stood there for 23 s (GitHub, 2026-12-25).
        """

        here, plan, self.off = np.array([robot], dtype=float), self.off, None
        beside = clearance(here[:, :2], seen)
        if beside > SWEEP + KEEPS + 0.005:
            return path
        # At more than 0.05 m/s the L2 wants 3 cm beside the arms and 10 cm ahead: 5 cm from a wall it held the robot for two minutes.
        self.creeps = beside < self.limits.half_width + self.limits.creeps_below
        self.precise = self.precise or self.creeps
        look, turns_from = (0.20, 0.10) if self.precise else (0.30, 0.35)
        room, turn = Room(seen, *robot[:2], self.limits.hands), towards(here, path, look)
        least = np.minimum(room.parts(here) - 0.001, KEEPS)
        self.turns = bool(abs(turn[0]) > turns_from)
        if self.turns:
            free = self.clear = bool(can_turn(room, here, turn, least)[0])
            if free and not self._may_turn(robot, float(turn[0])):          # a way of its own that turns somewhere else, or back
                self.clear, self.wedged = False, True
                return path
        else:                                           # only what is beside it. In front of it somebody may stand, and then it waits
            ahead = np.vstack([moved(here, 0.0, step, 2.0 * math.sin(turn[0]) / look) for step in (0.03, 0.06)])
            free, self.clear = (room.parts(ahead) >= least)[:, SIDES].all(), bool(room.good(ahead, least).all())
        if free:
            return path
        if plan is None or not self._still_leads_out(plan, path, here, room, look):
            plan, self.off_at = way_off(robot, path, room, look), 0
        if plan is None or len(plan) < 2:
            self.wedged = True
            return path
        self.off, self.creeps, self.clear = plan, True, True
        rest, self.precise = self.off[self.off_at:], True
        moves = np.hypot(*np.diff(rest[:, :2], axis=0).T) > 0.001
        begin = int(moves.argmax()) if moves.any() else len(moves)          # so many turns on the spot come first
        turn = rest[begin, 2] - rest[0, 2] - math.remainder(robot[2] - rest[0, 2], 2.0 * math.pi)
        if begin and abs(turn) > 0.13:                                      # the controller turns the shorter way: never told more than 100 degrees
            yaw, start = robot[2] + max(-1.75, min(1.75, turn)), np.array(robot[:2], dtype=float)
            return start + np.arange(0.0, 0.41, self.limits.step)[:, None] * (math.cos(yaw), math.sin(yaw))
        self.inside = True                                                  # that controller only drives curves
        end = begin + (int((~moves[begin:]).argmax()) if (~moves[begin:]).any() else len(moves) - begin)
        yaw, way = rest[end, 2], rest[begin:end + 1, :2]
        return np.vstack([way, way[-1] + np.arange(self.limits.step, 0.31, self.limits.step)[:, None] * (math.cos(yaw), math.sin(yaw))])

    def _may_turn(self, robot, turn: float) -> bool:
        """Does the L2 let it turn so far on the spot? Nothing that only it sees may come nearer than 4 cm to the arms or the rear, 5 cm to arms that carry, but
        what is nearer already it may turn away from (owner, 2026-12-30). Until then its governor wanted room for 18 degrees more.

        In a door 94 cm wide the handle on the open leaf stood beside its right arm. It was to turn left by 21 degrees, with 4.6 cm to spare, and stood
        there for 11 s, twice (home w4_3, whole software, 2026-12-30)."""

        if len(self.alone) == 0 or abs(turn) < 0.02:
            return True
        far = abs(turn) + SWING_ROUND
        looks = robot[2] + math.copysign(1.0, turn) * np.linspace(0.0, far, int(far / 0.05) + 2)
        poses = np.stack([np.full(len(looks), robot[0]), np.full(len(looks), robot[1]), looks], axis=1)
        beside = Things(self.alone, self.limits.hands).parts(poses)[:, SIDES] - 0.001 * SWING_HANDS * self.limits.hands * np.array([1.0, 0.0, 1.0, 0.0])
        return bool((beside >= np.minimum(beside[0], 0.001 * SWING_LEAST) - 0.001).all())

    def _still_leads_out(self, plan: np.ndarray, path: np.ndarray, here: np.ndarray, room: Room, look: float) -> bool:
        """The robot is still on this way out, it is still free, and at its end the robot looks along the present path.

        Without the last it turned by 300 degrees for a path that had long been another one (whole software, 2026-12-25).
        """

        rest = plan[self.off_at:self.off_at + 8]
        beside = np.hypot(*(rest[:, :2] - here[0, :2]).T) + 0.15 * np.abs(np.angle(np.exp(1j * (rest[:, 2] - here[0, 2]))))
        self.off_at += int(beside.argmin())
        ahead = plan[self.off_at + 1:]
        least = np.minimum(room.parts(here) - 0.005, KEEPS - 0.006)         # noise alone does not end it
        return (beside.min() < 0.06 and len(ahead) > 0 and room.good(ahead, least).all()
                and abs(towards(plan[-1:], path, look)[0]) < math.radians(25.0))

    def _through_the_doors(self, robot, scan: np.ndarray, more: np.ndarray) -> np.ndarray:
        """The path to drive. Without a door on it, it is the planner's path, point for point.

        more: obstacles that the scan does not show (seen_by_the_l2_alone). Doors are measured without them. What stands
        out at the edge of a narrow lane, such as a door handle, comes from ``look_beside``.
        Sets ``precise`` (a narrow door is near: drive slowly and exactly), ``inside`` (the arms are between its posts or
        beside its leaf: no turning on the spot any more), ``over`` (its casters may be on a threshold: no steering at all),
        and ``waiting`` (why the path ends in front of a door, or "").
        """

        ahead = [p for p in self.passages if not p.passed]
        for p in ahead:
            # There one view alone decides nothing: beside posts and leaf the noise is a few centimetres.
            q = np.abs((p.seen or p.door).local(more))
            at_the_edge = (q[:, 0] < self.limits.longest) & (np.abs(q[:, 1] - self.limits.half_width) < 0.10)
            if len(more) and len(known := jut_points(p.seen or p.door, p.beside(self.limits))):
                at_the_edge |= np.sqrt(((more[:, None] - known[None]) ** 2).sum(-1).min(axis=1)) < 0.06          # a known handle, however far it comes
            more = more[~at_the_edge] if p.narrow(self.limits) or p.beside(self.limits) else more
        more = np.vstack([more, self._handles_near(robot, scan, all_=False)])
        self.waiting, self.too_late, reasons, near = "", False, [], []
        for p in ahead:
            door = p.seen or p.door
            along, across = p.door.local([robot[:2]])[0]
            narrow = p.narrow(self.limits)
            if -max(self.limits.before, p.used.join if p.used else 0.0) - 0.3 < along and abs(across) < 0.6:         # until it is passed
                near.append(p)
            close = math.hypot(along, across) < 1.5
            reasons.append("not measured" if narrow and p.seen is None and close else
                           "too narrow" if narrow and p.seen is not None and door.width < self.limits.narrowest else
                           "not looked beside" if self.with_l2 and close and along < -0.30 and p.handle_unknown(self.limits) else "")
        # What lies behind the robot is done. A path that may still leave the planner's path there does not come past it.
        coming = self.fine[self.at:self.at + int(1.5 / self.limits.step)]
        self.at += int(np.hypot(coming[:, 0] - robot[0], coming[:, 1] - robot[1]).argmin())
        # Not while it is still in the one before: it turned towards the next with its casters at the edge of the threshold, the
        # wheels slipped, and it went back three times and gave up (calculated drive, 2026-12-24).
        first = next((i for i, why in enumerate(reasons) if why), None)
        if first is not None and reasons[first] == "not looked beside" and all(p.left(robot, self.limits) for p in ahead[:first]):
            if (path := self._look_first(ahead[first], robot, np.vstack([scan, more]))) is not None:
                self.waiting, self.last, self.inside, self.over = "not looked beside", None, False, False
                self.precise = any(p.exact(self.limits) for p in near)
                return path
            if not ahead[first].handle_unknown(self.limits):
                reasons[first] = ""
        # On the way round a handle every answer is worked out afresh: only so it makes up for what the controller cut off.
        if (any(reasons) or self.renew or any(self._moves_over(p, robot) or self._on_its_line(p, robot) for p in near)
                or not self._still_fits(ahead, robot, scan, more)):
            anew = self._anew(ahead, reasons, robot, scan, more)
            if anew is not self.last:
                self.last = self.made = anew
        for p in near:
            on = self.last is not None and not self.waiting
            p.squares = on and self._squares_up(p, robot)
            if p.squares:
                self.last = self.made = straight_on(self.last, p.used, robot, p.after, p.far(), self.limits)
            elif on and self._turns_straight(p, robot):
                self.last = self.made = turn_straight(self.last, p.used, robot, p.after, p.far(), self.limits)
        self.precise = any(p.exact(self.limits) for p in near)
        inside = [(p, p.used.door.local([robot[:2]])[0]) for p in near if p.exact(self.limits) and p.fitted]
        self.inside = any(-0.15 < along < p.after for p, (along, _) in inside) or any(
            p.exact(self.limits) and p.holds_the_arms(robot, self.limits) for p in near)         # also where no way leads on
        # The first caster at the edge turns the robot a little. Steering against it jams the second one, and the wheels
        # spin. So it lets go until both are over: straight on from here.
        threshold = next((p for p, (along, across) in inside if abs(across) < 0.12 and
                          self.limits.over_from < along < p.used.steers_again(p.far(), self.limits) - 0.015), None)
        if threshold is not None and self.feels and len(robot) > 2 and not self._still_to_climb(threshold, robot):
            threshold = None                            # its drive wheels have felt none, or the casters are over it
        self.over = threshold is not None and (not self.waiting or threshold is not self.waits_at)      # it may wait for a later door
        self.renew = self.over or bool(self.waiting)
        if self.over and len(robot) > 2:
            return self._over_the_threshold(threshold, robot)
        return self.last

    def room_beside(self, robot, seen: np.ndarray) -> float:
        """So near the path of the planner comes to something that the LiDARs see, on the next 2 m, m. Not in line with a door: there it has its own."""

        way = self.fine[self.at:self.at + int(2.0 / self.limits.step)]
        way = way[np.hypot(way[:, 0] - robot[0], way[:, 1] - robot[1]) > 0.20]          # where it stands it stands
        for p in self.passages:
            q = (p.seen or p.door).local(way)
            way = way[(q[:, 0] < -self.limits.before) | (q[:, 0] > p.after) | (np.abs(q[:, 1]) > 0.35)]
        # Nor beside a low thing where it fits through on the middle line, also while the robot is still in a door before it. When it asked
        # there for another path, that began in the door once more, and the robot turned to and fro behind it (whole software, 2026-12-25).
        for gap in (middle_of(views) for views in self.low if len(views) > 1):
            if gap.width < 2 * (self.limits.half_width + self.limits.margin):
                continue
            q = gap.local(way)
            way = way[(q[:, 0] < -0.60) | (q[:, 0] > gap.length + PAST) | (np.abs(q[:, 1]) > 0.35)]
        if len(way) == 0:
            return math.inf
        return clearance(way, seen[np.all((seen > way.min(axis=0) - 0.6) & (seen < way.max(axis=0) + 0.6), axis=1)])

    def passages_ahead(self) -> List[Passage]:
        return [p for p in self.passages if not p.passed]

    def leaves_alone(self, robot) -> bool:
        """Is there one more narrow place that it leaves alone from now on (``shut``)? The next one on the path that it has measured, if the way
        round it is only a little longer. However long that is, if the place is narrower than any door, the robot was stuck in it twice, or it waits in
        front of it in vain.

        Through a narrow place it drives slowly and close to both sides, and first it stops to look. That takes longer than a few metres more.
        Not while it stands in it or in another one: whoever plans the way could not begin beside a closed place.
        """

        if self.left_alone is not None:                 # just closed, because its outline does not fit there (``_no_way_there``)
            self.width_left, self.left_alone = self.left_alone, None
            return True
        p = next((p for p in self.passages if not p.passed), None)
        in_vain = self._waits_in_vain(p, robot)
        if p is None or p.seen is None and not in_vain or self.inside or self.over or not p.narrow(self.limits):
            return False
        place = p.seen or p.door
        along, across = place.local([robot[:2]])[0]
        if along > -SHUT_FROM and abs(across) < place.width:
            return False
        line = tuple(tuple(map(float, place.world(0.0, side * (place.width / 2 + 0.05)))) for side in (1, -1))
        if self._is_among(line, self.shut):
            return False
        if p.detour is None:
            # Any way round, and one without another narrow place. A place of 66 cm and more it left alone for any that was not much longer. In 7 of 36
            # such orders it arrived, in 505 of 551 others (counter-check, rounds 5 and 6): the way round was as narrow, and it went to and fro.
            length = lambda closed, room=ROOM: length_of_the_way(self.floor, robot[:2], self.path[-1], closed, room)                 # noqa: E731
            p.detour = (math.inf,) * 2 if self.floor is None else tuple(length([*self.shut, line], room) - min(length(self.shut), 1e6) for room in (ROOM, EASY))
        chooses = bool(not in_vain and p.seen.width >= self.limits.no_door and p.tried <= 1)
        if not p.detour[chooses] < (self.limits.roundabout if chooses else math.inf):
            return False
        if chooses and p.seen.width >= self.limits.good_enough or (chooses or in_vain) and self._is_among(line, self.needed):
            return False
        self.shut.append(line)
        if chooses or in_vain:                          # should no other way lead there after all, it waits here as before
            self.by_choice.append(line)
        self.width_left = place.width
        return True

    def _waits_in_vain(self, p: Optional[Passage], robot) -> bool:
        """It has stood in front of this narrow place for ``looks_long`` answers, and either it cannot measure it from there or no way leads through.

        Between a leaf and a coffee table it waited until the order failed, with more than a metre of room on the other side of the table: the LiDAR
        saw one leg of it at most, so the gap was never measured, or the L2 saw its top stand out into the way (3 of 597 calculated drives, home 1,
        2027-01-02). Somebody who stands in a door for so long, or a door that is closed, is no other case."""

        if p is None or self.waiting not in ("not measured", "blocked", "too narrow"):
            self.waits_since = None
            return False
        door, pose, answers = self.waits_since or ((math.inf, math.inf), robot, 0)
        if (math.dist(door, (p.door.x, p.door.y)) > 0.30 or math.dist(pose[:2], robot[:2]) > 0.05
                or abs(math.remainder(pose[2] - robot[2], 2.0 * math.pi)) > math.radians(5.0)):
            pose, answers = robot, 0                    # it still comes nearer, or turns, or has gone back for another run at it
        self.waits_since = (p.door.x, p.door.y), tuple(pose), answers + 1
        return answers + 1 > self.limits.looks_long

    @staticmethod
    def _is_among(line: tuple, others: List[tuple]) -> bool:
        return any(math.dist(line[0], a) + math.dist(line[1], b) < 0.6 or math.dist(line[0], b) + math.dist(line[1], a) < 0.6 for a, b in others)

    def opens_again(self) -> None:
        """No way leads to the goal without the narrow places that it has left alone, or the drive is over: first those are open again that it only
        did not choose, and this time it goes through them. If still nobody finds a way, all of them.

        It left a door of 74 cm alone. The way round was barred by something else, and so all was open again, and it left that door alone once more:
        to and fro for 20 minutes, four orders long (home w4_4, whole software, 2026-12-30)."""

        self.shut, self.needed, self.by_choice = [line for line in self.shut if line not in self.by_choice] if self.by_choice else list(self.given_up), [
            *self.needed, *self.by_choice], []

    def _where_it_fails(self, robot) -> Optional[tuple]:
        """A line across the narrowest place on the next 1.5 m of its way, ((x, y), (x, y)). None: nothing narrow lies there."""

        if self.things is None or self.path is None or len(robot) < 3:
            return None
        way = self.was_on[0] if self.was_on is not None else np.empty((0, 3))
        ahead = way[(way[:, :2] - robot[:2]) @ (math.cos(robot[2]), math.sin(robot[2])) > 0.10]
        if len(ahead) < 5:
            poses, far = poses_on(np.vstack([[robot[:2]], self.fine[self.at + 1:]]), robot, 1.5)
            ahead = poses[far > 0.10]
        ahead = ahead[np.hypot(ahead[:, 0] - robot[0], ahead[:, 1] - robot[1]) < 1.5]
        return closed_across(ahead[int(self.things[0].parts(ahead).min(axis=1).argmin())], self.around) if len(ahead) else None

    def goes_round(self, robot) -> bool:
        """It has gone back here several times. Does another way lead to its goal, however long? Then this place is left alone like one that it does not
        choose: should whoever plans find none after all, it is open again (``opens_again``).

        It used to give the place up right away. Of 159 possible orders in which it had gone back four times or more at one place 10 arrived then. Before
        that rule, when it tried on, it was 13 of 46, the last of them after the ninth time (counter-check, rounds 7 to 9 and 4 to 6, 2026-12-30).

        Not while it stands in that place itself: behind the line every way leads on, and none could begin there. Between a clothes horse and a table it
        closed the gap right under itself (home w6_4, whole software, the same day)."""

        line = self._where_it_fails(robot)
        if (line is None or self.floor is None or self._is_among(line, [*self.shut, *self.needed]) or from_a_line(np.array([robot[:2]]), line)[0] < SHUT_FROM
                or not math.isfinite(length_of_the_way(self.floor, robot[:2], self.path[-1], [*self.shut, line]))):
            return False
        self.by_choice, self.shut, self.width_left = [*self.by_choice, line], [*self.shut, line], math.dist(*line) - 0.10
        self.way = self.outwards = self.was_on = None
        return True

    def gives_up(self, robot) -> bool:
        """It has tried here again and again, and knows no other way: for this goal that place is closed, and whoever plans says that there is none.

        After the tenth time none of 8 possible orders arrived (counter-check, rounds 4 to 6, 2026-12-30)."""

        line = self._where_it_fails(robot)
        if line is None or self._is_among(line, self.given_up):
            return False
        self.given_up, self.shut, self.width_left = [*self.given_up, line], [*self.shut, line], math.dist(*line) - 0.10
        self.way = self.outwards = self.was_on = None
        return True

    def another_goal(self) -> bool:
        """What it has given up counts for one goal only. Was there anything?"""

        had, self.shut, self.given_up = bool(self.given_up), [line for line in self.shut if line not in self.given_up], []
        return had


    def plan_anew(self, robot, seen: np.ndarray, now: float) -> bool:
        """Something stands so near the path that the robot would stop beside it. The planner may know a better way.

        It keeps a path until something stands within the circle it knows, 0.26 m; the arms need 0.31. It had planned while the robot looked
        the other way, then the L2 saw shoes 0.32 m beside the path, and only after the robot had stood there it planned anew, up to
        17 times (whole software, Zuhause 3, 2026-12-25). Three times at most, 2 s apart: there may be no better way.
        """

        if self.outside:                                 # out of a place from which nothing led on: from here on there may be a better way
            self.outside = False
            return True
        if self.turns_behind is not None:                # through the door, and there is room to turn round: from here back to where it was sent
            door, behind = self.turns_behind
            return bool(door.local([robot[:2]])[0, 0] > behind) and self._can_turn_round(robot, seen, self.passages)
        if self.room_beside(robot, np.vstack([seen, self._handles_near(robot, seen)])) > self.limits.half_width + self.limits.margin:
            self.asked = []
        elif (not self.inside or self.way is not None) and len(self.asked) < 3 and (not self.asked or now - self.asked[-1] > 2.0):
            self.asked.append(now)
            return True
        return False

    def _moves_over(self, p: Passage, robot) -> bool:
        """It is on its way round a handle behind the door, or on the threshold before that (to_the_side)."""

        return bool(p.fitted and p.used is not None and p.used.handle_behind and p.behind_it(robot) > -math.inf
                    and self.limits.over_from < p.used.door.local([robot[:2]])[0, 0] < p.used.leave)

    @staticmethod
    def _on_its_line(p: Passage, robot) -> bool:
        """It is on the roomiest line through a narrow door: every answer searches it anew, from where the robot is by then."""

        return bool(p.fitted and p.used is not None and p.used.course is not None and -0.50 < p.behind_it(robot) < p.after)

    def _turns_straight(self, p: Passage, robot) -> bool:
        """Its arms come between the posts of a narrow door, or are there: every answer says from where it stands by then how to turn straight."""

        along, across = p.used.door.local([robot[:2]])[0] if p.fitted and p.used is not None else (math.inf, 0.0)
        return bool(len(robot) > 2 and p.exact(self.limits) and self.limits.arms[0] - SETTLES < along < min(self.limits.over_from, p.far() + self.limits.arms[1])
                    and p.used.course is None and abs(across) < 0.08 and abs(math.remainder(robot[2] - p.used.door.yaw, 2.0 * math.pi)) < self.limits.askew)

    def _squares_up(self, p: Passage, robot) -> bool:
        """The motion gate held it between the posts, for askew it would lean when one wheel leaves the threshold (``Margin.leans``). It turns straight on
        the spot, and then goes straight on until its arms are out.

        It went back and came again three times instead, just as askew, until the order failed (calculated drive, home 40, 2027-01-02). On the spot both
        wheels come to stand level on the threshold, and the casters are still in front of the wall, where they may turn. Only where it was held: whoever
        gets through as he is stays nearer to the middle without it."""

        if len(robot) < 3 or not p.fitted or p.used is None or not p.exact(self.limits):
            return False
        along, across = map(float, p.used.door.local([robot[:2]])[0])
        askew = abs(math.remainder(robot[2] - p.used.door.yaw, 2.0 * math.pi))
        if not ARMS_IN < along < p.far() + self.limits.arms[1] or abs(across) > 0.05 or askew > self.limits.askew:
            return False
        return p.squares or self.stood_for >= 1.0 and askew > AIMS_FROM and self.margin().leans(robot)

    def _over_the_threshold(self, p: Passage, robot) -> np.ndarray:
        """Straight on until the casters are about to leave it, and then as the last path, which begins to move over only there.

        The controller Over looks 0.7 m ahead and so turns by 1 degree a second at most. But the way past the handle is on the
        path already: when the next answer came 2 s late, straight ahead alone brought the arm in front of the handle.
        """

        ahead = np.array([math.cos(robot[2]), math.sin(robot[2])])
        off = self._off_the_threshold(p, robot)
        self.over_for = math.dist(off[:2], robot[:2])
        straight = np.array(robot[:2]) + np.arange(0.0, self.over_for + 1e-6, self.limits.step)[:, None] * ahead
        # Only what lies ahead on the path. A route that began in another room behind the same wall is behind the threshold there
        # as well: the path leapt to it, and the robot turned towards the leaf (simulation, 2026-12-24).
        coming = self.last[int(np.hypot(*(self.last - robot[:2]).T).argmin()):]
        behind = p.used.door.local(coming)[:, 0] > p.used.door.local([off[:2]])[0, 0] + 0.5 * self.limits.step
        rest = coming[int(behind.argmax()):] if behind.any() else coming[:0]
        if p.used.handle_behind and len(rest) > 1:
            return np.vstack([straight, rest])
        # Without a handle only what the line does beside the leaf, and from its end straight on: the way to the next door, round the corner
        # in the same hall, was near enough for the controller to turn towards it, 19 degrees askew with the casters still on the
        # threshold. The wheels slipped, and the robot stuck (calculated drive, 2026-12-24).
        leaves = np.abs(p.used.beside(rest)[:, 1]) > 0.01 if p.used.course is not None else np.ones(len(rest), dtype=bool)
        rest = rest[:int(leaves.argmax())] if leaves.any() else rest
        if len(rest) > 1:
            yaw = p.used.door.yaw + p.used.slope(float(p.used.door.local(rest[-1:])[0, 0]) - 0.02)
            straight, ahead = np.vstack([straight, rest]), np.array([math.cos(yaw), math.sin(yaw)])
        far = np.arange(self.limits.step, 0.70 - math.dist(straight[-1], robot[:2]) + 1e-6, self.limits.step)
        return np.vstack([straight, straight[-1] + far[:, None] * ahead])

    def _off_the_threshold(self, p: Passage, robot) -> tuple:
        """(x, y, yaw) of the robot as soon as it may steer again, driving straight on until then."""

        along = float(p.used.door.local([robot[:2]])[0, 0])
        yaw = robot[2] if len(robot) > 2 else p.used.door.yaw
        way = max(0.0, p.used.steers_again(p.far(), self.limits) - along) / max(0.5, math.cos(yaw - p.used.door.yaw))
        return robot[0] + way * math.cos(yaw), robot[1] + way * math.sin(yaw), yaw

    def _look_first(self, p: Passage, robot, obstacles: np.ndarray) -> Optional[np.ndarray]:
        """In front of the middle of the door, there facing it and standing still. None: it is not that near yet.

        The place does not change any more: with a new one every second the robot turned to and fro on the spot, and while
        it turns, the L2 does not count. From the middle it then goes straight in; 0.24 m beside it, it had to turn away
        from the door and back again, close to the wall of the hall (simulation, 2026-12-23).
        """

        along, across = map(float, p.seen.local([robot[:2]])[0])
        if along < -1.3 or abs(across) > 0.60 and not p.holds:
            return None
        ahead = np.array([math.cos(p.seen.yaw), math.sin(p.seen.yaw)])
        if p.place is None:
            room = lambda at: min(0.60, clearance(p.seen.world(at)[None], obstacles))       # noqa: E731
            p.place = max((along, *np.arange(-0.85, -0.44, 0.05)), key=lambda at: room(at) - 0.3 * abs(at - along))
        p.holds = p.holds or abs(across) < 0.10
        if not p.holds:
            # The controller calls a goal reached 0.15 m before it, so the goal is a little beyond the middle.
            way = resample([robot[:2], p.seen.world(p.place, -math.copysign(0.10, across))], self.limits.step)
            # Where it stands and looks, it also has to turn. In front of the gap between a sofa and the end of a leaf it could not, 31 cm beside the
            # sofa: it turned round there as far as it went, could then go neither on nor back, and stood there for good (GitHub, home 50, 2026-12-29).
            if clearance(way, obstacles) > self.limits.half_width + self.limits.margin and clearance(way[-1:], obstacles) > SWEEP + KEEPS:
                return np.vstack([way, way[-1] + 0.02 * ahead])
            # Then from here, and for good: where the way was just as wide as needed, the noise of the LiDAR opened and shut it, and the robot
            # turned to and fro in front of the bathroom door until the order ended (calculated drive, invented home 12, 2026-12-29).
            if p.glanced >= p.looks_asked(self.limits):
                p.looked = p.glanced                    # there is no better place than those from which it has looked. Half a metre beside the door it stood
                return None                             # for good instead, for from there no line led through (calculated drive, home 40, 2027-01-02)
            p.holds = True
        return np.array(robot[:2]) + np.array([(0.0, 0.0), (1.0, 1.0)]) * ahead * 0.02

    def _anew(self, ahead: List[Passage], reasons: List[str], robot, scan: np.ndarray, more: np.ndarray) -> np.ndarray:
        """reasons: why the robot must not drive into each of these doors now, or ""."""

        path, keep = self.path, 0
        if ahead:
            path, keep = np.vstack([self.fine[:self.at], robot[:2], self.fine[self.at + 1:]]), self.at
        for p, following, why in zip(ahead, ahead[1:] + [None], reasons):
            door, standing = p.seen or p.door, p is ahead[0]
            exact = p.seen is not None and p.narrow(self.limits)
            seen = [calm(door, scan, p.picture), self.walls[np.hypot(self.walls[:, 0] - door.x, self.walls[:, 1] - door.y) > NEAR]]
            obstacles = np.vstack([*(seen if p.seen is not None else [self.walls]), more])
            p.bent, short = p.beside(self.limits), frozenset()
            behind = p.behind_it(robot)

            def line(out: dict, obstacles: np.ndarray, before: Optional[float] = None) -> Optional[tuple]:
                return straighten(path, door, obstacles, self.limits, keep,
                                  following and (following.seen or following.door), standing, out, p.start,
                                  behind if behind > p.far() + self.limits.arms_behind else None, robot if len(robot) > 2 else None,
                                  p.far() if p.seen is not None else None,
                                  p.used if p.fitted else None, 0.70 if exact else p.reach(),
                                  0.0 if exact and p.real else self.limits.margin - self.limits.side_tight, before)

            # Between the posts it keeps to the kind of way on which it came in: past the handle or turning off before it. For one answer the way behind may
            # seem shut, and in the middle of the bend round that handle an arm is beside it.
            rear = {key: jut.begin for key, jut in p.bent.items() if key[0] > 0} if exact else {}
            inside = p.fitted and p.used is not None and behind > ARMS_IN
            if inside and p.turns_off and not why and behind > p.after - 2 * self.limits.step:
                p.passed, p.fitted = True, False        # it is where it turns off: the rest is the planner's
                continue
            made = line(p.bent, obstacles, min(rear.values())) if inside and p.turns_off and rear and not why else None
            turns_off = made is not None
            made = made if turns_off or why else line(p.bent, obstacles)
            if made is not None and not p.real and made[3].room(obstacles, self.limits, p.bent, behind - 0.14 if behind > -0.16 else -0.30, p.far(), p.reach()) < TIGHT:
                made = None                             # no door: the usual 3 cm on both sides, and the noise of the LiDAR
            if made is None and not why and (short := not_reached(door, p.bent, obstacles, self.limits, p.far())):
                made = line({key: jut for key, jut in p.bent.items() if key not in short},
                            np.vstack([obstacles, jut_points(door, {key: p.bent[key] for key in short})]))
            if made is None and not why and rear and not inside:
                made = line(p.bent, obstacles, min(rear.values()))              # otherwise it would wait in front of this door
                turns_off = made is not None
            short = frozenset(rear) if turns_off else short
            if made is None and not why and exact:
                if p.fitted and behind > p.after - 2 * self.limits.step:
                    p.passed, p.fitted = True, False    # not blocked but through: no straight run ends behind the robot
                    continue
                why = "blocked"
                handles = [jut.begin for (where, _), jut in p.passes().items() if where > 0]
                self.too_late = bool(handles) and self.limits.over_from < behind < min(handles) - 0.05        # only back leads on
            along, across = p.door.local([robot[:2]])[0]
            on_it = p.used is not None and -max(0.6, p.used.handle_to + 0.3) < along < max(0.6, p.used.leave) and abs(across) < 0.4
            if made is None and p.fitted and self.last is not None and on_it:
                return self._gone_along(p, door)        # never change the path between the posts for lack of a measurement
            p.fitted, p.used, p.start = made is not None, *(made[3:] if made is not None else (None, None))
            p.short_of, p.turns_off = short if made is not None else frozenset(), turns_off
            if why:
                self.waiting, self.waits_at = why, p
                if p.holds_the_arms(robot, self.limits):
                    return self._stands(robot)          # not on the planner's path: that knows neither leaf nor handle
                if standing and why == "blocked" and self._stands_before(p, robot):
                    return self._stands((*robot[:2], p.seen.yaw))
                path = up_to(path, door, obstacles, self.limits, keep, standing)
                break
            if made is not None:
                path, keep, p.after = made[:3]
        if not self.waiting and not any(p.fitted for p in ahead):
            path = self.path
        for p in ahead:
            if p.fitted:
                if p.used.course is not None:
                    continue                            # it begins where the robot is, and is the way over already
                obstacles = np.vstack([scan if p.seen is not None else self.walls, more, jut_points(p.used.door, p.bent)])
                if not self._moves_over(p, robot):
                    path = ease_in(path, p.used, robot, p.after, obstacles, self.limits, p.exact(self.limits))
                    continue
                path, room = to_the_side(path, p.used, self._off_the_threshold(p, robot), p.after, self.limits, p.passes())
                if room < self.limits.past_late and p.used.door.local([robot[:2]])[0, 0] < p.used.handle_behind - 0.05:
                    self.waiting, self.waits_at, self.too_late = "blocked", p, True
                    return self._stands(robot)
        return path

    def _stands_before(self, p: Passage, robot) -> bool:
        """It has looked at this door from the front, and stands there: then it goes on facing it while it finds no line.

        Whether one fits is often a matter of 2 mm, and the next look finds it. But it was sent back to the path along the hall each time, so it turned
        away from the door and back again for a minute, and while it turns no look counts (calculated drive, home 40, 2026-12-30). faced: for so many
        looks in vain. Beside a toy car it stood 8 cm beside the line and 11 degrees askew. That no look puts right, only another run at it: it
        stood there for 70 s (home w3_4, whole software, the same day)."""

        if len(robot) < 3 or p.seen is None:
            return False
        along, across = map(float, p.seen.local([robot[:2]])[0])
        faces = abs(math.remainder(robot[2] - p.seen.yaw, 2.0 * math.pi)) < math.radians(45.0)
        if not (-1.3 < along < -0.30 and abs(across) < 0.60 and (p.holds or faces)):
            self.faced = None
            return False
        moved = self.faced is None or math.dist(self.faced[0], robot[:2]) > 0.05
        self.faced = (tuple(map(float, robot[:2])), 1) if moved else (self.faced[0], self.faced[1] + 1)
        return True

    def _gone_along(self, p: Passage, door: Door) -> np.ndarray:
        """The last path, but where the door is now.

        A threshold had turned the robot by 10 degrees, and from there no new line was found. It kept the last one, which still lay
        where the door had seemed to be before, and drove 10 degrees beside it, into the handle (calculated drive, 2026-12-24).
        """

        q = p.used.door.local(self.last)
        there = (np.abs(q[:, 1]) < 0.6) & (q[:, 0] > -1.5) & (q[:, 0] < p.after + 0.5 * self.limits.step)
        moved = self.last.copy()
        moved[there] = door.world(q[there, 0], q[there, 1]).T
        if np.abs(moved - self.last).max() < 0.002:
            return self.last
        p.used = replace(p.used, door=door)
        return moved

    @staticmethod
    def _stands(robot) -> np.ndarray:
        """A path that ends where the robot is."""

        ahead = np.array([math.cos(robot[2]), math.sin(robot[2])]) if len(robot) > 2 else np.array([1.0, 0.0])
        return np.array(robot[:2]) + np.array([[0.0], [0.02]]) * ahead
