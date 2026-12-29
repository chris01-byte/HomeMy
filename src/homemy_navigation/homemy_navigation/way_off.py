"""Away from a wall, a post or a table beside which there is no room to turn on the spot.

Pure numpy and scipy, no ROS. door_path.py decides when it is needed and drives it.

Turning, the rear corners of the base and the hanging arms sweep 0.343 m around the axle, and 3 cm more must be free. With an arm
3.6 cm beside the leg of a chair the robot could therefore not turn towards its path. The controller tried nothing else: it stood for
two minutes, and the mission gave up (whole software, 2026-12-25). Of 120 random places right beside walls, posts and furniture a few turns
and gentle curves forwards lead out of 50. From the others only the way back does (``door_path.WayBack``).

The search: from where the robot stands, turns by 10 degrees and curves of 5 cm, all about a second long, until it can turn
towards its path and go on, or at least turn as it likes: from there the path is another one. Every step is checked with the real outline against what the LiDARs see. The axle is near the front:
ahead of it the robot sweeps only 0.25 m, so beside a wall there is often room to turn the other way round, the nose past the wall.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

import numpy as np
from scipy.ndimage import distance_transform_edt

ARMS = (-0.1396, -0.0416, 0.31)         # m from the axle: the hanging arms from there to there, and so far to each side
# Corners of a hand that carries something, ahead of the hanging arm, left side (carrying_hands in homemy_description/config/geometry.yaml)
HAND = ((0.0, 0.311), (0.045, 0.311), (0.090, 0.311), (0.135, 0.311), (0.182, 0.293), (0.214, 0.250), (0.214, 0.218), (0.182, 0.178))
BASE = (-0.1906, 0.0094, 0.15, 0.10)    # the middles of the round corners of the base, and their radius (as in door_line.py)
SWEEP = 0.3425                          # so far around the axle everything sweeps that turns
AHEAD = (0.02, 0.16, 0.28)              # the stop zone of the L2 at creeping speed: in front of the arms and the base, and so far to each side
BESIDE = 0.33                           # and beside the hanging arms and 6 cm in front of them
TURN, STEP = math.radians(10.0), 0.05   # rad and m of one move
BENDS = (0.0, 0.8, -0.8, 1.8, -1.8, 3.5, -3.5)          # 1/m; at 0.05 m/s that is up to 0.18 rad/s
# m that must stay free, and its price in moves. The motion gate wants 3 cm, but in every scan, and after a stop for 0.5 s without a break: with
# 1 cm of noise it held an arm 4.0 cm from a wall in 14 of 100 scans, at 3.6 cm in 86, and the robot stood there for 100 s (2026-12-25).
KEEPS = 0.042
# So far the gate looks ahead, along the present command and not along the plan: 1 s. At the end of a turn that is 11 degrees too far.
LATER_TURN, LATER = 0.2, 0.05           # rad and m
ROOMS = ((0.052, 0), (KEEPS, 4))
ROUND = 3                               # and the price of turning the other way round: nobody expects it
ANYWHERE = 3                            # and of a place where it has room to turn as it likes, but cannot yet go on along its path
FURTHEST, MOVES, MOST = 0.8, 40, 400    # m from the start, moves one after the other, and so many places at once
CELL = 0.005


def _edge(hands: bool = False) -> Tuple[np.ndarray, np.ndarray]:
    """(points on the outline, which part each belongs to). Parts: an arm or a side of the base may already stand too close
    to something; then only it must not come closer still."""

    back, front, outer = ARMS
    arm = [(x, outer) for x in np.linspace(back, front, 5)] + [(back, 0.285), (front, 0.285), *HAND * hands]
    corner = [(x + BASE[3] * math.cos(a), BASE[2] + BASE[3] * math.sin(a)) for x, turns in ((BASE[0], (95, 116, 138, 159, 180)), (BASE[1], (0, 21, 42, 64, 85)))
              for a in map(math.radians, turns)]
    flat = [(-0.165, 0.25), (-0.015, 0.25)]
    ends = [(x, y) for x in (BASE[0] - BASE[3], BASE[1] + BASE[3]) for y in (0.0, 0.05, 0.10)]
    points, parts = [], []
    for side in (1.0, -1.0):
        for part, those in enumerate((arm, [p for p in corner + flat if p[0] < -0.09], [p for p in corner + flat if p[0] >= -0.09], ends)):
            points += [(x, side * y) for x, y in those]
            parts += [part + 4 * (side < 0)] * len(those)
    order = np.argsort(parts, kind="stable")
    return np.array(points)[order], np.array(parts)[order]


def _zone() -> np.ndarray:
    """Circles of 3 cm along the rim of the L2's stop zone, (x, y)."""

    rim = [(AHEAD[1] - ZONE_R, y) for y in np.linspace(-AHEAD[2] + ZONE_R, AHEAD[2] - ZONE_R, 11)]
    rim += [(x, side * (AHEAD[2] - ZONE_R)) for x in (0.05, 0.09) for side in (1, -1)]
    rim += [(x, side * (BESIDE - ZONE_R)) for x in (-0.12, -0.065, -0.01) for side in (1, -1)]
    return np.array(rim)


