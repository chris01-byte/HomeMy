"""Two scans of a robot whose wheels reported nothing in between: has somebody moved it, and how far? No ROS here.

Without motor power anybody can push or turn the robot. The two scans tell it, whether the map knows the room or not: the first
one, from when the motors still held the wheels, takes the place of the map.

What it finds and how often: README.md, section "Hatten die Motoren keinen Strom". It is about 1 cm off and takes 0.3 s.
"""

from __future__ import annotations

import math
from typing import Optional, Tuple

import numpy as np

from homemy_navigation.global_scan_matcher import MapScorer, search_around, transform_points

CELL_M, HALF_M = 0.03, 6.6          # of the grid that the first scan becomes: 6 m around the robot and the way it was pushed
# So much of the second scan has to end within 15 cm of what the first one saw, and of the first one within 15 cm of what the second
# one saw. Of 1929 pushes farther than it searches one looked right all the same, 0.86 one way round and 0.66 the other. Of 951 pushes
# that were found right 99 % had 0.79 or more (two homes, simulation, 2026-12-25).
LEAST_RATIO, LEAST_RATIO_BACK, NEAR_M = 0.80, 0.75, 0.15
# Taken over from homemy_l2/scan.py (241bb1f), measured there at 28 places in two homes: up to four people around the robot change
# 30 % of the bundles at most, 5 cm of pushing at least 32 % and mostly 63, 5 degrees of turning at least 41.
BUNDLE, ELSEWHERE_M, FARTHEST_M, MOVED = 9, 0.03, 4.5, 1 / 3


def been_moved(before: np.ndarray, now: np.ndarray) -> Optional[bool]:
    """``before``, ``now``: the ranges of the two scans, ray by ray in the same directions. None: they cannot tell."""

    if len(before) != len(now):
        return None
    a, b = (np.asarray(ranges, dtype=float)[:len(ranges) // BUNDLE * BUNDLE].reshape(-1, BUNDLE) for ranges in (before, now))
    both = np.isfinite(a) & np.isfinite(b) & (np.fmin(a, b) < FARTHEST_M)
    known = both.sum(axis=1) > BUNDLE // 2
    if known.sum() < max(1, len(known) / 10):
        return None
    with np.errstate(invalid="ignore"):
        further = np.nanmedian(np.where(both, b - a, np.nan)[known], axis=1)
    return bool((np.abs(further) > ELSEWHERE_M).mean() > MOVED)


def grid_from_scan(points: np.ndarray, sensor: Tuple[float, float]) -> np.ndarray:
    """What one scan knows of its surroundings, as an occupancy grid: 100 where a ray ended, 0 up to there, -1 the rest.

    Between two rays, and behind a strut of the robot, it is taken to be free as far as a line between their ends.
    """

    count = round(2 * HALF_M / CELL_M)
    centres = (np.arange(count) + 0.5) * CELL_M - HALF_M
    x, y = np.meshgrid(centres - sensor[0], centres - sensor[1])
    dx, dy = points[:, 0] - sensor[0], points[:, 1] - sensor[1]
    free = np.hypot(x, y) < np.interp(np.arctan2(y, x), *_sorted(np.arctan2(dy, dx), np.hypot(dx, dy)), period=2 * math.pi) - CELL_M
    grid = np.where(free, 0, -1).astype(np.int16)
    at = np.floor((points + HALF_M) / CELL_M).astype(int)
    at = at[((at >= 0) & (at < count)).all(axis=1)]
    grid[at[:, 1], at[:, 0]] = 100
    return grid


def _sorted(angles: np.ndarray, ranges: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(angles)
    return angles[order], ranges[order]


def step_between(before: np.ndarray, now: np.ndarray, near: Tuple[float, float, float] = (0.0, 0.0, 0.0), reach_m: float = 0.60, reach_deg: float = 60.0,
                 least: Optional[Tuple[float, float]] = None, *, laser_translation_x: float, laser_translation_y: float,
                 laser_yaw_rad: float) -> Optional[Tuple[float, float, float]]:
    """(x, y, yaw) where the robot stands now, seen from where it stood. None: it was moved too far, or too much is different.

    ``before``, ``now``: the points of the two scans in the frame of the laser, which sits on the robot as the rest says. ``near``: it searches around that.
    ``least``: so much of the scans has to fit, in place of LEAST_RATIO and LEAST_RATIO_BACK.
    """

    laser = dict(laser_translation_x=laser_translation_x, laser_translation_y=laser_translation_y, laser_yaw_rad=laser_yaw_rad)
    was, is_ = (transform_points(points, laser_translation_x, laser_translation_y, laser_yaw_rad) for points in (before, now))
    try:
        around_then, around_now = (MapScorer(grid_from_scan(points, (laser_translation_x, laser_translation_y)), CELL_M, -HALF_M, -HALF_M)
                                   for points in (was, is_))
    except ValueError:                      # nothing in reach
        return None
    found = search_around(around_then, now, pose=near, reach_m=reach_m, reach_deg=reach_deg, **laser)
    step = found.x_m, found.y_m, found.yaw_rad
    c, s = math.cos(step[2]), math.sin(step[2])
    back = -c * step[0] - s * step[1], s * step[0] - c * step[1], -step[2]
    one_way, other_way = least or (LEAST_RATIO, LEAST_RATIO_BACK)
    if found.at_rim or _fits(around_then, is_, step) < one_way or _fits(around_now, was, back) < other_way:
        return None
    return step


def _fits(around: MapScorer, points: np.ndarray, pose: Tuple[float, float, float]) -> float:
    """The share of the points, seen from a robot at ``pose``, that lie on something there."""

    rows, columns, inside = around.world_to_grid_arrays(*transform_points(points, *pose).T)
    return float((around.wall_distance[rows[inside], columns[inside]] <= NEAR_M).sum() / max(1, len(points)))


def after_step(pose: Tuple[float, float, float], step: Tuple[float, float, float]) -> Tuple[float, float, float]:
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return (pose[0] + c * step[0] - s * step[1], pose[1] + s * step[0] + c * step[1],
            math.remainder(pose[2] + step[2], 2 * math.pi))
