"""How long is the way to the goal that does not lead through this narrow place?

In an invented home a gap between the leaf of a door and a coffee table lay on the shortest way, 69 cm wide. The robot is 62 cm wide. It tried
the gap for two minutes and gave up, although there was more than a metre of room on the other side of the table (calculated drive, home 1,
2026-12-29). A person would walk round the table. So such a place is closed for whoever plans the way, but only if another way is left.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

ROOM = 0.275                # m from the middle of the way to the walls of the map: a door of 0.68 m, which the map may draw 0.13 m too narrow
NEARBY = 0.60               # m: the robot, or its goal, may stand closer to something than that; then the way begins at the nearest free place


def length_of_the_way(walls: np.ndarray, cell: float, here, goal, closed=()) -> float:
    """m, inf if none is left. walls: the middle of every occupied cell of the map. closed: ((x, y), (x, y)) across every place that no longer
    counts as a way.

    Only what is on the map counts, and only the part of the plane in which there is a map. If the way is not free after all, the planner
    finds none, and the place is opened again (door_path_node).
    """

    walls = np.asarray(walls, dtype=float).reshape(-1, 2)
    if len(walls) == 0:
        return math.dist(here, goal)
    low, high = walls.min(axis=0), walls.max(axis=0)
    size = np.round((high - low) / cell).astype(int) + 1
    free = np.ones(size, dtype=bool)
    lines = [np.asarray(a) + np.linspace(0.0, 1.0, int(2 * math.dist(a, b) / cell) + 2)[:, None] * (np.asarray(b) - a) for a, b in closed]
    for points in (walls, *lines):
        i = np.round((points - low) / cell).astype(int)
        i = i[((i >= 0) & (i < size)).all(axis=1)]
        free[i[:, 0], i[:, 1]] = False
    wide = distance_transform_edt(free) * cell >= ROOM
    places = np.argwhere(wide)
    if len(places) == 0:
        return math.inf
    away = [np.hypot(*(low + places * cell - at[:2]).T) for at in (np.asarray(here, dtype=float), np.asarray(goal, dtype=float))]
    start, end = (int(a.argmin()) for a in away)
    if away[0][start] > NEARBY or away[1][end] > NEARBY:
        return math.inf
    number = np.full(size, -1)
    number[tuple(places.T)] = np.arange(len(places))
    edges = []
    for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
        a, b = number[:size[0] - dx, max(0, -dy):size[1] - max(0, dy)], number[dx:, max(0, dy):size[1] + min(0, dy)]
        both = (a >= 0) & (b >= 0)
        edges.append((a[both], b[both], np.full(int(both.sum()), cell * math.hypot(dx, dy))))
    a, b, long = (np.concatenate(part) for part in zip(*edges))
    ways = dijkstra(coo_matrix((long, (a, b)), shape=(len(places),) * 2).tocsr(), directed=False, indices=start)
    return float(ways[end] + away[0][start] + away[1][end])