ZONE_R = 0.03
EDGE, PARTS = _edge()
CARRYING, CARRYING_PARTS = _edge(hands=True)
HOUSING = (-0.2281, 0.0894, 0.175)      # m from the axle, like ARMS
# The robot 1 m above the floor, where the handles of the doors are: the outsides of its arms, and the corners of the housing.
UP_THERE = np.array([(x, side * y) for side in (-1, 1) for x, y in [
    *((x, ARMS[2]) for x in np.linspace(*ARMS[:2], 21)), *((x, y) for x in ARMS[:2] for y in np.linspace(0.25, ARMS[2], 13)),
    *((x, HOUSING[2]) for x in HOUSING[:2])]])
STARTS, CARRYING_STARTS = (np.flatnonzero(np.r_[True, np.diff(parts) > 0]) for parts in (PARTS, CARRYING_PARTS))
ZONE = _zone()
SIDES = [0, 1, 4, 5]                    # the arms and what is behind them


class Room:
    """How far every place around the robot is from what the LiDARs see. hands: one of them carries something."""

    def __init__(self, points: np.ndarray, x: float, y: float, hands: bool = False) -> None:
        self.edge, self.starts = (CARRYING, CARRYING_STARTS) if hands else (EDGE, STARTS)
        reach = FURTHEST + 0.50
        self.size = int(round(2 * reach / CELL)) + 1
        self.null = np.array([x - reach, y - reach])
        points = np.asarray(points, dtype=float).reshape(-1, 2)
        at = np.round((points - self.null) / CELL).astype(int)
        inside = ((at >= 0) & (at < self.size)).all(axis=1)
        at, points = at[inside], points[inside]
        self.empty = len(at) == 0
        if self.empty:
            return
        free, those = np.ones((self.size, self.size), dtype=bool), np.zeros((self.size, self.size), dtype=np.int32)
        free[at[:, 0], at[:, 1]] = False
        those[at[:, 0], at[:, 1]] = np.arange(len(at))              # one of the points in each cell: the distance is to it, not to the cell
        i, j = distance_transform_edt(free, return_distances=False, return_indices=True)
        self.nearest = points[those[i, j]].astype(np.float32)

    def at(self, poses: np.ndarray, shape: np.ndarray) -> np.ndarray:
        """Distance of every point of the shape (columns) in every pose (rows) to the nearest thing."""

        if self.empty:
            return np.full((len(poses), len(shape)), 9.0)
        c, s = np.cos(poses[:, 2:3]), np.sin(poses[:, 2:3])
        x, y = poses[:, 0:1] + c * shape[:, 0] - s * shape[:, 1], poses[:, 1:2] + s * shape[:, 0] + c * shape[:, 1]
        i = np.clip(((x - self.null[0]) / CELL + 0.5).astype(np.int32), 0, self.size - 1)
        j = np.clip(((y - self.null[1]) / CELL + 0.5).astype(np.int32), 0, self.size - 1)
        near = self.nearest[i, j]
        return np.hypot(near[..., 0] - x, near[..., 1] - y)

    def parts(self, poses: np.ndarray) -> np.ndarray:
        """The least room of each part of the outline (columns) in every pose (rows)."""

        return np.minimum.reduceat(self.at(poses, self.edge), self.starts, axis=1)

    def held(self, poses: np.ndarray) -> np.ndarray:
        """The L2 would stop the robot in this pose, whatever it does but go back."""

        return (self.at(poses, ZONE) < ZONE_R + 0.003).any(axis=1)

    def good(self, poses: np.ndarray, least: np.ndarray) -> np.ndarray:
        """Every part keeps its room there, and the L2 does not hold the robot."""

        fine = (self.parts(poses) >= least).all(axis=1)
        those = np.flatnonzero(fine)
        fine[those] = ~self.held(poses[those])
        return fine


