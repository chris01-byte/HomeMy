"""What only the L2 has shown near the robot, for as long as the L2 cannot look there again: beside the arms and behind the robot.

The small LiDAR sees of a table no more than its legs, and once the robot has driven past, the L2 does not see the top either. Its filter
remembers such things for 60 s. HomeMY had stood in a doorway for longer than that. It went back a little beside the way on which it had come,
and touched a hall table that the L2 had shown it on the way there (home of an independent agent, whole software, 2026-12-29).

Where the L2 can look, the present cloud counts and nothing else: what it does not show there any more has gone, and is forgotten.

Pure numpy, no ROS. Points in the frame of the wheels: the localization puts the robot elsewhere on the map now and then, not in the room.
"""

from __future__ import annotations

import math

import numpy as np

SAME = 0.025                            # m between two views of one point at most
KEPT = 300.0                            # s: somebody may have come and gone meanwhile (as at a table, homemy_l2/space.py)
VIEWS = 2                               # one alone may be noise
FAR = 2.5                               # m from the robot: further away nothing matters any more
REACH = 0.68                            # m from its axle the robot can touch something when it goes back, 0.30 m at most, or turns there. A handle further
                                        # away had wandered 10 cm into its door while it turned round, and closed it (home w4_4, 2026-12-29)
IN_VIEW = 0.30, math.radians(60.0), 1.2                 # m ahead of the axle at least, to each side, m away at most: there the L2 looks


class SeenBefore:
    def __init__(self) -> None:
        self.points, self.times = np.empty((0, 2)), np.empty(0)
        self.views, self.missed = np.empty(0, dtype=int), np.empty(0, dtype=int)

    @staticmethod
    def _in_view(robot, points: np.ndarray) -> np.ndarray:
        c, s = math.cos(robot[2]), math.sin(robot[2])
        to = points - np.asarray(robot[:2], dtype=float)
        ahead, aside = to[:, 0] * c + to[:, 1] * s, to[:, 1] * c - to[:, 0] * s
        least, wide, most = IN_VIEW
        return (ahead > least) & (np.abs(np.arctan2(aside, ahead)) < wide) & (np.hypot(ahead, aside) < most)

    def look(self, now: float, robot, points: np.ndarray) -> None:
        """points: what only the L2 shows at this moment, near the robot (x, y, yaw)."""

        points = np.asarray(points, dtype=float).reshape(-1, 2)
        if len(self.points):
            seen = np.zeros(len(self.points), dtype=bool)
            for p in points:
                off = np.hypot(*(self.points - p).T)
                seen |= off < SAME
            self.times[seen], self.missed[seen] = now, 0
            self.views[seen] += 1
            self.missed[~seen & self._in_view(robot, self.points)] += 1
            stays = (now - self.times < KEPT) & (self.missed < 2) & (np.hypot(*(self.points - np.asarray(robot[:2], dtype=float)).T) < FAR)
            self.points, self.times, self.views, self.missed = (part[stays] for part in (self.points, self.times, self.views, self.missed))
        for p in points:
            if len(self.points) == 0 or np.hypot(*(self.points - p).T).min() >= SAME:
                self.points, self.times = np.vstack([self.points, p]), np.append(self.times, now)
                self.views, self.missed = np.append(self.views, 1), np.append(self.missed, 0)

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
        to, c, s = self.points - began, math.cos(turned), math.sin(turned)
        self.points = np.asarray(robot[:2], dtype=float) + np.stack([c * to[:, 0] - s * to[:, 1], s * to[:, 0] + c * to[:, 1]], axis=1)
