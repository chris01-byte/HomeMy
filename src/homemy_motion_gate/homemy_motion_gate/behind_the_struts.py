"""What stands where the small LiDAR cannot look: behind the struts of its own slot.

Six sectors of its scan are blind, and right behind the widest two hang the arms. The robot went straight back out of a doorway. The corner of the wall
had been in view, 19 cm behind its left arm and 3 cm inside the outer edge of it. 8 cm later it lay behind the strut. Neither the motion gate nor
whoever looks for ways knew anything of it any more, and the arm came against it (home w1_4, whole software, GitHub, 2026-12-30).

So what the robot takes into a blind sector by its own motion stays where it was, as its wheels tell, until the scan can look there again; then the scan
counts. What gets there by itself while the robot stands is not known: nobody has seen it stay.

Pure numpy, no ROS. Points are in base_link (X forward, Y left), the memory lies in the frame of the wheels.
"""

from __future__ import annotations

import math
from typing import Optional, Tuple

import numpy as np

KEPT = 300.0                            # s: somebody may have come and gone meanwhile (as in homemy_navigation/seen_before.py)
NEAR = 0.90                             # m from the axle: what is further away comes into view again before the robot gets there
WIDE = math.radians(3.0)                # a blind sector is so wide at least; a beam or two without an echo hide nothing
CELL = 0.005                            # m: one point for each square of that size


def blind_beams(ranges: np.ndarray, angle_increment: float, wide: float = WIDE) -> np.ndarray:
    """Which beams of a full turn show nothing, together with so many neighbours that something may stand there unseen?"""

    dark = np.isnan(np.asarray(ranges, dtype=float))
    if dark.all() or not dark.any():
        return dark
    begin = int(np.flatnonzero(~dark)[0])
    ring = np.concatenate([[False], np.roll(dark, -begin), [False]]).astype(int)
    found = np.zeros(len(dark), dtype=bool)
    runs = np.flatnonzero(np.diff(ring)).reshape(-1, 2)
    for first, end in runs[(runs[:, 1] - runs[:, 0]) * abs(angle_increment) >= wide]:
        found[first:end] = True
    return np.roll(found, begin)


class BehindTheStruts:
    def __init__(self, kept_s: float = KEPT) -> None:
        self.kept_s = kept_s
        self.forget()

    def forget(self) -> None:
        """Nobody knows how the robot has moved since."""

        self.points, self.times, self.shown = np.empty((0, 2)), np.empty(0), np.empty((0, 2))
        self.at: Optional[Tuple[float, float, float]] = None

    def look(self, now: float, at: Tuple[float, float, float], points: np.ndarray, ranges: np.ndarray, angle_min: float, angle_increment: float,
             sensor: Tuple[float, float, float]) -> np.ndarray:
        """What stands in the blind sectors, in base_link.

        at: (x, y, yaw) of base_link by the wheels when the scan was taken. points: what the scan shows, in base_link. ranges: its beams, NaN where it
        shows nothing. sensor: (x, y, yaw) of the LiDAR in base_link."""

        self.at = tuple(map(float, at))
        known, times = np.vstack([self.shown, self.points]), np.append(np.full(len(self.shown), now), self.times)      # of two in a square the newer one
        here = self.seen_from_here(known)
        bearing = np.arctan2(here[:, 1] - sensor[1], here[:, 0] - sensor[0]) - sensor[2]
        beam = np.round(np.mod(bearing - angle_min, 2.0 * math.pi) / angle_increment).astype(int) % len(ranges)
        stays = blind_beams(ranges, angle_increment)[beam] & (np.hypot(*here.T) < NEAR) & (now - times < self.kept_s)
        known, times = known[stays], times[stays]
        _, one = np.unique(np.round(known / CELL).astype(int), axis=0, return_index=True)
        self.points, self.times = known[one], times[one]
        points = np.asarray(points, dtype=float).reshape(-1, 2)
        near, (x, y, yaw) = points[np.hypot(*points.T) < NEAR], self.at
        c, s = math.cos(yaw), math.sin(yaw)
        self.shown = np.column_stack([x + c * near[:, 0] - s * near[:, 1], y + s * near[:, 0] + c * near[:, 1]])
        return self.seen_from_here(self.points)

    def seen_from_here(self, points: np.ndarray) -> np.ndarray:
        """From the frame of the wheels to base_link."""

        if self.at is None or len(points) == 0:
            return np.empty((0, 2))
        x, y, yaw = self.at
        c, s, to = math.cos(yaw), math.sin(yaw), points - (x, y)
        return np.column_stack([c * to[:, 0] + s * to[:, 1], c * to[:, 1] - s * to[:, 0]])