def moved(poses: np.ndarray, turn: float, step: float, bend: float) -> np.ndarray:
    """The poses after one move: a turn on the spot, or step metres on a curve."""

    x, y, yaw = poses.T
    if step == 0.0:
        return np.stack([x, y, yaw + turn], axis=1)
    if abs(bend) < 1e-9:
        return np.stack([x + step * np.cos(yaw), y + step * np.sin(yaw), yaw], axis=1)
    to = yaw + bend * step
    return np.stack([x + (np.sin(to) - np.sin(yaw)) / bend, y - (np.cos(to) - np.cos(yaw)) / bend, to], axis=1)


def towards(poses: np.ndarray, path: np.ndarray, look: float) -> np.ndarray:
    """How far each pose has to turn to look at the point of the path that lies ``look`` ahead of it, rad."""

    away = np.hypot(poses[:, 0:1] - path[:, 0], poses[:, 1:2] - path[:, 1])
    ahead = (np.arange(len(path)) >= away.argmin(axis=1)[:, None]) & (away >= look)
    ahead[:, -1] = True
    at = path[ahead.argmax(axis=1)]
    turn = np.arctan2(at[:, 1] - poses[:, 1], at[:, 0] - poses[:, 0]) - poses[:, 2]
    return np.arctan2(np.sin(turn), np.cos(turn))


def can_turn(room: Room, poses: np.ndarray, turns: np.ndarray, least: np.ndarray) -> np.ndarray:
    """Is there room for each pose to turn that far on the spot and then to begin to go on ahead? least: what each part must keep."""

    def after(those: np.ndarray, share, step: float = 0.0) -> np.ndarray:
        at = poses[those].copy()
        at[:, 2] += share * turns[those]
        return moved(at, 0.0, step, 0.0) if step else at

    good = np.ones(len(poses), dtype=bool)
    for share, step in ((1.0, 0.0), (1.0, 0.05), (1.0, 0.10)):          # what rules out most of them first
        those = np.flatnonzero(good)
        good[those] = room.good(after(those, share, step), least[those])
    tight = good & (room.at(poses, np.zeros((1, 2)))[:, 0] < SWEEP + least.max(axis=1) + 0.002)            # the others may turn as they like
    steps = max(1, int(math.ceil(float(np.abs(turns[tight]).max(initial=0.0)) / math.radians(8.0))))
    further = LATER_TURN / np.maximum(np.abs(turns), 0.05)
    for share in [*(np.arange(1, steps) / steps), 1.0 + further / 2.0, 1.0 + further]:
        those = np.flatnonzero(tight & good)
        if not len(those):
            break
        good[those] = room.good(after(those, share if np.isscalar(share) else share[those]), least[those])
    return good


def way_off(robot, path: np.ndarray, points, look: float = 0.30) -> Optional[np.ndarray]:
    """Poses (x, y, yaw) one after the other, from the robot to where it looks along its path and can go on, or has room at least.

    None: nothing leads there. Two poses at the same place mean a turn on the spot, others a curve forwards.
    points: what the LiDARs see, in the frame of the path, or the Room made of it.
    """

    room = points if isinstance(points, Room) else Room(points, *robot[:2])
    start = np.array([robot], dtype=float)
    if room.held(start)[0]:
        return None
    found, costs = None, float(MOVES)
    for enough, price in ROOMS:
        one = _search(room, start, path, enough, look, costs - price)
        if one is not None:
            found, costs = one[1], one[0] + price
    return found


