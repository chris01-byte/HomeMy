"""The way through a tight place for the robot as it really is: with its outline, turned as it stands there.

The planner knows the robot as a circle of 26 cm. Its arms are 62 cm apart, and a path that suits the circle led it into a lane between stacks
of books at a slant of 7 degrees. Straight it would have fitted; so the motion gate held it, it went back, and did the same again until the
order ended. In 18 homes designed by people who do not know this software 122 of 129 orders succeeded whose best way left 8 cm or more
beside the outline, but only 15 of 51 with less than 6 (whole software, 2026-12-29).

door_path.py asks here last: does the path that comes out of all other rules fit, for the next two metres? If not, a search over places and
directions finds one that does, from the robot to where the path fits again. It sees what those rules see, the scan and what the L2 shows
near the robot. Nothing about the protection changes: motion gate and L2 check the robot on this way like on any other.

Pure numpy and scipy, no ROS.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Callable, NamedTuple, Optional

import numpy as np
from scipy.ndimage import distance_transform_edt, label
from scipy.spatial import cKDTree

from homemy_navigation.compiled_search import compiled
from homemy_navigation.way_off import ARMS, BASE, CARRYING, CARRYING_PARTS, CARRYING_STARTS, EDGE, HAND, KEEPS, PARTS, STARTS, SWEEP, ZONE, ZONE_R

AHEAD = 1.2                             # m of the path that have to fit; further on the rules for doors and low things are still measuring
FITS_FOR = 0.30                         # m: so long it must fit again where the search ends
REACH = 3.0                             # m of the path: further away nothing is known well enough
BESIDE = 0.80                           # m beside robot and path the search may use
TURNS = 120                             # directions
CELL, FINE = 0.01, 0.005                # m: places of the robot, and of the things around it
RATIO, PAD = 2, 92                      # fine cells per cell, and so many around the window: 46 cm, further than the outline reaches from the axle
HELD = ZONE_R + 0.003                   # the stop zone of the L2 begins there (way_off.Room.held)
INSIDE = np.array([(x, y) for x in (-0.22, -0.13, -0.04, 0.04) for y in (-0.15, -0.05, 0.05, 0.15)])     # no pole may stand under the robot
NEAR = 0.15                             # m from the robot: there it may stand closer to something than it should, and has to get away
ENOUGH = 0.036                          # m: with so much room a path of the other rules stays as it is, if no way with KEEPS or a straighter one is found
TIGHT = 0.033                           # m, instead of KEEPS where nothing else leads on. The motion gate stops the robot at 0.030. Since it takes the
                                        # mean of three scans and of neighbouring beams it lets 3 scans of 4 pass there, before 1 of 14
ROUGH = 0.003                           # m: so much the lattice of the search is off. Beside a clothes horse, 4 cm on each side, it found a way in one second
                                        # and none in the next, and the robot turned away from the gap that it had begun to go into (home w5_4)
ARM_PARTS, REARS = (0, 4), (1, 5)       # of the outline (way_off.PARTS)
UNIT = 0.017                            # m: price 1, as is a turn by one direction on the spot
NARROW = 60                             # prices from here on: less than KEEPS beside it
FIRST_STRAIGHT = 3                      # so many times more it costs to turn there than to go on: it looks straight ahead before it goes in,
TURN = 4                                # a turn by one direction costs so much anywhere: a way of many small ones is driven less exactly
RUN_UP = 60                             # and so much more a turn costs on the last 15 cm before: the controller still comes round there
AT_ONCE = 40                             # prices that the search takes together
BACK_UNIT = 4                           # and so much each ``UNIT`` that it first goes back on the way it has just come
# mm beside what only the L2 sees: nearer than that neither the arms nor the rear come while it turns (4 cm, homemy_l2, owner, 2026-12-30), wherever that is
# a turn on the spot or a curve. What is nearer already it may turn away from. Around arms that carry so much more. One direction further than it turns, for
# with less than 2 degrees free the governor of the L2 does not begin.
SWING_LEAST, SWING_HANDS, SWING_TURNS = 42, 10, 2
SWING_ROUND = math.radians(2.5)
TURNS_LESS = math.radians(60.0)         # it does that only if it saves so much turning. In a door with 8 cm on each side it went back three times rather
                                        # than turn by 20 degrees and back again (home w4_3, whole software, 2026-12-30)
ROUND_FOR_IT = math.radians(120.0)      # a way that turns by more is taken only if the path does not even fit with ``ENOUGH`` ...
ROUND = math.radians(300.0)             # ... and none that turns by more than this: out of a door, round in front of it, and in again are nearly 360
CASTERS = 0.2406, 0.17                  # m behind the axle and beside its middle: there the casters stand on the floor (geometry.yaml)
SILL = -0.03, 0.04                      # so far before the front of a wall and behind its back a caster may stand at the threshold of the door in it
ASKEW, FELT_ASKEW = 400, 5000           # and so much more a step costs there, if the robot does not meet it square: where one may lie, and where one does.
                                        # With 100 it went over it 24 degrees askew, and jammed. There was a way that is square and keeps 4.8 cm, with two
                                        # turns between the console and the door (home w6_3): the one is as good as no way
NEARLY_SQUARE = math.radians(7.0)       # so far from it still counts as square
AS_BEFORE = 0.010                       # m less room than when it was found, and a way stays: noise alone does not end it
MOVES_OVER_IN = 0.45, 0.25, 0.12, 0.01  # m of its way: so long it takes to come into the middle of a narrow place, or less where that is too late
STAGE = math.radians(15.0)              # a turn on the spot by more than that is one of its own, less belongs to a curve
HELD_ROUND = 2                          # directions to each side of where it looks, in which it cannot begin to turn, if it has just not got round there
OPEN = 0.045                            # m free all round, however the robot turns: whoever plans finds ways that begin there
OUT = 1.2, 2.4                          # m to each side of the robot: there it looks for such a place, further away only if there is none nearer


def _step(n: int) -> tuple:
    """The short step on the grid that points best into direction n."""

    yaw = 2.0 * math.pi * n / TURNS
    return min(((dx, dy) for dx in range(-11, 12) for dy in range(-11, 12) if 4.9 <= math.hypot(dx, dy) <= 11.2),
               key=lambda v: (round(abs(math.remainder(math.atan2(v[1], v[0]) - yaw, 2 * math.pi)), 2), math.hypot(*v)))


STEPS = np.array([_step(n) for n in range(TURNS)])
LONG = np.maximum(1, np.rint(np.hypot(*STEPS.T) * CELL / UNIT)).astype(int)


class Things:
    """What stands around the robot, for its true outline. hands: one of them carries something."""

    def __init__(self, points: np.ndarray, hands: bool = False) -> None:
        self.points = np.asarray(points, dtype=float).reshape(-1, 2)
        self.edge, self.starts, self.hands = (CARRYING, CARRYING_STARTS, True) if hands else (EDGE, STARTS, False)
        self.tree = cKDTree(self.points) if len(self.points) else None

    def at(self, poses: np.ndarray, shape: np.ndarray) -> np.ndarray:
        """How far every point of the shape (columns) is from the nearest thing in every pose (rows), at most 0.5 m."""

        if self.tree is None or len(poses) == 0:
            return np.full((len(poses), len(shape)), 0.5)
        c, s = np.cos(poses[:, 2:3]), np.sin(poses[:, 2:3])
        x, y = poses[:, 0:1] + c * shape[:, 0] - s * shape[:, 1], poses[:, 1:2] + s * shape[:, 0] + c * shape[:, 1]
        return np.minimum(self.tree.query(np.stack([x, y], axis=-1), distance_upper_bound=0.5)[0], 0.5)

    def parts(self, poses: np.ndarray) -> np.ndarray:
        """The room of each part of the outline (columns) in every pose (rows)."""

        return np.minimum.reduceat(self.at(poses, self.edge), self.starts, axis=1)

    def struck(self, poses: np.ndarray, by: float = 0.01) -> np.ndarray:
        """Does something lie further than that inside the outline there? ``parts`` only knows how far it is from the edge, on whichever side."""

        poses, found = np.asarray(poses, dtype=float), np.zeros(len(poses), dtype=bool)
        if self.tree is None:
            return found
        for k, near in enumerate(self.tree.query_ball_point(poses[:, :2], SWEEP + 0.02)):
            if not near:
                continue
            c, s, to = math.cos(poses[k, 2]), math.sin(poses[k, 2]), self.points[near] - poses[k, :2]
            x, y = to[:, 0] * c + to[:, 1] * s, np.abs(to[:, 1] * c - to[:, 0] * s)
            base = np.hypot(x - np.clip(x, *BASE[:2]), np.maximum(y - BASE[2], 0.0)) < BASE[3] - by
            arm = (x > ARMS[0] + by) & (x < ARMS[1] - by) & (y < ARMS[2] - by)
            hand = self.hands & (x > ARMS[1]) & (x < 0.182 - by) & (y > 0.178 + by) & (y < 0.300 - by)
            found[k] = (base | arm | hand).any()
        return found

    def depth(self, poses: np.ndarray, points: np.ndarray) -> np.ndarray:
        """How far each of these points (columns) is from the outline in every pose (rows), m. Below 0 it lies inside."""

        c, s, far = np.cos(poses[:, 2:3]), np.sin(poses[:, 2:3]), points[None] - poses[:, None, :2]
        x, y = c * far[..., 0] + s * far[..., 1], np.abs(c * far[..., 1] - s * far[..., 0])

        def box(x0: float, x1: float, wide: float, rounded: float = 0.0) -> np.ndarray:
            a, b = np.maximum(x0 - x, x - x1), y - wide
            return np.hypot(np.maximum(a, 0.0), np.maximum(b, 0.0)) + np.minimum(np.maximum(a, b), 0.0) - rounded

        least = np.minimum(box(BASE[0], BASE[1], BASE[2], BASE[3]), box(ARMS[0], ARMS[1], ARMS[2]))
        if self.hands:                                  # convex: the edge that it lies furthest beyond
            around = np.array([*HAND, (HAND[0][0], HAND[-1][1])])
            along = np.roll(around, -1, axis=0) - around
            beyond = [((x - a) * -v + (y - b) * u) / math.hypot(u, v) for (a, b), (u, v) in zip(around, along)]
            least = np.minimum(least, np.max(beyond, axis=0))
        return least

    def good(self, poses: np.ndarray, least: np.ndarray, held: float = HELD) -> np.ndarray:
        """Every part keeps its room there, the L2 does not hold the robot, and nothing stands under it."""

        fine = (self.parts(poses) >= least).all(axis=1)
        those = np.flatnonzero(fine)
        fine[those] = (self.at(poses[those], ZONE) >= held).all(axis=1) & (self.at(poses[those], INSIDE) >= 0.02).all(axis=1)
        return fine


def poses_on(path: np.ndarray, robot, length: float) -> tuple:
    """(poses on the path from the robot on, how far along it each is): the robot looks where the path goes in the next 15 cm, and at a corner it
    turns on the spot."""

    steps = np.hypot(*np.diff(path, axis=0).T)
    path = path[np.r_[True, steps > 1e-6]]
    if len(path) < 2:
        return np.array([robot], dtype=float), np.zeros(1)
    first = int(np.hypot(path[:, 0] - robot[0], path[:, 1] - robot[1]).argmin())
    path = np.vstack([[robot[:2]], path[first + 1:]]) if first + 1 < len(path) else np.vstack([[robot[:2]], path[-1:]])
    far = np.r_[0.0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    if far[-1] < 0.03:
        return np.array([robot], dtype=float), np.zeros(1)
    at = np.arange(0.0, min(far[-1], length) + 1e-9, 0.03)
    place = lambda s: np.stack([np.interp(s, far, path[:, 0]), np.interp(s, far, path[:, 1])], axis=1)              # noqa: E731
    here, there = place(at), place(np.minimum(at + 0.15, far[-1]))
    look = there - here
    yaw = np.arctan2(look[:, 1], look[:, 0])
    short = np.hypot(look[:, 0], look[:, 1]) < 0.02
    if short.any():                                     # the last centimetres look like those before
        yaw[short] = yaw[~short][-1] if (~short).any() else robot[2]
    poses, where, before = [np.array([here[0, 0], here[0, 1], robot[2]])], [0.0], float(robot[2])
    for (x, y), to, s in zip(here, yaw, at):
        turn = math.remainder(to - before, 2.0 * math.pi)
        parts = max(1, math.ceil(abs(turn) / math.radians(9.0)))
        poses += [np.array([x, y, before + turn * k / parts]) for k in range(1, parts + 1)]
        where += [float(s)] * parts
        before += turn
    return np.array(poses), np.array(where)


def where_it_does_not_fit(poses: np.ndarray, far: np.ndarray, things: Things, spare: Optional[np.ndarray] = None, enough: float = ENOUGH) -> Optional[tuple]:
    """(m along the path of the first place where the outline does not fit, of the last one before it fits again for a while), None: it fits.

    spare: poses that other rules answer for, such as the measured line through a door."""

    least = np.minimum(things.parts(poses[:1]) - 0.002, enough + 0.001)
    near = np.hypot(poses[:, 0] - poses[0, 0], poses[:, 1] - poses[0, 1]) < NEAR
    fine = np.where(near, things.good(poses, least - 0.001), things.good(poses, np.full_like(least, enough)))
    if spare is not None:
        fine |= spare
    bad = far[~fine]
    if len(bad) == 0:
        return None
    last = bad[0]
    for s in bad:                                       # places that belong together
        if s - last > FITS_FOR:
            break
        last = s
    return float(bad[0]), float(last)


@lru_cache(maxsize=None)
def _under(shape: bytes) -> tuple:
    """(the fine cells under the points of an outline in all directions, one after the other; where those of each direction begin)."""

    outline, cells, begins = np.frombuffer(shape).reshape(-1, 2), [], [0]
    for n in range(TURNS):
        yaw = 2.0 * math.pi * n / TURNS
        turned = np.array([[math.cos(yaw), math.sin(yaw)], [-math.sin(yaw), math.cos(yaw)]])
        cells.append(np.unique(np.rint(outline @ turned / FINE).astype(np.int32) + PAD, axis=0))
        begins.append(begins[-1] + len(cells[-1]))
    return np.ascontiguousarray(np.vstack(cells), dtype=np.int32), np.array(begins, dtype=np.int32)


class Sill(NamedTuple):
    """The floor in a door. A threshold may lie there, nobody sees it.

    With 30 mm of wheel the casters climb 5 mm only square to it. At any slant the threshold turns the robot square, by up to 40 degrees, and its wheels
    do not notice. If it steers against that, it jams. If it steers along with it, nothing happens (calculated in 3D, 2026-12-30)."""

    x: float                            # the middle of the door at the front of the wall ...
    y: float
    yaw: float                          # ... and the direction through it
    deep: float                         # m, from its front to its back
    width: float
    felt: bool = False                  # the drive wheels have climbed something there


class Ground:
    """How much room the outline has in every place of a window and in every direction, in mm.

    alone: points that only the L2 sees. Beside them the arms need room to swing (``swing``, None: there are none).
    sills: doors that it may cross (``sill``, for each pose: 1 it may not turn left, 2 not right, 4 a step costs ASKEW more, 8 FELT_ASKEW, 16 it may not turn on
    the spot; None: there are none)."""

    def __init__(self, points: np.ndarray, low: np.ndarray, high: np.ndarray, hands: bool, tight: float = TIGHT, alone: Optional[np.ndarray] = None,
                 sills: tuple = ()) -> None:
        self.low, self.size = np.asarray(low, dtype=float), np.ceil((np.asarray(high) - low) / CELL).astype(int) + 1
        away, outline, arms = self._away(points), CARRYING if hands else EDGE, np.isin(CARRYING_PARTS if hands else PARTS, ARM_PARTS)
        # Too near to the stop zone, or with something under the robot, there is no way, not even a tight one, only from where it stands. And with
        # less than TIGHT only the arms may pass something: the motion gate wants 3 cm ahead of the robot and behind it in any case.
        self.room = self._least([(shape, np.where(away >= 1000.0 * least, away + 1000.0 * more, np.minimum(away, 1000.0 * tight - 1.0)))
                                 for shape, least, more in ((outline[arms], 0.0, 0.0), (outline[~arms], TIGHT - ROUGH, 0.0), (ZONE, HELD, KEEPS - HELD),
                                                            (INSIDE, 0.02, KEEPS - 0.02))])
        self.swing = None if alone is None or (beside := self._away(alone)).min() > 1000.0 * SWEEP else self._least(
            [(outline[arms], beside - SWING_HANDS * hands), (outline[np.isin(CARRYING_PARTS if hands else PARTS, REARS)], beside)])
        self.sill = self._at_a_sill(sills) if sills else None
        rim = int(np.abs(STEPS).max()) + 1              # no step leads over the rim of the window and in again on its other side
        for edge in (np.s_[:, :rim], np.s_[:, -rim:], np.s_[:, :, :rim], np.s_[:, :, -rim:]):
            self.room[edge] = 0

    def holds(self, robot, held: tuple) -> None:
        """held: (side, m): so near to here it may not turn to that side, 1 left, -1 right. It was told to, and did not (``DoorPath.held``)."""

        n, i, j = self.node(robot)
        for side, near in held:
            self.sill = np.zeros_like(self.room) if self.sill is None else self.sill
            cells = round(near / CELL)
            around = np.ix_([(n + k) % TURNS for k in range(-HELD_ROUND, HELD_ROUND + 1)],
                            *(np.arange(max(0, at - cells), min(size, at + cells + 1)) for at, size in zip((i, j), self.size)))
            self.sill[around] |= np.uint8(1 if side > 0 else 2)

    def _away(self, points: np.ndarray) -> np.ndarray:
        """mm from every fine cell to the next of the points, at most 255."""

        free = np.ones(tuple(self.size * RATIO + 2 * PAD), dtype=bool)
        at = np.rint((np.asarray(points, dtype=float).reshape(-1, 2) - self.low) / FINE).astype(int) + PAD
        at = at[((at >= 0) & (at < free.shape)).all(axis=1)]
        free[at[:, 0], at[:, 1]] = False
        return np.minimum(1000.0 * FINE * distance_transform_edt(free), 255.0) if len(at) else np.full(free.shape, 255.0)

    def _at_a_sill(self, sills: tuple) -> np.ndarray:
        """What it may not do in each pose because one of its casters is at a threshold there: turn away from square to it."""

        rules, far = np.zeros((TURNS, *self.size), dtype=np.uint8), int(math.hypot(*CASTERS) / CELL) + 2
        x, y = (self.low[k] + CELL * (np.arange(self.size[k] + 2 * far) - far) for k in (0, 1))
        for sill in sills:
            c, s = math.cos(sill.yaw), math.sin(sill.yaw)
            along, across = c * (x - sill.x)[:, None] + s * (y - sill.y)[None, :], c * (y - sill.y)[None, :] - s * (x - sill.x)[:, None]
            strip = ((along > SILL[0]) & (along < sill.deep + SILL[1]) & (np.abs(across) < sill.width / 2.0)).astype(np.uint8)
            if not strip.any():
                continue
            for n in range(TURNS):
                yaw = 2.0 * math.pi * n / TURNS
                askew = math.remainder(yaw - sill.yaw, math.pi) * TURNS / (2.0 * math.pi)               # in directions, through it either way
                if abs(askew) > TURNS / 7:                                                              # so it does not go through a door
                    continue
                rule = (3 if abs(askew) <= 0.5 else (1 if askew > 0.0 else 2) + (8 if sill.felt else 4) * (abs(askew) > 1.5)) + 16 * sill.felt
                for side in (1, -1):
                    i = far + round((-CASTERS[0] * math.cos(yaw) - side * CASTERS[1] * math.sin(yaw)) / CELL)
                    j = far + round((-CASTERS[0] * math.sin(yaw) + side * CASTERS[1] * math.cos(yaw)) / CELL)
                    rules[n] |= rule * strip[i:i + self.size[0], j:j + self.size[1]]
        return rules

    def _least(self, layers: list) -> np.ndarray:
        """What lies under these shapes, (shape, mm in every fine cell): the least of all, in every direction and place."""

        least = np.full((TURNS, *self.size), 255, dtype=np.uint8)
        for shape, mm in layers:
            (cells, begins), mm = _under(shape.tobytes()), np.clip(np.rint(mm), 0, 255).astype(np.uint8)
            lattice = [[np.ascontiguousarray(mm[a::RATIO, b::RATIO]) for b in range(RATIO)] for a in range(RATIO)]
            if (fast := compiled()) is not None:
                fast.least_room(least, lattice, cells, begins, RATIO)
                continue
            for n, room in enumerate(least):
                for dx, dy in cells[begins[n]:begins[n + 1]].tolist():
                    part = lattice[dx % RATIO][dy % RATIO][dx // RATIO:dx // RATIO + self.size[0], dy // RATIO:dy // RATIO + self.size[1]]
                    np.minimum(room, part, out=room)
        return least

    def node(self, pose) -> tuple:
        i, j = np.rint((np.asarray(pose[:2]) - self.low) / CELL).astype(int)
        return round(pose[2] * TURNS / (2.0 * math.pi)) % TURNS, int(i), int(j)

    def poses(self, nodes: np.ndarray) -> np.ndarray:
        n, i, j = np.unravel_index(nodes, self.room.shape)
        return np.stack([self.low[0] + i * CELL, self.low[1] + j * CELL, n * 2.0 * math.pi / TURNS], axis=1)


def _price(least: int) -> np.ndarray:
    """What a unit costs with so many mm of room. Below ``least`` there is no way, and below KEEPS it goes only where nothing else leads on."""

    mm = np.arange(256, dtype=float)
    more = np.maximum(mm - 1000.0 * KEEPS, 0.0)
    price = np.rint(1.0 + 12.0 * np.exp(-more / 15.0) + 2.0 * np.exp(-more / 50.0)).astype(int)
    tight = mm < round(1000.0 * KEEPS)
    price[tight] = NARROW + 5 * (round(1000.0 * KEEPS) - mm[tight]).astype(int)                     # and there in the middle
    price[mm < least] = 0
    return price


def _joined(free: np.ndarray, begins: list, wanted: np.ndarray, shape: tuple) -> bool:
    """Do free poses lead from a start to a goal at all, if the robot could also move sideways? In front of a gap that is too narrow the answer
    is no, and so it comes 10 times as fast as from the search."""

    def coarse(those: np.ndarray) -> np.ndarray:        # two centimetres, and the first direction once more behind the last one
        those = those.reshape(shape)
        those = np.pad(those, ((0, 1), (0, shape[1] % 2), (0, shape[2] % 2)))
        those[-1] = those[0]
        return those[:, ::2, ::2] | those[:, 1::2, ::2] | those[:, ::2, 1::2] | those[:, 1::2, 1::2]

    start = np.zeros(free.size, dtype=bool)
    start[begins] = True
    parts, many = label(coarse(free), np.ones((3, 3, 3)))
    same = np.arange(many + 1)                          # the parts that belong together across the first and the last direction
    pairs = np.unique(np.stack([parts[0], parts[-1]], axis=-1).reshape(-1, 2), axis=0)
    for _ in range(3):
        for a, b in pairs[(pairs > 0).all(axis=1)]:
            same[a] = same[b] = min(same[a], same[b])
    here, there = np.unique(parts[coarse(start)]), np.unique(parts[coarse(wanted)])
    return bool(np.isin(same[here[here > 0]], same[there[there > 0]]).any())


class Way(NamedTuple):
    poses: np.ndarray                   # (x, y, yaw), from where it begins to its goal
    costs: int
    begins: int = 0                     # at which of the starts


def search(ground: Ground, start, goals: np.ndarray, tight: float = TIGHT, starts: tuple = (), limit: int = 10 ** 6,
           places: Optional[np.ndarray] = None) -> Optional[Way]:
    """The cheapest way from the robot to one of the goals: straight on, in curves of 1 m and more, and with turns on the spot.

    goals: poses. Near the robot it may be as close to something as it stands now, everywhere else KEEPS stay free, or
    ``tight`` where nothing else leads on. starts: (pose, what it costs to get there) of other places where it may begin instead; then nowhere is it
    closer to anything than ``tight``. places: instead of goals, for every cell of the window: may the way end there, whichever way the robot looks?
    None: there is no way for less than ``limit``."""

    room, plane, wide = ground.room.ravel(), int(ground.size[0] * ground.size[1]), int(ground.size[1])
    (n, i, j), usual, begins = ground.node(start), round(1000.0 * tight), []
    for k, (pose, costs) in enumerate(starts or ((start, 0),)):
        m, u, v = ground.node(pose)
        node = (m * int(ground.size[0]) + u) * wide + v
        if 0 <= u < ground.size[0] and 0 <= v < wide and (not starts or room[node] >= usual):
            begins.append((node, costs, k))
    if not begins:
        return None
    here = usual if starts else min(int(room[begins[0][0]]) - 3, usual)
    if here < 4:
        return None
    price, price_here = _price(usual), _price(here)
    x, y = np.arange(ground.size[0])[:, None] - i, np.arange(wide)[None, :] - j
    near = (np.hypot(x, y) * CELL < NEAR).ravel()
    wanted = np.zeros(room.size, dtype=bool)
    for goal in goals:
        a, b, c = ground.node(goal)
        for turn in range(-2, 3):
            for u in range(max(0, b - 2), min(int(ground.size[0]), b + 3)):
                for v in range(max(0, c - 2), min(wide, c + 3)):
                    wanted[(((a + turn) % TURNS) * int(ground.size[0]) + u) * wide + v] = True
    if places is not None:
        wanted = np.tile(places.ravel(), TURNS)
    wanted &= room >= usual
    if not wanted.any() or not _joined((room >= usual) | (np.tile(near, TURNS) & (room >= here)), [node for node, *_ in begins], wanted, ground.room.shape):
        return None

    def found(nodes: np.ndarray, costs: int) -> Way:
        return Way(ground.poses(nodes), int(costs), next(k for node, _, k in begins if node == nodes[0]))

    # At least so much it costs from every place to the next goal: so the search goes there first.
    away = (np.min([np.hypot(x + i - b, y + j - c) for _, b, c in (ground.node(goal) for goal in goals)], axis=0) if places is None else
            distance_transform_edt(~places)).ravel()
    left = np.floor(away * 0.9 * CELL / UNIT).astype(np.int32)
    if (fast := compiled()) is not None:
        way = fast.cheapest_way(room, ground.room.shape, (i, j), *np.array(begins, dtype=np.int64).T[:2], usual, price, price_here, wanted, left,
                                ground.swing, ground.sill, limit)
        return None if way is None else found(*way)
    step = STEPS[:, 0] * wide + STEPS[:, 1]
    between = np.rint(np.array([0.25, 0.5, 0.75, 1.0])[:, None, None] * STEPS[None]).astype(int)
    between = between[..., 0] * wide + between[..., 1]
    narrow, soon = (ground.room >= usual) & (ground.room < round(1000.0 * KEEPS)), np.zeros(ground.room.shape, dtype=bool)
    for n, (a, b) in enumerate(STEPS):                      # is it narrow in one of the next three steps straight on?
        for k in (1, 2, 3):
            soon[n] |= np.roll(narrow[n], (-k * a, -k * b), axis=(0, 1))
    soon = soon.ravel()

    # Where it may neither turn nor drive a curve to that side.
    held = {} if ground.swing is None else {by: (np.min([np.roll(ground.swing, -by * k, axis=0) for k in range(1, SWING_TURNS + 1)], axis=0)
                                                 < np.minimum(ground.swing, SWING_LEAST)).ravel() for by in (1, -1)}
    sill = None if ground.sill is None else ground.sill.ravel()
    if sill is not None:
        held = {by: (sill & (1 if by > 0 else 2) > 0) | held.get(by, False) for by in (1, -1)}

    def dearer(nodes: np.ndarray, price_there: np.ndarray) -> np.ndarray:
        """What a turn costs there on top, where it is narrow or soon will be."""

        return np.where(price_there >= NARROW, FIRST_STRAIGHT * price_there, RUN_UP * soon[nodes])

    done, came, mark = np.zeros(room.size, dtype=bool), np.zeros(room.size, dtype=np.int8), np.empty(room.size, dtype=np.int32)
    waiting, idle = {}, 0
    for node, costs, _ in begins:
        waiting.setdefault((costs + int(left[node % plane])) // AT_ONCE, []).append((np.array([node]), np.array([9], dtype=np.int8), np.array([costs], dtype=np.int32)))
    now = min(waiting)
    while idle < (FELT_ASKEW + 1000) // AT_ONCE and now * AT_ONCE < limit:  # more than the dearest single move costs
        if now not in waiting:
            now, idle = now + 1, idle + 1
            continue
        idle = 0
        those, how, paid = (np.concatenate(part) for part in zip(*waiting.pop(now)))
        fresh = ~done[those]
        those, how, paid = those[fresh], how[fresh], paid[fresh]
        order = np.argsort(-paid, kind="stable")            # of several ways to one place the cheapest is written last
        those, how, paid = those[order], how[order], paid[order]
        number = np.arange(those.size, dtype=np.int32)
        mark[those] = number
        fresh = mark[those] == number
        those, how, paid = those[fresh], how[fresh], paid[fresh]
        done[those], came[those] = True, how
        there = wanted[those]
        if there.any():
            way = [int(those[there][paid[there].argmin()])]
            while came[way[-1]] != 9:                   # how: straight on 0, with a turn 1 or -1 before it; on the spot 3 or -3
                at, move = way[-1], int(came[way[-1]])
                if abs(move) == 3:
                    way.append((at - move // 3 * plane) % room.size)
                else:
                    way.append((at - int(step[at // plane]) - move * plane) % room.size)
            return found(np.array(way[::-1]), paid[there].min())
        nodes, moves, costs = [], [], []
        for move in (0, 1, -1):
            turned = (those + move * plane) % room.size
            to, close = turned // plane, near[turned % plane]
            on_it = np.minimum(turned + between[:, to], room.size - 1)
            least = room[on_it].min(axis=0)
            price_there = np.where(close, price_here[least], price[least])
            free = price_there > 0
            if move and held:
                free &= ~held[move][those]
            nodes.append((turned + step[to])[free])
            rules = np.zeros(1, dtype=np.uint8) if sill is None else sill[turned] | np.bitwise_or.reduce(sill[on_it], axis=0)
            askew = np.where(rules & 8 > 0, FELT_ASKEW, ASKEW * (rules & 4 > 0))
            costs.append((paid + price_there * LONG[to] + (dearer(turned, price_there) + TURN if move else 0) + askew)[free])
            moves.append(np.full(nodes[-1].size, move, dtype=np.int8))
        for move in (3, -3):
            turned = (those + move // 3 * plane) % room.size
            price_there = np.where(near[turned % plane], price_here[room[turned]], price[room[turned]])
            free = price_there > 0
            if held:
                free &= ~held[move // 3][those]
            if sill is not None:
                free &= sill[those] & 16 == 0
            nodes.append(turned[free])
            costs.append((paid + price_there + TURN + dearer(turned, price_there))[free])
            moves.append(np.full(nodes[-1].size, move, dtype=np.int8))
        nodes, moves, costs = np.concatenate(nodes), np.concatenate(moves), np.concatenate(costs).astype(np.int32)
        fresh = ~done[np.minimum(nodes, room.size - 1)]
        nodes, moves, costs = nodes[fresh], moves[fresh], costs[fresh]
        at = np.maximum((costs + left[nodes % plane]) // AT_ONCE, now)
        for k in np.unique(at):
            those = at == k
            waiting.setdefault(int(k), []).append((nodes[those], moves[those], costs[those]))
    return None


def for_each_part(things: Things, keeps: float) -> np.ndarray:
    """So much room for each part of the outline: less than TIGHT only for the arms."""

    least = np.full((1, len(things.starts)), max(keeps, min(TIGHT, KEEPS)))
    least[:, ARM_PARTS] = keeps
    return least


class Ahead(NamedTuple):
    """What the outline finds on the next metres of the path."""

    way: Optional[np.ndarray] = None    # poses (x, y, yaw) from the robot to where its path fits again
    keeps: float = KEEPS                # m that stay free beside it on that way
    back: float = 0.0                   # m that it first goes back on the way it has just come: that is where ``way`` begins
    stuck: Optional[np.ndarray] = None  # the first pose on the path that does not fit, if no way leads past it
    fits: bool = False                  # the path itself fits, with KEEPS, or with a little less where no better way leads on


def turned(way: np.ndarray) -> float:
    """How far it turns on that way in all, rad."""

    return float(np.abs(np.diff(np.unwrap(way[:, 2]))).sum())


def meets_askew(way: np.ndarray, sill: Sill) -> float:
    """How far from square to this threshold the robot is on that way when one of its casters gets to it, rad. 0: none does."""

    if len(way) < 2:
        return 0.0
    fine, worst, c, s = np.arange(0.0, len(way) - 1 + 1e-9, 0.1), 0.0, math.cos(sill.yaw), math.sin(sill.yaw)
    x, y, yaw = (np.interp(fine, np.arange(len(way)), column) for column in (way[:, 0] - sill.x, way[:, 1] - sill.y, np.unwrap(way[:, 2])))
    for side in (1, -1):
        a, b = x - CASTERS[0] * np.cos(yaw) - side * CASTERS[1] * np.sin(yaw), y - CASTERS[0] * np.sin(yaw) + side * CASTERS[1] * np.cos(yaw)
        along, across = c * a + s * b, c * b - s * a
        over = np.flatnonzero((along[:-1] < 0.0) != (along[1:] < 0.0))
        worst = max([worst, *(abs(math.remainder(yaw[k] - sill.yaw, math.pi)) for k in over if abs(across[k]) < sill.width / 2.0 + 0.05)])
    return worst


def comes_square(pose, turn: float, far: float) -> np.ndarray:
    """The poses on the next so many metres if the robot drives towards a point 35 cm ahead in a direction that lies ``turn`` further to the left:
    it comes round within 12 cm (door_path, DoorPath._comes_square)."""

    steps = np.arange(0.0, far + 0.03, 0.03)
    yaws = pose[2] + turn * (1.0 - np.exp(-steps / 0.12))
    return np.column_stack([pose[0] + np.cumsum(np.cos(yaws)) * 0.03, pose[1] + np.cumsum(np.sin(yaws)) * 0.03, yaws])


def straight_then_round(pose, first: float, turn: float, radius: float, far: float) -> np.ndarray:
    """The poses on the next so many metres if the robot first rolls straight on, and then turns by ``turn`` on a bend (door_path, DoorPath._rolls_on)."""

    steps = np.arange(0.0, far + 0.02, 0.02)
    yaws = pose[2] + math.copysign(1.0, turn) * np.clip((steps - first) / radius, 0.0, abs(turn))
    return np.column_stack([pose[0] + np.concatenate([[0.0], np.cumsum(np.cos(yaws[1:])) * 0.02]),
                            pose[1] + np.concatenate([[0.0], np.cumsum(np.sin(yaws[1:])) * 0.02]), yaws])


def _over_it_askew(poses: np.ndarray, far: np.ndarray, sill: Sill) -> Optional[float]:
    """How far on that path both casters are over the threshold, if it meets it askew. None: it meets it square, or not at all."""

    if meets_askew(poses, sill) < NEARLY_SQUARE:
        return None
    along = np.abs((poses[:, 0] - sill.x) * math.cos(sill.yaw) + (poses[:, 1] - sill.y) * math.sin(sill.yaw))
    return float(far[int(along.argmin())]) + 0.32


def _dead_end(way: Way, sills: tuple, things: Things, ground: Ground, goals: np.ndarray, tight: float) -> bool:
    """That way crosses a threshold askew. There the robot comes square to it, and has not the room for that, or from there nothing leads on."""

    if way.costs < FELT_ASKEW:
        return False
    rules, ground.sill = ground.sill, None
    try:
        for sill in sills:
            if not sill.felt or meets_askew(way.poses, sill) < NEARLY_SQUARE:
                continue
            ahead = 1.0 if math.cos(way.poses[0, 2] - sill.yaw) > 0.0 else -1.0
            over = ahead * ((way.poses[:, 0] - sill.x) * math.cos(sill.yaw) + (way.poses[:, 1] - sill.y) * math.sin(sill.yaw)) >= 0.0
            here = way.poses[int(over.argmax())] if over.any() else way.poses[0]
            square = comes_square(here, -math.remainder(here[2] - sill.yaw, math.pi), 0.30)
            if not things.good(square, for_each_part(things, tight - ROUGH)).all() or search(ground, square[-1], goals, tight - ROUGH) is None:
                return True
    finally:
        ground.sill = rules
    return False


def in_the_middle(way: np.ndarray, things: Things, enough: float = TIGHT) -> np.ndarray:
    """The same way, but where it is narrow in the middle, to a millimetre or two.

    The search knows places one centimetre apart. In a door of 70 cm its way had 3.3 cm on one side and 4.7 on the other. A little noise, and the motion
    gate held the robot there (home w4_4, whole software, 2026-12-29). Where the robot stands now the way stays, and it moves over gently: in a hall
    it was led 2 cm aside within 10 cm, so sharply that the motion gate held it for up to 50 s, with 4.9 cm on each side (home w1_4, 2026-12-30). As
    gently as leaves ``enough`` free."""

    aside = np.arange(-4, 5) * 0.002
    normal = np.stack([-np.sin(way[:, 2]), np.cos(way[:, 2])], axis=1)
    moved = np.repeat(way[None], len(aside), axis=0)
    moved[..., :2] += aside[:, None, None] * normal[None]
    room = things.parts(moved.reshape(-1, 3)).min(axis=1).reshape(len(aside), len(way))
    away = np.hypot(*(way[:, :2] - way[0, :2]).T)
    narrow = (room[4] < KEEPS + 0.006) & (away > 0.05)
    if len(way) < 3 or not narrow.any():
        return way
    best = np.where(narrow, aside[(room - 0.02 * np.abs(aside)[:, None]).argmax(axis=0)], 0.0)
    best = np.where(narrow, np.convolve(best, np.ones(3), "same") / np.maximum(np.convolve(narrow, np.ones(3), "same"), 1.0), 0.0)
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(way[:, :2], axis=0).T))]
    for over in MOVES_OVER_IN:
        begun = np.clip((run - 0.05) / over, 0.0, 1.0)
        middle = way.copy()
        middle[:, :2] += (best * begun * begun * (3.0 - 2.0 * begun))[:, None] * normal
        if things.parts(middle[away >= NEAR]).min(initial=1.0) >= enough:
            break
    return middle if things.parts(middle[narrow]).min() >= room[4][narrow].min() else way


def way_through(robot, path: np.ndarray, points: np.ndarray, hands: bool = False, spare=None, tight: float = TIGHT, wedged: bool = False,
                wanted: float = KEEPS, behind: Optional[np.ndarray] = None, alone: Optional[np.ndarray] = None, sills: tuple = (),
                held: tuple = ()) -> Ahead:
    """points: what the LiDARs see, in the frame of the path. spare: poses -> truth values, places for which others answer. tight: less than
    TIGHT if the arms may pass something closer than the motion gate usually wants (door_path.Limits.own_way). wedged: the path may fit, but where
    the robot stands it cannot turn to it: a way onto the path, then. wanted: with so much room the path is good enough, and nothing is looked for.
    behind: poses of the way that it has just come, from right behind it on. From there a straight run may lead in where from here none does.
    alone: those of the points that only the L2 sees. sills: doors that it may cross. held: (side, m) as for ``Ground.holds``."""

    points = np.asarray(points, dtype=float).reshape(-1, 2)
    points = points[np.hypot(points[:, 0] - robot[0], points[:, 1] - robot[1]) < REACH + 1.0]
    things = Things(points, hands)
    poses, far = poses_on(np.asarray(path, dtype=float), robot, REACH)
    others = np.zeros(len(poses), dtype=bool) if spare is None else spare(poses)
    bad = where_it_does_not_fit(poses, far, things, others, wanted)
    leads_on, nearly = not wedged and not held, bad is not None     # it does not fit, but perhaps only for want of a little room
    if bad is None or bad[0] > AHEAD:
        askew = max((over for over in (_over_it_askew(poses, far, sill) for sill in sills if sill.felt) if over is not None), default=None)
        if not wedged and askew is None and not held:
            return Ahead(fits=True)
        bad = 0.0, askew or 0.0
    room, past = things.parts(poses).min(axis=1), far > bad[1] + 0.02
    for keeps in (KEEPS, tight):
        beyond = np.flatnonzero(things.good(poses, for_each_part(things, keeps)) & ~others & past)
        if len(beyond):
            break
    else:
        return Ahead()                                  # so far as it sees it does not fit anywhere on the path: nobody knows what comes then
    # The first places where it fits again; a little further on, if there is more room.
    goals = beyond[far[beyond] <= far[beyond[0]] + 0.45]
    goals = goals[room[goals] >= min(room[goals].max(), 0.07) - 0.004]
    corners, search_for = poses[: goals[-1] + 1, :2], tight - ROUGH
    ground, back = Ground(points, corners.min(axis=0) - BESIDE, corners.max(axis=0) + BESIDE, hands, search_for, alone, sills), 0.0
    ground.holds(robot, held)
    found = search(ground, robot, poses[goals], search_for)
    if found is None and sills and ground.sill.any() and not any(sill.felt for sill in sills):
        ground.sill = None                              # better askew over a threshold than not at all, if there is one
        ground.holds(robot, held)
        found = search(ground, robot, poses[goals], search_for)
    if found is not None and _dead_end(found, sills, things, ground, poses[goals], tight):
        found = None
    turns = math.inf if found is None else turned(found.poses)
    slants = found is not None and found.costs >= FELT_ASKEW            # over a threshold that it has felt: it would jam there
    if behind is not None and len(behind) and (turns > TURNS_LESS or slants):
        # With something in its hands it stood 35 cm in front of a gap of 70 cm, 6 cm beside its middle. Forwards only a turn all the way round led
        # there, and then another. It got as far as the wall, and stood there for good (home w5_4, whole software, 2026-12-30).
        run = np.cumsum(np.hypot(*np.diff(np.vstack([[robot[:2]], behind[:, :2]]), axis=0).T))
        costs = BACK_UNIT * run / UNIT + TURN * np.abs(np.angle(np.exp(1j * (behind[:, 2] - robot[2])))) * TURNS / (2.0 * math.pi)
        starts = tuple((pose, int(c)) for pose, c, r in zip(behind, costs, run) if r > 0.03)
        further = search(ground, robot, poses[goals], search_for, starts) if starts else None
        if (further is not None and (turned(further.poses) < turns - TURNS_LESS or slants and further.costs < found.costs - FELT_ASKEW / 2)
                and not _dead_end(further, sills, things, ground, poses[goals], tight)):
            found, back = further, float(run[len(run) - len(starts) + further.begins])
    way, beside = None, 0.0
    if found is not None:                               # in the middle to the millimetre, and then measured exactly
        way = in_the_middle(found.poses, things, tight)
        beside = things.parts(way[np.hypot(way[:, 0] - robot[0], way[:, 1] - robot[1]) >= NEAR]).min(initial=1.0)
    # A path with a little less room than usual led into a door at a slant, and nobody looked for a better way until the robot stood at the post
    # (home w4_4, whole software, 2026-12-29). Where there is none, it stays as it is. Nor is one better that has no more room, or turns all the way
    # round for it: between the posts of a door of 68 cm the path met the threshold 11 degrees askew, and the robot left it for a way that turned by 399
    # degrees. After the first 140 it stood askew beside the leaf, for good (calculated drive, home 24, 2026-12-30).
    if beside < tight - 0.001 or leads_on and (nearly and beside < KEEPS - 0.004 or turned(way) > ROUND_FOR_IT):
        less = where_it_does_not_fit(poses, far, things, others)
        if less is None or less[0] > AHEAD:
            return Ahead(fits=True, keeps=ENOUGH)
        if beside < tight - 0.001 or turned(way) > ROUND:
            return Ahead(stuck=poses[int((far >= less[0]).argmax())])
    elif turned(way) > ROUND:
        # Also not when it is wedged in or looks for a better way than the one it is on. On a way with 3.9 cm past the handle in a narrow door it was given
        # one with 4.8 cm that led out again, round, and in. Half round it changed its mind, and stood there for good (whole software, GitHub, 2026-12-31).
        return Ahead()
    return Ahead(way, KEEPS if beside >= KEEPS - 0.004 else tight, back)


def to_an_open_place(robot, points: np.ndarray, hands: bool = False, tight: float = TIGHT, alone: Optional[np.ndarray] = None, sills: tuple = (),
                     on_the_floor: Optional[Callable] = None, held: tuple = ()) -> Ahead:
    """From here to the next place where the robot can turn all the way round, wherever its path leads (``Ahead.way``, or None).

    Beside a cupboard in a hall 67 cm wide it was told to turn back. There was no room for that, and the way back is known for 30 cm only. But 1.8 m
    further on it could have turned. ``way_through`` looks for places on the path, and 80 cm beside it. In homes of independent agents such a way
    out led from 32 of 36 places where robots stood for good, with 2.5 cm to spare and more, and most of them were less than half a metre long
    (calculated, 2026-12-30). points, alone, sills, held: as for ``way_through``. on_the_floor: places -> truth values: does the map show floor there?"""

    robot, points = np.asarray(robot, dtype=float), np.asarray(points, dtype=float).reshape(-1, 2)
    for reach in OUT:
        near = points[(np.abs(points - robot[:2]) < reach + 0.60).all(axis=1)]
        ground = Ground(near, robot[:2] - reach, robot[:2] + reach, hands, tight - ROUGH, alone, sills)
        ground.holds(robot, held)
        places = (ground.room >= round(1000.0 * OPEN)).all(axis=0)
        if on_the_floor is not None and places.any():
            i, j = np.nonzero(places)
            places[i, j] = on_the_floor(ground.low + CELL * np.stack([i, j], axis=1))
        found = search(ground, robot, np.empty((0, 3)), tight - ROUGH, places=places) if places.any() else None
        if found is None or found.costs >= FELT_ASKEW and _dead_end(found, sills, Things(near, hands), ground, found.poses[-1:], tight):
            continue
        things = Things(near, hands)
        way = in_the_middle(found.poses, things, tight)
        beside = things.parts(way[np.hypot(way[:, 0] - robot[0], way[:, 1] - robot[1]) >= NEAR]).min(initial=1.0)
        if beside >= tight - 0.001:
            return Ahead(way, KEEPS if beside >= KEEPS - 0.004 else tight)
    return Ahead()


def closed_across(stuck: np.ndarray, points: np.ndarray, wide: float = 0.80) -> Optional[tuple]:
    """((x, y), (x, y)) of the two things between which the path does not fit at that pose, one on each side, or None: one side is open."""

    c, s = math.cos(stuck[2]), math.sin(stuck[2])
    to = np.asarray(points, dtype=float).reshape(-1, 2) - stuck[:2]
    ahead, aside = to[:, 0] * c + to[:, 1] * s, to[:, 1] * c - to[:, 0] * s
    near = (np.abs(ahead) < 0.35) & (np.abs(aside) < wide)
    ends = []
    for side in (1, -1):
        there = np.flatnonzero(near & (side * aside > 0.0))
        if len(there) == 0:
            return None
        ends.append(there[int(np.hypot(ahead[there], aside[there]).argmin())])
    a, b = (stuck[:2] + to[k] for k in ends)
    if math.dist(a, b) < 0.05:
        return None
    on = (a - b) / math.dist(a, b) * 0.05               # into the things on both sides
    return tuple(map(float, a + on)), tuple(map(float, b - on))


def stage(way: np.ndarray, at: int) -> tuple:
    """The next piece of the way from pose ``at`` on: (how far to turn on the spot first, rad; poses of the curve after it; the last of them on
    the way)."""

    rest = way[at:]
    moves = np.hypot(*np.diff(rest[:, :2], axis=0).T) > 0.001
    turns = np.array([math.remainder(b - a, 2.0 * math.pi) for a, b in zip(rest[:-1, 2], rest[1:, 2])])
    first = int(moves.argmax()) if moves.any() else len(moves)
    spot = float(turns[:first].sum())
    end = first
    while end < len(moves):
        if moves[end]:
            end += 1
            continue
        stop = end
        while stop < len(moves) and not moves[stop]:
            stop += 1
        if abs(turns[end:stop].sum()) > STAGE:          # there it stops and turns
            break
        end = stop
    return spot, rest[first:end + 1], at + min(end, len(rest) - 1)
