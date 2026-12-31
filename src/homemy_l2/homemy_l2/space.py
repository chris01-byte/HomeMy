"""How much room the arms have beside the robot in front of a table. No ROS here.

An arm swings up to 45 cm outwards there. An open cupboard door, a wall, or a fridge that stands out would be in its way, and it has no
eyes for that (arm repository, contracts/flaeche.md). At the table the L2 sees nothing beside the shoulders and behind them. But the
robot has come straight, and from half a metre further back all of that lay ahead. So the clouds of its way count together with
those of now. Only where the L2 has looked through is it free; where nobody has looked, nobody says so.

Everything is in base_footprint of the robot as it stands.
"""

import math
from collections import deque
from typing import NamedTuple

import numpy as np

from .edge import EYE
from .obstacles import _seen_from
from .scan import Newcomers

CELL = 0.05                     # m
NEAREST, WIDE = 0.30, 0.80      # m beside the robot's centre: up to there hang its arms, and further out it does not look
BACK = 0.50                     # m behind the shoulders: the robot drives back and draws the elbow of the grasping arm through there
HEIGHTS = 0.40, 1.45            # m above the floor in which an arm works
STANDS_OUT = 0.09               # m before the edge: closed doors and their handles. An arm swings past them, they only take away from ahead
EVERY, KEPT = (0.02, math.radians(3)), 160      # m or rad between two clouds of the way that are kept, and how many: two ways to a table
OLD = 300.0                     # s; what the L2 saw longer ago counts no more, somebody may have come (arm session, 2026-12-27)
WHERE_IT_STANDS = 4, 0.003      # so many clouds are kept from one place, where the robot has not moved further than this, m
FADES = 0.5                     # so much a view of a place still counts when the L2 has looked there again
STANDS, ALONE = 0.10, 2.0       # share of the rays that must end in a place, and how many at least, before something stands there
LOOKED = 0.90                   # share of the places in a slice that somebody must have seen before it counts as free
BEHIND = 0.04                   # m that a ray must go on behind a place before that counts as free
ENOUGH_BACK = 0.10              # m behind the shoulders that must have been seen. With so much the arm puts something down if it is free
                                # 40 cm beside its shoulder (arm repository, contracts/auftrag.md, 2026-12-30)
NOISE = 0.01                    # m by which it says less than it has measured
PERSON, ENOUGH = 0.20, 0.61     # m from the legs of somebody to as far as his body and his arms reach, and m beside the robot's
                                # centre with which its arm grasps as anywhere else (arm repository, contracts/flaeche.md)


class Space(NamedTuple):
    """Free all around the robot up to here, m from its centre. WIDE beside it: at least so much."""
    left: float
    right: float
    front: float                # the edge of the table; closed doors beside it and their handles may stand out by up to STANDS_OUT
    back: float

    def without(self, people):
        """What is left of it where somebody has come. people: (n, 2) points of his legs in base_footprint.

        Beside the robot it ends before him. If he stands behind the shoulders, and so near that this would be too little for the arm,
        it reaches back less far instead: the arm may still work with its elbow close to it.
        """
        x, y = np.asarray(people, float).reshape(-1, 2).T
        here, sides, back = (x < self.front) & (np.abs(y) < WIDE + PERSON), [self.left, self.right], self.back
        for i, side in enumerate((y > 0, y <= 0)):
            if not (here & side).any():
                continue
            ahead, aside = x[here & side].max(), np.abs(y[here & side]).min()
            if ahead < -PERSON - CELL and aside - PERSON < ENOUGH:
                back = min(back, float(-ahead - PERSON))
            else:
                sides[i] = min(sides[i], max(NEAREST, float(aside - PERSON)))
        return Space(*sides, self.front, back)


class SpaceBeside:
    def __init__(self):
        self.way, self.from_here = deque(maxlen=KEPT), 0        # (where the robot was, points, when); so many of them from the last place
        self.newcomers = Newcomers()                            # what the small LiDAR in the base has seen on the same way

    def forget(self):
        self.way.clear()
        self.newcomers = Newcomers()

    def on_way(self, points, where, at=0.0):
        """A cloud from the way to the table. where: (x, y, yaw) in the odometry frame. at: s, when it came."""
        last = self.way[-1][0] if self.way else (math.inf, 0.0, 0.0)
        moved, turned = math.dist(last[:2], where[:2]), abs(math.remainder(last[2] - where[2], math.tau))
        here = moved < EVERY[0] and turned < EVERY[1]
        if here and (moved > WHERE_IT_STANDS[1] or self.from_here >= WHERE_IT_STANDS[0]):
            return
        self.from_here = self.from_here + 1 if here else 1
        self.way.append((where, points.astype(np.float32), at))

    def look(self, where, front, most=KEPT, now=0.0):
        """What the way has shown, for a robot that stands there now, the edge front m ahead of it.

        most: so many clouds at most, spread over the way. Each takes 2 to 3 ms, and while it drives the robot must not wait for that.
        now: s, what is OLD by then does not count.
        """
        seen, way = _Seen(front), [(then, points) for then, points, at in self.way if now - at <= OLD]
        for then, points in way[-1::-math.ceil(len(way) / most)][::-1] if way else ():
            seen.add(_seen_from(where, then, points), _seen_from(where, then, np.array([EYE]))[0])
        return seen


    def is_enough(self, where, front):
        """Would the arm hear enough of the room to move at all? With a bottle in the hand it did not when the robot had come from less than
        0.8 m before the edge: the bottle hid 1 of 10 places (virtual drive, 2026-12-29). Where nobody looks, nobody asks either."""
        if not self.way:
            return True
        space, _ = self.look(where, front).space()
        return space is not None and space.back >= ENOUGH_BACK