def _search(room: Room, start: np.ndarray, path: np.ndarray, enough: float, look: float, most: float) -> Optional[tuple]:
    """(price, poses) of the cheapest way with ``enough`` room, or None if there is none for less than ``most``."""

    layers: List[tuple] = [(start, np.array([-1]), np.minimum(room.parts(start) - 0.0005, enough))]        # poses, where each comes from, what each part must keep
    seen, best = _key(start), None
    for depth in range(MOVES):
        poses, _, least = layers[-1]
        short = towards(poses, path, look)
        for turns, price in ((short, 0), (short - np.where(short > 0.0, 2.0, -2.0) * math.pi, ROUND)):
            total = depth + np.abs(turns) / TURN + price
            worth = np.flatnonzero(total < most)
            good = worth[can_turn(room, poses[worth], turns[worth], least[worth])]
            if len(good):
                k = int(good[total[good].argmin()])
                best, most = (float(total[k]), depth, k, float(turns[k])), float(total[k])
        total = depth + np.abs(short) / TURN + ANYWHERE
        good = np.flatnonzero((total < most) & (room.at(poses, np.zeros((1, 2)))[:, 0] > SWEEP + enough + 0.005))
        if len(good):
            k = int(good[total[good].argmin()])
            best, most = (float(total[k]), depth, k, float(short[k])), float(total[k])
        if depth + 1 >= most:
            break
        moves = [(TURN, 0.0, 0.0), (-TURN, 0.0, 0.0)] + [(0.0, STEP, bend) for bend in BENDS]
        fresh = np.vstack([moved(poses, *move) for move in moves])
        later = np.vstack([moved(poses, turn + math.copysign(LATER_TURN, turn) if turn else 0.0, step + LATER if step else 0.0, bend)
                           for turn, step, bend in moves])
        come = np.tile(np.arange(len(poses)), len(moves))
        near = np.hypot(fresh[:, 0] - start[0, 0], fresh[:, 1] - start[0, 1]) < FURTHEST
        keys, first = np.unique(_key(fresh), return_index=True)                 # every place once, whatever way leads there
        new = np.sort(first[near[first] & ~np.isin(keys, seen)])
        if not len(new):
            break
        fresh, come, later = fresh[new], come[new], later[new]
        has = room.parts(fresh)
        fine = np.flatnonzero((has >= least[come]).all(axis=1))
        fine = fine[(room.parts(later[fine]) >= np.minimum(least[come[fine]], KEEPS)).all(axis=1) & ~room.held(fresh[fine])]
        if len(fine) > MOST:                                                    # those with the most room
            fine = np.sort(fine[np.argsort(-has[fine].min(axis=1), kind="stable")[:MOST]])
        if not len(fine):
            break
        seen = np.concatenate([seen, _key(fresh[fine])])
        layers.append((fresh[fine], come[fine], np.minimum(np.maximum(least[come[fine]], has[fine] - 0.0005), enough)))
    if best is None:
        return None
    way, at = [], best[2]
    for depth in range(best[1], -1, -1):
        way.append(layers[depth][0][at])
        at = int(layers[depth][1][at])
    x, y, yaw = way[0]
    last = [(x, y, yaw + best[3] * share) for share in np.linspace(0.0, 1.0, 1 + int(math.ceil(abs(best[3]) / TURN)))[1:]]
    return best[0], np.array(way[::-1] + last)


def _key(poses: np.ndarray) -> np.ndarray:
    """One number for every 2.5 cm and 5 degrees."""

    x, y = np.round(poses[:, 0] / 0.025).astype(np.int64) + 50000, np.round(poses[:, 1] / 0.025).astype(np.int64) + 50000
    return (x * 200000 + y) * 72 + np.round(poses[:, 2] / math.radians(5.0)).astype(np.int64) % 72
