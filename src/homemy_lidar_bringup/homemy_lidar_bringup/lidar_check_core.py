"""Evaluation for the LiDAR check tool. Pure Python and numpy; no ROS.

After Amadeus ``lidar_totzone_messen.py`` (Roboter_ws 05439c7): the robot's
own parts show as returns that are near and do not move at all over many
scans. A person or a box nearby scatters.
"""

from __future__ import annotations

import warnings
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Sector = Tuple[float, float]  # start, end in degrees; end may exceed 180 for a sector across the seam


def beam_count_summary(counts: Sequence[int]) -> Dict:
    if not counts:
        return {"scans": 0}
    counter = Counter(int(c) for c in counts)
    value, hits = counter.most_common(1)[0]
    return {
        "scans": len(counts),
        "min": min(counter),
        "max": max(counter),
        "distinct": len(counter),
        "most_common": value,
        "most_common_share": hits / len(counts),
    }


def rate_hz(stamps_s: Sequence[float]) -> Optional[float]:
    if len(stamps_s) < 2 or stamps_s[-1] <= stamps_s[0]:
        return None
    return (len(stamps_s) - 1) / (stamps_s[-1] - stamps_s[0])


def beam_medians(ranges: np.ndarray, range_min: float, range_max: float,
                 presence: float = 0.8) -> Tuple[np.ndarray, np.ndarray]:
    """Median and spread per beam over all scans; NaN where a beam is valid too rarely.

    The spread is the width of the middle 90 % of the values, so that a
    single outlier does not turn a fixed part into a moving one.
    """

    field = np.asarray(ranges, dtype=float)
    valid = np.isfinite(field) & (field >= range_min) & (field <= range_max)
    field = np.where(valid, field, np.nan)
    enough = valid.mean(axis=0) >= presence
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # beams without any valid value
        median = np.where(enough, np.nanmedian(field, axis=0), np.nan)
        low, high = np.nanpercentile(field, [5.0, 95.0], axis=0)
        spread = np.where(enough, high - low, np.nan)
    return median, spread


def measuring_faults(field: np.ndarray, range_min: float, range_max: float, jump_m: float = 0.3,
                     clear_m: float = 0.08, own_m: float = 0.3) -> Dict:
    """What the sensor measures wrong while it stands still: beams that bring nothing back, and points in the air beside an edge.

    field: one row per scan, all on the same grid. ``lost`` counts only directions in which at least half of the scans saw
    something. An edge is where the surface a few beams to the left and the one to the right lie more than ``jump_m`` apart.
    Between them there is nothing, so whatever is measured there, ``clear_m`` away from both, hangs in the air. ``air`` is the
    number of such points per scan and edge, as a share of four beams, two on either side, and extended to the whole way
    between both surfaces. Nearer than ``own_m`` stand only the robot's own struts; their edges do not count.
    """

    field = np.asarray(field, dtype=float)
    beams = field.shape[1]
    median, _ = beam_medians(field, range_min, range_max, presence=0.5)
    valid = np.isfinite(field) & (field >= range_min) & (field <= range_max)
    seen = np.isfinite(median)
    with np.errstate(invalid="ignore"):
        apart = np.abs(np.roll(median, 2) - np.roll(median, -3)) > jump_m      # False where one of both saw nothing
    shares = []
    for start in np.flatnonzero(apart & ~np.roll(apart, 1) & ~np.roll(apart, 2) & ~np.roll(apart, 3)):
        length = 1
        while length <= 10 and apart[np.arange(start + length, start + length + 3) % beams].any():
            length += 1
        window = np.arange(start - 2, start + length + 3) % beams
        near, far = sorted(median[window[[0, -1]]])
        # Longer than any edge: a wall that the beams graze. The same surface on both sides: a chair leg, two edges in one.
        if length > 10 or near < own_m or far - near <= jump_m:
            continue
        values, there = field[:, window], valid[:, window]
        air = there & (values > near + clear_m) & (values < far - clear_m)
        shares.append(air.sum() / (4 * len(field) * there.mean()) * (far - near) / (far - near - 2 * clear_m))
    return {
        "lost": float(1.0 - valid[:, seen].mean()) if seen.any() else None,
        "air": float(np.mean(shares)) if shares else None,
        "edges": len(shares),
    }


def fixed_near_beams(median: np.ndarray, spread: np.ndarray, near_limit_m: float = 0.6,
                     spread_limit_m: float = 0.02) -> np.ndarray:
    """True for beams that see something near and immobile: the robot itself."""

    with np.errstate(invalid="ignore"):
        return np.isfinite(median) & (median < near_limit_m) & (spread < spread_limit_m)


