"""The line through a narrow door on which the robot has the most room, worked out from what the LiDARs see.

Pure numpy and scipy, no ROS. door_path.py decides when it is needed and drives it.

Fixed arcs fitted walls of 0.10 m and leaves that stand open at exactly 90 degrees. In a deeper frame the arc round the handle
began while the arms were still between the posts, and the robot stood there with an arm at the post, although a way with
more than 2 cm everywhere existed (simulation, 2026-12-24).

The way is searched backwards from behind the door: at every 2.5 cm along the axis of the door, for every place across it and
every direction, what is the best that can still come? Room counts exponentially, so the narrowest place decides, and a tight
bend costs a little. A threshold of 5 mm cannot be seen, so both cases count: with one, and without. The shape is the real one: the hanging arms behind the axle, and the base with its round corners.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
from scipy.ndimage import distance_transform_edt

CELL = np.array([0.005, 0.0025])        # m along and across the door, of the map of distances: across every millimetre counts
ALONG, ACROSS = 5, 4            # steps along and across the door, in cells
WIDEST = 0.30                   # m to each side of the axis
TURN = math.radians(2.0)        # step in direction
STEEPEST = 11                   # so many of them to each side: as askew as the motion gate lets it pass so close (Limits.steepest)
BASE = (-0.1906, 0.0094, 0.15, 0.10)    # m from the axle: the middles of its round corners lie from there to there, and so far to each side; radius
# A hand that carries something, ahead of the hanging arm (carrying_hands in homemy_description/config/geometry.yaml): points and circles,
# m from the axle, radius. The left one; the way is searched for both, whichever carries.
HANDS = ((0.0, 0.311, 0.0), (0.045, 0.311, 0.0), (0.090, 0.311, 0.0), (0.135, 0.311, 0.0), (0.159, 0.305, 0.0),
         (0.144, 0.259, 0.048), (0.166, 0.236, 0.048), (0.160, 0.208, 0.038), (0.126, 0.204, 0.0355))
ENOUGH = 0.06                   # m: more room is worth nothing
SCALE = 0.004                   # m less room cost e times as much. With 6 mm a line with 5 mm beside a post seemed as good as one with 15 mm that
                                # crosses the threshold a little askew; the noise of the LiDAR then made the motion gate stop the robot there
FIRM = 0.004                    # m, noise of a measured surface: nearer the robot must not plan to come
KEEP = 0.05                     # price of 5 cm beside the line that it is on, on 2.5 cm: of many ways alike the same one again
SIDE = 1.0                      # price of beginning 5 cm away from the side from which the robot comes; the square of that
BEND = 0.15                     # price of 2 degrees more on 2.5 cm, a radius of 0.72 m
THRESHOLD = 0.5                 # how likely there is one. At 0.05 m/s its edge turns the robot square to it, by up to 12 degrees
BESIDE = 1000.0                 # so much more at most does a place cost than the next one, 1 cm beside it. Between them the mean counts, and a tenth of
                                # the price of a wall made ways with 20 mm of room seem impossible, or not, as the grid happened to lie
EARLY = 10.0                    # price of 2 degrees where the arms have left the posts, but the casters may still be at a threshold: until they
                                # are over its edge, 0.25 m behind the axle, that holds the robot square, and its wheels slip for 1 to 2 s
STUCK = 300.0                   # price of standing askew between the posts with no way on: it goes back and tries again
ASKEW = 0.5                     # price of 2 degrees on 2.5 cm of it: the wheels slip then, and for a moment the robot does not know how it stands


def _rooms(points: np.ndarray, begin: float, steps: int, shape: list) -> np.ndarray:
    """Distance of the shape to the nearest point, m, for every place along and across the door and every direction."""

    reach = np.round(0.40 / CELL).astype(int)                       # the shape and ENOUGH around it
    wide = round(WIDEST / CELL[1])
    size = (steps * ALONG + 2 * reach[0], 2 * wide + 2 * reach[1] + 1)
    free = np.ones(size, dtype=bool)
    at = np.round((points - (begin - 0.40, -WIDEST - 0.40)) / CELL).astype(int)
    at = at[(at >= 0).all(axis=1) & (at < size).all(axis=1)]
    free[at[:, 0], at[:, 1]] = False
    away = distance_transform_edt(free, sampling=CELL) if len(at) else np.full(size, 9.0)
    width = wide * 2 // ACROSS + 1
    parts = [[away[i::ALONG, j::ACROSS].copy() for j in range(ACROSS)] for i in range(ALONG)]                # every place in one piece: 3 times as fast
    rooms = np.full((2 * STEEPEST + 1, steps, width), 9.0)
    for turn in range(2 * STEEPEST + 1):
        c, s = math.cos((turn - STEEPEST) * TURN), math.sin((turn - STEEPEST) * TURN)
        for x, y, radius in shape:
            i, j = reach[0] + round((c * x - s * y) / CELL[0]), reach[1] + round((s * x + c * y) / CELL[1])
            (i, inside), (j, beside) = divmod(i, ALONG), divmod(j, ACROSS)
            np.minimum(rooms[turn], parts[inside][beside][i:i + steps, j:j + width] - radius, out=rooms[turn])
    return rooms.transpose(1, 2, 0).copy()


def _between(low, high, share):
    """The mean of the values of two neighbouring places, of which one may be impossible."""

    return (1.0 - share) * np.minimum(low, high + BESIDE) + share * np.minimum(high, low + BESIDE)


def _shape(arms: tuple, half_width: float, hands: bool = False) -> tuple:
    """(points of the hanging arms, circles that cover the rest), each (x, y, radius) from the axle.

    The whole of it and not the edge alone: a foot in the middle of the door lay between the corners, and the way led over it.
    hands: one of them carries something. It ends below the handles of the doors, so there only the arms count.
    """

    return ([(-x, side * half_width, 0.0) for x in np.linspace(*arms, 5) for side in (1.0, -1.0)]
            + [(-x, side * (half_width - 0.02), 0.02) for x in arms for side in (1.0, -1.0)],
            [(x, y, BASE[3]) for x in (BASE[0], (BASE[0] + BASE[1]) / 2, BASE[1]) for y in np.linspace(-BASE[2], BASE[2], 4)]
            + [(x, side * y, radius) for x, y, radius in HANDS * hands for side in (1.0, -1.0)])


def room_along(course: np.ndarray, points: np.ndarray, arms: tuple, half_width: float, hands: bool = False) -> float:
    """The least room, m, that the points leave on a line that was found before."""

    near = points[(np.abs(points[:, 1]) < WIDEST + half_width + 0.10) & (points[:, 0] > course[0, 0] - 0.5) & (points[:, 0] < course[-1, 0] + 0.3)]
    if not len(near):
        return math.inf
    hanging, base = _shape(arms, half_width, hands)
    x, y, radius = np.array(hanging + base).T
    c, s = np.cos(course[:, 2:3]), np.sin(course[:, 2:3])
    at = np.stack([course[:, 0:1] + c * x - s * y, course[:, 1:2] + s * x + c * y], axis=-1)
    away = np.sqrt(((at[:, :, None, :] - near[None, None]) ** 2).sum(-1).min(axis=2)) - radius
    return float(away.min())


def roomiest(points: np.ndarray, handles: np.ndarray, arms: tuple, half_width: float, begin: float, end: float,
             straight: tuple, start: Optional[tuple] = None, guarded: float = 0.02, apart: float = 0.0, last: Optional[np.ndarray] = None,
             side: Optional[float] = None, hands: bool = False) -> Optional[np.ndarray]:
    """Rows of (along, across, direction, room) from ``begin`` to ``end``; None: nothing leads through.

    points: what the small LiDAR sees, handles: what only the L2 sees, both relative to the door: x through it, y to the left.
    arms: from there to there behind the axle, m, and ``half_width`` from the middle at their outer side.
    straight: (a, b, c) along the door. While the axle is between a and c the casters may be on a threshold. If there is one, its
        edge turns the robot square to it. Until b, where the arms have left the posts, it must not steer; until c it should not.
    start: (across, direction) at ``begin``, where the robot is now; None: straight ahead from the best place.
    guarded: so much more room the L2 keeps between an arm and a handle.
    apart: so much of the room to ``points`` does not count, because the motion gate asks for it.
    last: the line that was found before. A metre in front of the door many are as good, and with another one every second the
        robot turned to and fro there (calculated drive, 2026-12-24).
    side: without a start, so far across the robot is: the line begins there rather than on the other side.
    hands: one of them carries something, ahead of its arm.
    """

    steps = max(2, round((end - begin) / (ALONG * CELL[0])) + 1)
    hanging, base = _shape(arms, half_width, hands)
    on, step = ALONG * CELL[0], ACROSS * CELL[1]
    along = begin + np.arange(steps) * on
    room = _rooms(points, begin, steps, hanging + base) - apart
    if len(handles):                                                # only where an arm comes near them
        near = np.flatnonzero((along > handles[:, 0].min() - 0.15) & (along < handles[:, 0].max() + 0.35))
        if len(near):
            there = slice(near[0], near[-1] + 1)
            room[there] = np.minimum(room[there], _rooms(handles, float(along[near[0]]), len(near), hanging) - guarded)

    across = np.arange(room.shape[1]) * step - WIDEST
    turns = room.shape[2]
    over, late = (straight[0] <= along) & (along < straight[2]), (straight[1] <= along) & (along < straight[2])
    price = np.where(room < ENOUGH, np.exp((0.03 - np.maximum(room, -0.02)) / SCALE), 0.0) + 1e5 * (room < FIRM)
    price += 0.02 * (across[None, :, None] / 0.05) ** 2             # of two ways alike the one nearer to the axis
    price[over] += ASKEW * (np.arange(turns) - STEEPEST) ** 2
    if last is not None:
        there = (along >= last[0, 0]) & (along <= last[-1, 0])
        price[there] += KEEP * ((across - np.interp(along[there], last[:, 0], last[:, 1])[:, None]) / 0.05)[:, :, None] ** 2
    likely = THRESHOLD / max(1, int(over.sum()))
    moves = []
    for by in (0, -1, 1, -2, 2):                                    # one step on in the same direction, or turning a little
        to = np.arange(turns) + by
        middle = (np.arange(turns) - STEEPEST + 0.5 * by) * TURN
        where = np.arange(len(across))[:, None] + on * np.tan(middle)[None] / step
        inside = np.clip(where, 0.0, len(across) - 1.0)
        low = np.minimum(np.floor(inside).astype(int), len(across) - 2)
        extra = BEND * by * by + 1e6 * ((where != inside) | (to < 0) | (to >= turns))
        moves.append((by, low * turns + np.clip(to, 0, turns - 1), inside - low, extra))
    value = np.empty(room.shape)                                    # of standing there: the price from there on
    value[-1] = price[-1]
    for k in range(steps - 2, -1, -1):
        ahead, best = value[k + 1].ravel(), None
        for by, to, share, extra in moves[:1] if over[k] and not late[k] else moves:
            cost = _between(ahead.take(to), ahead.take(to + turns), share) + extra + EARLY * abs(by) * late[k]
            best = cost if best is None else np.minimum(best, cost)
        value[k] = price[k] + best
        if over[k]:                                     # the edge of a threshold may turn it square here: what comes then counts as well
            value[k] = (1.0 - likely) * value[k] + likely * np.minimum(value[k][:, STEEPEST:STEEPEST + 1], value[k] + STUCK)

    if start is None:
        coming = 0.0 if side is None else SIDE * ((across - min(max(side, -WIDEST), WIDEST)) / 0.05) ** 2
        first = int(np.argmin(value[0, :, STEEPEST] + coming))
        y, yaw = float(across[first]), 0.0
    else:
        y, yaw = start
        if abs(y) > WIDEST or abs(yaw) > STEEPEST * TURN:
            return None
    def between(table, y):                                          # table: over the places across the door
        at = min(max((y + WIDEST) / step, 0.0), len(across) - 1.001)
        return _between(table[int(at)], table[int(at) + 1], at % 1.0)

    found = np.empty((steps, 4))
    for k in range(steps):
        j = min(max(int(round(yaw / TURN)) + STEEPEST, 0), turns - 1)
        found[k] = along[k], y, yaw, between(room[k, :, j], y)
        if k == steps - 1:
            break
        best = math.inf, y, yaw
        for by in (0, -1, 1, -2, 2) if not over[k] or late[k] else (0,):        # the first step goes to the next full direction as well
            if 0 <= j + by < turns:
                turned = (j + by - STEEPEST) * TURN if by or not over[k] else yaw
                to = y + on * math.tan((yaw + turned) / 2.0)
                cost = between(value[k + 1, :, j + by], to) + BEND * by * by + EARLY * abs(by) * bool(late[k]) + 1e6 * (abs(to) > WIDEST)
                best = min(best, (cost, to, turned))
        _, y, yaw = best
    return found