class _Seen:
    """Places of 5 cm on both sides: how many rays ended there and how many went through, the last ones counting most."""

    def __init__(self, front):
        self.front = front
        self.columns = max(1, round((front - STANDS_OUT + BACK) / CELL))            # the last one ends where closed doors may stand
        self.begin = front - STANDS_OUT - self.columns * CELL
        self.size = 2, round((WIDE - NEAREST) / CELL) + 1, self.columns, round((HEIGHTS[1] - HEIGHTS[0]) / CELL)
        self.ended, self.through, self.beside = np.zeros(self.size), np.zeros(self.size), np.zeros(self.size)     # beside: sum of |y|

    def _place(self, side, x, slice_, z):
        """Number of the place, -1 outside."""
        i, k = np.floor((x - self.begin) / CELL).astype(int), np.floor((z - HEIGHTS[0]) / CELL).astype(int)
        inside = (i >= 0) & (i < self.size[2]) & (k >= 0) & (k < self.size[3]) & (slice_ >= 0) & (slice_ < self.size[1])
        return np.where(inside, np.ravel_multi_index((side, np.clip(slice_, 0, self.size[1] - 1), np.clip(i, 0, self.size[2] - 1),
                                                      np.clip(k, 0, self.size[3] - 1)), self.size), -1)

    def add(self, points, eye):
        x, y, z = points.T
        side, slice_ = (y > 0).astype(int), np.floor((np.abs(y) - NEAREST) / CELL).astype(int)
        at = self._place(side, x, slice_, z)
        ended, beside = (np.bincount(at[at >= 0], weight, self.ended.size).reshape(self.size) for weight in (None, np.abs(y[at >= 0])))
        # Every ray crosses the middle of each slice once, at most.
        ray = points - eye
        length = np.linalg.norm(ray, axis=1)
        middles = NEAREST + CELL * (np.arange(self.size[1]) + 0.5)
        through = np.zeros(self.ended.size, int)
        for number, sign in enumerate((-1, 1)):
            outwards = np.flatnonzero(sign * ray[:, 1] > 1e-3)
            share = (sign * middles - eye[1])[None] / ray[outwards, 1][:, None]                      # of the ray up to there
            ok = (share > 0) & (share * length[outwards][:, None] < length[outwards][:, None] - BEHIND)
            row, column = np.nonzero(ok)
            t, r = share[row, column], outwards[row]
            at = self._place(np.full(len(row), number), eye[0] + t * ray[r, 0], column, eye[2] + t * ray[r, 2])
            through += np.bincount(at[at >= 0], minlength=through.size)
        through = through.reshape(self.size)
        seen = (ended + through) > 0
        for known, new in ((self.ended, ended), (self.through, through), (self.beside, beside)):
            known[seen] = FADES * known[seen] + new[seen]

    def beside_it(self):
        """[(m to what stands nearest to the left, number of the slice in which it begins), the same to the right]; WIDE, None: nothing seen."""
        stands, found = (self.ended >= ALONE) & (self.ended >= STANDS * (self.ended + self.through)), []
        for side in (1, 0):
            first = next((k for k in range(self.size[1]) if stands[side, k].any()), None)
            if first is None:
                found.append((WIDE, None))
                continue
            both = slice(first, first + 2)      # a door that stands between two slices has its points in both
            ended, summed = self.ended[side, both].sum(axis=0), self.beside[side, both].sum(axis=0)
            found.append((min(WIDE, float((summed / np.maximum(ended, 1e-9))[stands[side, first]].min()) - NOISE), first))
        return found

    def space(self):
        """(Space, ""), or (None, why) if nobody has looked there."""
        looked, found, free = self.ended + self.through > 0, self.beside_it(), np.ones(self.columns, bool)
        for side, (_, first) in zip((1, 0), found):
            free &= looked[side, :first].mean(axis=(0, 2)) >= LOOKED if first != 0 else True
        beside = [y for y, _ in found]
        behind = self.columns - int(np.argmin(free[::-1])) if not free.all() else 0
        if behind >= self.columns:
            return None, "nobody has looked beside the robot"
        return Space(*beside, self.front, -(self.begin + behind * CELL)), ""