def sectors_of(angles_deg: np.ndarray, flags: np.ndarray, gap_deg: float = 2.0) -> List[Sector]:
    """Contiguous sectors of flagged beams on the circle, in degrees from -180."""

    angles = np.sort((np.asarray(angles_deg, dtype=float)[np.asarray(flags, dtype=bool)] + 180.0) % 360.0 - 180.0)
    if len(angles) == 0:
        return []
    sectors: List[List[float]] = [[float(angles[0]), float(angles[0])]]
    for angle in angles[1:]:
        if angle - sectors[-1][1] > gap_deg:
            sectors.append([float(angle), float(angle)])
        else:
            sectors[-1][1] = float(angle)
    # Join a sector that crosses the seam at +-180 degrees.
    if len(sectors) > 1 and (sectors[0][0] + 360.0) - sectors[-1][1] <= gap_deg:
        sectors[-1][1] = sectors[0][1] + 360.0
        sectors.pop(0)
    return [(start, end) for start, end in sectors]


def _covered(inner: Sector, outer: Sector) -> bool:
    for shift in (-360.0, 0.0, 360.0):
        if outer[0] + shift <= inner[0] and inner[1] <= outer[1] + shift:
            return True
    return False


def _overlaps(a: Sector, b: Sector) -> bool:
    for shift in (-360.0, 0.0, 360.0):
        if a[0] <= b[1] + shift and b[0] + shift <= a[1]:
            return True
    return False


def compare_with_mask(found: Sequence[Sector], mask: Sequence[Sector]) -> Dict:
    """Which found sectors the mask hides, and which mask sectors the scan confirms."""

    return {
        "found": [
            {"start": s[0], "end": s[1], "width": s[1] - s[0], "masked": any(_covered(s, m) for m in mask)}
            for s in found
        ],
        "mask": [
            {"start": m[0], "end": m[1], "width": m[1] - m[0], "confirmed": any(_overlaps(m, s) for s in found)}
            for m in mask
        ],
    }


def _apart(a: float, b: float) -> float:
    return (a - b + 180.0) % 360.0 - 180.0


def turn_that_fits(found: Sequence[Sector], mask: Sequence[Sector], tolerance_deg: float = 2.0) -> Optional[Tuple[float, float, int]]:
    """How far the scan must be turned until the robot's own parts lie where its struts and webs are.

    Returns (turn in degrees, positive to the left; the largest remaining difference; how many of the mask's sectors fit), or None if
    fewer than two thirds of them do. The struts are the best mark there is for how the LiDAR is mounted: they never move, and the CAD
    model says where they are. They are alike on the left and on the right, so they do not tell whether the scan is mirrored.
    """

    seen = [(start + end) / 2.0 for start, end in found]
    wanted = [(start + end) / 2.0 for start, end in mask]
    best = None
    for candidate in (_apart(w, s) for w in wanted for s in seen):
        left = [min((_apart(w, s + candidate) for s in seen), key=abs) for w in wanted]
        fits = [d for d in left if abs(d) <= tolerance_deg]
        middle = sum(fits) / len(fits)
        worst = max(abs(d - middle) for d in fits)
        if best is None or (len(fits), -worst) > (best[2], -best[1]):
            best = _apart(candidate + middle, 0.0), worst, len(fits)
    return best if best is not None and 3 * best[2] >= 2 * len(wanted) else None


def nearest_target(angles_deg: np.ndarray, ranges: np.ndarray, ignore: Optional[np.ndarray] = None,
                   minimum_m: float = 0.45, maximum_m: float = 3.0,
                   window: int = 5) -> Optional[Tuple[float, float]]:
    """Bearing and distance of the nearest object, for the direction check.

    A single near beam can be noise, so the range profile is first smoothed
    with a running median over ``window`` beams.

    The robot's own parts are up to 0.39 m away from the LiDAR. Nearer than 0.45 m nothing counts, because the mask does not hide them
    before the direction is right, and until then this check is needed (first-start rehearsal, 2026-12-26).
    """

    values = np.asarray(ranges, dtype=float).copy()
    values[~np.isfinite(values) | (values < minimum_m) | (values > maximum_m)] = np.nan
    if ignore is not None:
        values[np.asarray(ignore, dtype=bool)] = np.nan
    half = window // 2
    padded = np.concatenate([values[-half:], values, values[:half]]) if half else values
    stacked = np.stack([padded[i:i + len(values)] for i in range(window)])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        enough = np.isfinite(stacked).sum(axis=0) > window // 2
        smooth = np.where(enough, np.nanmedian(stacked, axis=0), np.nan)
    if not np.isfinite(smooth).any():
        return None
    index = int(np.nanargmin(smooth))
    bearing = (float(np.asarray(angles_deg, dtype=float)[index]) + 180.0) % 360.0 - 180.0
    return bearing, float(smooth[index])
