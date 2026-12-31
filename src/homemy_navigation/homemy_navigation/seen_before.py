"""What only the L2 has shown near the robot, for as long as the L2 cannot look there again: beside the arms and behind the robot.

The small LiDAR sees of a table no more than its legs, and once the robot has driven past, the L2 does not see the top either. Its filter
remembers such things for 60 s. HomeMY had stood in a doorway for longer than that. It went back a little beside the way on which it had come,
and touched a hall table that the L2 had shown it on the way there (home of an independent agent, whole software, 2026-12-29).

Where the L2 can look, the present cloud counts and nothing else: what it does not show there any more has gone, and is forgotten.

The small LiDAR looks all round, 16 cm above the floor. Of somebody who stands there it sees the legs. When they have gone, the rest has gone, too.
Somebody had stood where HomeMY was to go, and left while it looked elsewhere. It gave way to nobody for more than two minutes, 0.5 m free all round, and
its order ended there (long drive "menschen", GitHub, 2026-12-31).

Pure numpy, no ROS. Points in the frame of the wheels: the localization puts the robot elsewhere on the map now and then, not in the room.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from homemy_navigation.door_path import EYE

SAME = 0.025                            # m between two views of one point at most
KEPT = 300.0                            # s: somebody may have come and gone meanwhile (as at a table, homemy_l2/space.py)
VIEWS = 2                               # one alone may be noise
FAR = 2.5                               # m from the robot: further away nothing matters any more
REACH = 0.68                            # m from its axle the robot can touch something when it goes back, 0.30 m at most, or turns there. A handle further
                                        # away had wandered 10 cm into its door while it turned round, and closed it (home w4_4, 2026-12-29)
IN_VIEW = 0.30, math.radians(60.0), 1.2                 # m ahead of the axle at least, to each side, m away at most: there the L2 looks
FOOT = 0.35                             # m: what the small LiDAR sees so near to it carries it. A wall of the map does not: that never leaves
SHIFTED = 0.20                          # m: while something that is not on the map stands so near to where that was, it may only have moved a little
PAST, BESIDE = 0.08, 0.05               # m: the beams that pass so near to where it was end so far behind it. Then nothing stands there any more
WITHOUT = 3                             # looks at it in a row with nothing below it: something else holds it. The L2 shows for a moment who has just left


def _away(points: np.ndarray, others: np.ndarray) -> tuple:
    """(how far each of them is from the nearest of the others, which one that is). Without others: infinitely far."""

    if len(points) == 0 or len(others) == 0:
        return np.full(len(points), np.inf), np.zeros(len(points), dtype=int)
    return cKDTree(others).query(points)


class SeenBefore:
    def __init__(self) -> None:
        self.points, self.times = np.empty((0, 2)), np.empty(0)
        self.views, self.missed = np.empty(0, dtype=int), np.empty(0, dtype=int)
        self.feet = np.empty((0, 2))                    # what carries each of them, as far as the small LiDAR has shown that, else nan
        self.without = np.empty(0, dtype=int)           # so many looks in a row it has shown nothing there

    @staticmethod
    def _in_view(robot, points: np.ndarray) -> np.ndarray:
        c, s = math.cos(robot[2]), math.sin(robot[2])
        to = points - np.asarray(robot[:2], dtype=float)
        ahead, aside = to[:, 0] * c + to[:, 1] * s, to[:, 1] * c - to[:, 0] * s
        least, wide, most = IN_VIEW
        return (ahead > least) & (np.abs(np.arctan2(aside, ahead)) < wide) & (np.hypot(ahead, aside) < most)

    def look(self, now: float, robot, points: np.ndarray, scan: np.ndarray = np.empty((0, 2)), walls: np.ndarray = np.empty((0, 2))) -> None:
        """points: what only the L2 shows at this moment, near the robot (x, y, yaw). scan: where the beams of the small LiDAR end, however far away.
        walls: of the map, near the robot."""

        points, scan = (np.asarray(p, dtype=float).reshape(-1, 2) for p in (points, scan))
        near = scan[np.hypot(*(scan - np.asarray(robot[:2], dtype=float)).T) < FAR + FOOT]
        loose = near[_away(near, np.asarray(walls, dtype=float).reshape(-1, 2))[0] > 0.08]
        if len(self.points):
            seen, in_view = np.zeros(len(self.points), dtype=bool), self._in_view(robot, self.points)
            for p in points:
                off = np.hypot(*(self.points - p).T)
                seen |= off < SAME
            self.times[seen], self.missed[seen] = now, 0
            # Where the L2 cannot look its filter shows what it remembers, for 60 s: also the way on which somebody has just walked off. That alone is no
            # view, and what carried it stood there before.
            self.views[seen & (in_view | (self.views > 0))] += 1
            looked = np.flatnonzero(seen & in_view)
            feet = self._foot(self.points[looked], near, loose)
            none = np.isnan(feet[:, 0])
            self.without[looked] = np.where(none, self.without[looked] + 1, 0)
            anew = ~none | (self.without[looked] >= WITHOUT)
            self.feet[looked[anew]] = feet[anew]
            self.missed[~seen & (in_view | self._has_left(robot, scan, loose))] += 1
            stays = (now - self.times < KEPT) & (self.missed < 2) & (np.hypot(*(self.points - np.asarray(robot[:2], dtype=float)).T) < FAR)
            self.points, self.times, self.views, self.missed, self.feet, self.without = (
                part[stays] for part in (self.points, self.times, self.views, self.missed, self.feet, self.without))
        for p, looks, foot in zip(points, self._in_view(robot, points), self._foot(points, near, loose)):
            if len(self.points) == 0 or np.hypot(*(self.points - p).T).min() >= SAME:
                self.points, self.times, self.feet = np.vstack([self.points, p]), np.append(self.times, now), np.vstack([self.feet, foot])
                self.views, self.missed, self.without = np.append(self.views, int(looks)), np.append(self.missed, 0), np.append(self.without, 0)

    @staticmethod
    def _foot(points: np.ndarray, scan: np.ndarray, loose: np.ndarray) -> np.ndarray:
        """What carries each of them: the nearest thing that the small LiDAR shows, unless that is a wall of the map."""

        feet, (nearest, which) = np.full((len(points), 2), np.nan), _away(points, loose)
        carries = (nearest < FOOT) & (nearest <= _away(points, scan)[0])
        feet[carries] = loose[which[carries]]
        return feet

    def _has_left(self, robot, scan: np.ndarray, loose: np.ndarray) -> np.ndarray:
        """Of which of them has gone what carried them? The small LiDAR looks through there, and shows nothing beside it that is not on the map."""

        left, carried_ = np.zeros(len(self.points), dtype=bool), np.flatnonzero(np.isfinite(self.feet[:, 0]))
        if len(carried_) == 0 or len(scan) == 0:
            return left
        eye = np.array([robot[0] + EYE * math.cos(robot[2]), robot[1] + EYE * math.sin(robot[2])])
        reach = np.hypot(*(scan - eye).T)
        beams, to = (scan - eye) / np.maximum(reach, 1e-6)[:, None], self.feet[carried_] - eye
        along, beside = to @ beams.T, np.abs(to[:, :1] * beams[:, 1] - to[:, 1:] * beams[:, 0])
        there = (along > 0.0) & (beside < BESIDE)
        through = there.any(axis=1) & (~there | (reach > along + PAST)).all(axis=1)
        left[carried_] = through & (_away(self.feet[carried_], loose)[0] > SHIFTED)
        return left

    def out_of_sight(self, robot) -> np.ndarray:
        """What stands where the L2 cannot look from here, and so near that the robot could touch it. Before it comes to anything else it sees it again."""

        if len(self.points) == 0:
            return self.points
        near = np.hypot(*(self.points - np.asarray(robot[:2], dtype=float)).T) < REACH
        return self.points[(self.views >= VIEWS) & near & ~self._in_view(robot, self.points)]

    def carried(self, along: float, aside: float, turned: float, robot) -> None:
        """The wheels have told a motion that never happened, up to ``robot``: as seen from the robot everything stands where it stood.

        along, aside, turned: that motion, as seen from where it began."""

        yaw = robot[2] - turned
        c, s = math.cos(yaw), math.sin(yaw)
        began = np.array([robot[0] - along * c + aside * s, robot[1] - along * s - aside * c])
        c, s = math.cos(turned), math.sin(turned)
        self.points, self.feet = (np.asarray(robot[:2], dtype=float) + np.stack([c * to[:, 0] - s * to[:, 1], s * to[:, 0] + c * to[:, 1]], axis=1)
                                  for to in (self.points - began, self.feet - began))
