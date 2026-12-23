"""Do the wheels turn without the robot moving? Numpy only; no ROS.

At the edge of a carpet the small casters can stop HomeMy while its wheels spin on the smooth floor. The odometry then
says that it drives, and Nav2's progress checker, which knows only the odometry, never gives up.

The LiDAR knows better: a robot that has moved sees everything from another place. Every few centimetres of odometry this
compares the present scan with the one before: does it fit better to a robot that has moved as the wheels say, or to one
that has stood still? Two such comparisons in a row must agree, or one and a localization that trusts its position no
longer. Without enough to see it says nothing.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np


class SpinWatch:
    def __init__(self, distance: float = 0.06, angle: float = math.radians(6.0), least_beams: int = 40, times: int = 2) -> None:
        self.distance, self.angle, self.least_beams, self.times = distance, angle, least_beams, times
        self.before: Optional[tuple] = None     # (x, y, yaw) of the odometry and the scan at that moment
        self.found = 0                          # comparisons in a row in which the robot stood still
        self.since: Optional[tuple] = None      # (x, y, yaw) of the odometry when the wheels began to spin

    @property
    def spinning(self) -> bool:
        return self.found >= self.times

    def reset(self) -> None:
        self.before, self.found, self.since = None, 0, None

    def lost(self, *now, lidar_x: float = 0.0) -> bool:
        """The localization trusts the position no longer. Is it because the wheels spin? now: as for ``look``.

        It looks at once, on half the way, and one look is enough.
        """

        self.look(*now, lidar_x=lidar_x, part=0.5)
        if self.found:
            self.found = max(self.found, self.times)
        return self.spinning

    def look(self, x: float, y: float, yaw: float, angles: np.ndarray, ranges: np.ndarray, lidar_x: float = 0.0, part: float = 1.0) -> bool:
        """Odometry of the axle and the scan from the same moment; ranges with nan or inf where nothing was seen."""

        if self.before is None:
            self.before = x, y, yaw, np.array(angles, dtype=float), np.array(ranges, dtype=float)
            return self.spinning
        a, b, c, old_angles, old = self.before
        turned = math.remainder(yaw - c, 2.0 * math.pi)
        if math.hypot(x - a, y - b) < part * self.distance and abs(turned) < part * self.angle:
            return self.spinning
        self.before = x, y, yaw, np.array(angles, dtype=float), np.array(ranges, dtype=float)
        share = moved_share((a, b, c), (x, y, yaw), old_angles, old, np.asarray(angles, dtype=float), np.asarray(ranges, dtype=float),
                            lidar_x, self.least_beams)
        if share is None:
            return self.spinning
        if share > 0.35:
            self.found, self.since = 0, None
        else:
            self.since = self.since or (a, b, c)
            self.found += 1
        return self.spinning


def moved_share(before: tuple, now: tuple, old_angles: np.ndarray, old: np.ndarray, angles: np.ndarray, ranges: np.ndarray,
                lidar_x: float = 0.0, least_beams: int = 40) -> Optional[float]:
    """0: the scan has not changed. 1: it has changed as the odometry says. None: too little to see to tell."""

    seen = np.isfinite(old) & (old > 0.05) & (old < 8.0)
    if seen.sum() < least_beams or np.isfinite(ranges).sum() < least_beams:
        return None
    c, s = math.cos(before[2]), math.sin(before[2])
    # The old points in the odometry frame, and then as the LiDAR would see them from where the wheels say it is now.
    px, py = lidar_x + old[seen] * np.cos(old_angles[seen]), old[seen] * np.sin(old_angles[seen])
    wx, wy = before[0] + c * px - s * py - now[0], before[1] + s * px + c * py - now[1]
    c, s = math.cos(now[2]), math.sin(now[2])
    qx, qy = c * wx + s * wy - lidar_x, -s * wx + c * wy
    expected, at = np.hypot(qx, qy), np.arctan2(qy, qx)
    step = (angles[-1] - angles[0]) / (len(angles) - 1)
    # Beam by beam: what it would show if the robot had moved, what it showed before, and what it shows now.
    moved, still = np.full(len(angles), np.nan), np.interp(angles, old_angles, np.where(np.isfinite(old), old, np.nan))
    moved[np.round((at - angles[0]) / step).astype(int) % len(angles)] = expected
    # Only beams tell something for which the answers differ by more than the noise, and not along a wall seen at a flat
    # angle: there the next beam already sees something else.
    with np.errstate(invalid="ignore"):
        differs = (np.abs(moved - still) > 0.03) & (np.abs(np.gradient(still)) < 0.02) & np.isfinite(ranges)
    if differs.sum() < least_beams:
        return None
    off_still, off_moved = (np.median(np.abs(ranges - guess)[differs]) for guess in (still, moved))
    return float(off_still / max(off_still + off_moved, 1e-6))
