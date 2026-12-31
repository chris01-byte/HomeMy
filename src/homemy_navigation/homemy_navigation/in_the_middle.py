"""Moves a path away from what stands beside it, where there is room on the other side.

The planner knows the robot as a circle of 26 cm, and its path went 32 cm past the end of a door leaf, although 38 were free. With its arms
the robot needs 31 cm, and the motion gate wants 3 more. It followed that path to the centimetre, stopped there, went back, and tried the
same again until the order ended (calculated drive, invented home 84, 2026-12-29). Doors have a measured line of their own (door_line.py);
this is for everything else.
"""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

WANTED = 0.39               # m beside the path: so much the robot needs to turn there, with what the motion gate keeps free and the noise
ASIDE, GRID = 0.15, 0.01    # m: so far to each side is searched, and how finely
STEEPEST = 1                # steps of GRID to the side from one point of the path to the next, 5 cm further: 11 degrees. Beside a wall a robot
                            # that turns more swings a rear corner towards it
IN_THE_WAY = 0.26           # m: what is nearer than that to the path stands in the way of the planner's circle. It may be somebody: then the robot waits
BEND, MOVE = 0.5, 0.02      # price of 1 cm more to the side than the point before, and of being 1 cm off the path; a missing cm costs 1; all squared
ENOUGH = 0.36               # m from what one view alone has shown: there the robot can turn, and more is not asked for
PERHAPS = 3.0               # a cm nearer to what one view alone has shown counts as so many missing ones
WORTH = 0.01                # m: for less than that the path stays as it is


def to_the_middle(path: np.ndarray, things: np.ndarray, fixed: np.ndarray, perhaps: np.ndarray = np.empty((0, 2)),
                  start: float = 0.0, straight: int = 1) -> np.ndarray:
    """path: points 5 cm apart. things: what stands there, as points. fixed: which points of the path must stay, one truth value for each.
    perhaps: what one view alone has shown. It moves no path, and hardly any nearer to it.
    start: so far to the left of the beginning the robot is, m: from there it goes on. straight: and so for the first points.

    The very same path if nothing is to be gained."""

    if len(path) < 6 or len(things) == 0:
        return path
    ahead = path[np.minimum(np.arange(len(path)) + 3, len(path) - 1)] - path[np.maximum(np.arange(len(path)) - 3, 0)]
    long = np.hypot(ahead[:, 0], ahead[:, 1])
    left = np.stack([-ahead[:, 1], ahead[:, 0]], axis=1) / np.maximum(long, 1e-9)[:, None]
    aside = np.arange(-ASIDE, ASIDE + 1e-9, GRID)
    middle = len(aside) // 2
    places = path[:, None] + aside[None, :, None] * left[:, None]
    room = np.minimum(cKDTree(things).query(places, distance_upper_bound=WANTED)[0], WANTED)
    if room[:, middle].min() < IN_THE_WAY:
        return path
    short = 100.0 * (WANTED - room)
    price = short ** 2 + MOVE * (100.0 * aside) ** 2
    if len(perhaps):
        there = np.minimum(cKDTree(perhaps).query(places, distance_upper_bound=WANTED)[0], ENOUGH)
        price += (PERHAPS * 100.0 * np.maximum(0.0, there[:, [middle]] - there)) ** 2
    fixed, here = np.asarray(fixed, dtype=bool) | (long < 0.05), middle + round(max(-ASIDE, min(ASIDE, start)) / GRID)
    price[fixed[:, None] & (np.arange(len(aside)) != middle)] = np.inf
    first = np.flatnonzero(~fixed[:straight])
    price[first[:, None], np.flatnonzero(np.arange(len(aside)) != here)] = np.inf
    best, came = price[0].copy(), np.zeros((len(path), len(aside)), dtype=int)
    for i in range(1, len(path)):
        # For every place here: from which place before is it cheapest?
        options = np.full((2 * STEEPEST + 1, len(aside)), np.inf)
        for k, step in enumerate(range(-STEEPEST, STEEPEST + 1)):
            before = best[max(0, -step):len(aside) - max(0, step)]
            options[k, max(0, step):len(aside) + min(0, step)] = before + BEND * (100.0 * GRID * step) ** 2
        k = options.argmin(axis=0)
        came[i], best = np.arange(len(aside)) - (k - STEEPEST), options[k, np.arange(len(aside))] + price[i]
    if not np.isfinite(best.min()):
        return path
    at = [int(best.argmin())]
    for i in range(len(path) - 1, 0, -1):
        at.append(int(came[i, at[-1]]))
    at = np.array(at[::-1])
    if (short[:, middle] - short[np.arange(len(path)), at])[straight:].max(initial=0.0) < 100.0 * WORTH:
        return path
    moved = aside[at]
    moved[1:-1] = (moved[:-2] + 2.0 * moved[1:-1] + moved[2:]) / 4.0            # without the steps of the grid
    moved[fixed] = 0.0
    return path + moved[:, None] * left
