"""The scan of the small LiDAR with less noise: every beam averaged with what the scans just before it showed at the same spot.

One scan measures each spot to about a centimetre. In a gap that leaves 3.5 cm beside each arm the outline fitted in one second and did not fit
in the next, and the robot turned to and fro in front of it for minutes (home of an independent agent, whole software, 2026-12-29). Eight scans
take 0.8 s and leave a third of the noise. Where somebody moves nothing is averaged: what differs by more than 4 cm is another spot.

Pure numpy, no ROS. The motion gate does not use this.
"""

from __future__ import annotations

import math
from typing import Iterable, Tuple

import numpy as np

APART = 0.04                            # m between two measurements of one spot at most: four times the noise


def calm(now: np.ndarray, before: Iterable[Tuple[tuple, np.ndarray]], angle_min: float, step: float, apart: float = APART) -> np.ndarray:
    """The ranges of the present scan, averaged; nan stays nan. before: (x, y, yaw) of the LiDAR then as the LiDAR now would see it, and the
    ranges of that scan."""

    now = np.asarray(now, dtype=float)
    seen, full = np.isfinite(now), max(len(now), round(2.0 * math.pi / step))
    present = np.full(full, np.nan)
    present[:len(now)] = now
    total, many = np.where(np.isfinite(present), present, 0.0), np.isfinite(present).astype(float)
    for (x, y, yaw), ranges in before:
        ranges = np.asarray(ranges, dtype=float)
        good = np.flatnonzero(np.isfinite(ranges))
        at = angle_min + good * step + yaw
        px, py = x + ranges[good] * np.cos(at), y + ranges[good] * np.sin(at)
        far, beam = np.hypot(px, py), np.round((np.arctan2(py, px) - angle_min) / step).astype(int) % full
        with np.errstate(invalid="ignore"):
            same = np.abs(far - present[beam]) < apart
        total += np.bincount(beam[same], far[same], full)
        many += np.bincount(beam[same], minlength=full)
    return np.where(seen, total[:len(now)] / np.maximum(many[:len(now)], 1.0), np.nan)
