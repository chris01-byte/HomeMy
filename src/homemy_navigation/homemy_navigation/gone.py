"""What the saved map still shows and is not there any more.

A box stood in the hall while the map was made. Later it was gone, but the planner went on driving round it, and beside it the door rule waited
in front of a narrow place that did not exist, until the mission gave up (whole software, GitHub, 2026-12-27; 0 of 4 calculated drives arrived).
The LiDAR sees right through such a place. After some looks from two places it counts as free for whoever plans a way. The saved map stays as
it is, and the localization keeps it: what is gone does not mislead it, and a mistake here must not reach it.
"""

import math
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
from scipy.ndimage import binary_dilation, distance_transform_edt, find_objects, label


@dataclass(frozen=True)
class Config:
    """Measured on maps that were bent by up to 4 cm, with the position off by 2 cm and half a degree and leaping 4 cm now and then, one round
    through all rooms: 80 to 95 of 100 cells of the boxes went, and 0 to 43 of 4000 to 5000 cells that are still there. The same with a LiDAR
    that measures points in the air beside edges and loses 5 of 100 beams (calculated, 2026-12-27)."""

    far: float = 2.5            # m: with 4 m three times as many cells went by mistake
    near: float = 0.30          # m: closer than that the robot itself is
    beside: float = 0.12        # m: a point of the scan so near says that something is still there, ...
    rather: float = 0.03        # ... but only of what lies nearest to it on the map, and so much further: a box stood at a wall that stays
    beyond: float = 0.12        # m: so far behind it the beams have to end. If it only seems to be so near, their ends still show it
    beams: float = 0.7          # so many of those that meet the place have to come back; a real LiDAR loses some
    looks: int = 10             # so often from two places ...
    apart: float = 0.40         # m between them
    looks_from_one: int = 15    # ... or so often from one, where the robot stands and waits
    back: int = 3               # so often it has to be seen there again
    doubt: int = 4              # and what has come back needs so many times the looks: glass shows itself only from right in front
    small: float = 0.80         # m from corner to corner: what stands free on the map and is no bigger can have been carried away (doubt_small)
    lately: int = 600           # looks, one a second: not while the robot has seen it in the last ten minutes


class Gone:
    """Keeps count for every occupied cell of one map."""

    def __init__(self, data, width: int, height: int, resolution: float, origin: Tuple[float, float], config: Config = Config(),
                 occupied: int = 65) -> None:
        self.config, self.resolution, self.origin, self.width, self.height = config, resolution, np.asarray(origin, dtype=float), width, height
        self.grid = np.asarray(data, dtype=np.int8).reshape(height, width)
        self.rows, self.columns = np.nonzero(self.grid >= occupied)
        self.cells = self.origin + (np.stack([self.columns, self.rows], axis=1) + 0.5) * resolution
        self.to_the_nearest = distance_transform_edt(self.grid < occupied) * resolution
        self.looks = np.zeros(len(self.cells), dtype=np.int16)
        self.first = np.full((len(self.cells), 2), np.nan)              # from here it was seen through for the first time ...
        self.twice = np.zeros(len(self.cells), dtype=bool)              # ... and from another place as well
        self.missed = np.zeros(len(self.cells), dtype=np.int16)         # so often the LiDAR could see that far, and nothing showed it
        self.again = np.zeros(len(self.cells), dtype=np.int16)
        self.need = np.ones(len(self.cells), dtype=np.int16)            # so many times the usual looks
        self.gone = np.zeros(len(self.cells), dtype=bool)
        self.ever = np.zeros(len(self.cells), dtype=bool)               # told to the others at some time
        self.count, self.seen_at = 0, np.full(len(self.cells), -config.lately, dtype=np.int64)     # looks so far, and at which of them it was last seen
        self.doubted = np.zeros(len(self.cells), dtype=bool)            # it may have been carried away: whoever plans a way goes and looks
        self.closed = np.zeros(self.grid.shape, dtype=bool)             # places that the robot leaves alone for now (close) ...
        self.ever_closed = self.closed.copy()                           # ... or did at some time

    def look(self, eye, angle_min: float, step: float, ranges: np.ndarray) -> bool:
        """One scan from a position that is sure. eye: x, y of the LiDAR on the map, angle_min: direction of the first beam on the map.
        Has anything changed?"""

        self.count += 1
        eye, ranges, c = np.asarray(eye, dtype=float), np.asarray(ranges, dtype=float), self.config
        rays = self.cells - eye
        far = np.hypot(rays[:, 0], rays[:, 1])
        at = np.flatnonzero((far > c.near) & (far < c.far))
        if len(at) == 0:
            return False
        rays, far, full = rays[at], far[at], round(2.0 * math.pi / step)
        beam = np.round((np.arctan2(rays[:, 1], rays[:, 0]) - angle_min) / step).astype(int)
        wide = np.ceil((0.5 * self.resolution / far) / step).astype(int)            # so many beams to each side meet the cell
        nearest, beams = np.full(len(at), np.inf), np.zeros(len(at), dtype=int)
        for k in range(-int(wide.max()), int(wide.max()) + 1):
            i = (beam + k) % full
            seen = np.where((i < len(ranges)) & (np.abs(k) <= wide), ranges[np.minimum(i, len(ranges) - 1)], np.nan)
            nearest, beams = np.fmin(nearest, seen), beams + np.isfinite(seen)
        known = beams > c.beams * (2 * wide + 1)                        # where hardly a beam came back nobody knows
        through, in_sight = known & (nearest > far + c.beyond), known & (nearest > far)
        angles = angle_min + np.arange(len(ranges)) * step
        valid = np.isfinite(ranges) & (ranges > 0.0)
        there = self._near(eye + ranges[valid, None] * np.stack([np.cos(angles[valid]), np.sin(angles[valid])], axis=1), at)
        before = int(self.gone.sum())
        self.looks[at[there]], self.missed[at[there]], self.twice[at[there]], self.first[at[there]] = 0, 0, False, np.nan
        self.again[at[there]] += self.gone[at[there]]
        came_back = at[there][self.again[at[there]] >= c.back]
        changed = bool(self.gone[came_back].any() or self.doubted[at[there]].any())
        self.doubted[at[there]], self.seen_at[at[there]] = False, self.count
        self.gone[came_back], self.again[came_back], self.need[came_back] = False, 0, c.doubt
        i = at[through & ~there]
        new = np.isnan(self.first[i, 0])
        self.first[i[new]] = eye
        self.twice[i] |= np.hypot(*(self.first[i] - eye).T) > c.apart
        self.looks[i] = np.minimum(self.looks[i] + 1, 1000)
        self.again[i] = 0
        self.gone[i] |= (self.looks[i] >= c.looks * self.need[i]) & self.twice[i] | (self.looks[i] >= c.looks_from_one * self.need[i])
        i = at[in_sight & ~there]
        self.missed[i] = np.minimum(self.missed[i] + 1, 1000)
        self._with_the_rest(i[(self.missed[i] >= c.looks_from_one * self.need[i]) & ~self.gone[i]])
        return changed or int(self.gone.sum()) != before

    def doubt_small(self) -> bool:
        """There is no way with all that the map shows. What is small, stands free on it and has not been seen lately may have been carried away: it
        does not count for whoever plans a way, until the LiDAR sees it there. Has anything changed?

        A globe stood behind a double door while the map was made. Later it was gone, and boxes stood beside its place. Between both there was no
        way, and the robot never came so near that it could have seen through the globe: 0 of 12 orders arrived (home w1_6 of an independent
        agent, whole software, 2026-12-30).
        """

        occupied = np.zeros(self.grid.shape, dtype=bool)
        occupied[self.rows, self.columns] = True
        things, _ = label(binary_dilation(occupied, np.ones((3, 3))), np.ones((3, 3)))          # up to two free cells between them do not part it
        across = np.array([math.hypot(*(s.stop - s.start - 2 for s in part)) * self.resolution for part in find_objects(things)])
        small = across[things[self.rows, self.columns] - 1] <= self.config.small
        new = small & ~self.gone & ~self.doubted & (self.count - self.seen_at >= self.config.lately)
        self.doubted |= new
        return bool(new.any())

    @property
    def away(self) -> np.ndarray:
        """These cells do not count for whoever plans a way."""

        return self.gone | self.doubted

    def _with_the_rest(self, i: np.ndarray) -> None:
        """What stands right in front of the wall is never seen through from beside it. It goes with what it touches: a box goes as a whole."""

        mark = np.zeros((self.height + 4, self.width + 4), dtype=bool)
        mark[self.rows[self.gone] + 2, self.columns[self.gone] + 2] = True
        while len(i):
            touches = np.any([mark[self.rows[i] + 2 + dy, self.columns[i] + 2 + dx] for dy in range(-2, 3) for dx in range(-2, 3)], axis=0)
            if not touches.any():
                return
            self.gone[i[touches]] = True
            mark[self.rows[i[touches]] + 2, self.columns[i[touches]] + 2] = True
            i = i[~touches]

    def _near(self, points: np.ndarray, at: np.ndarray) -> np.ndarray:
        """Which of these cells are what a point of the scan shows?"""

        reach = int(math.ceil(self.config.beside / self.resolution))
        mark = np.zeros((self.height + 2 * reach, self.width + 2 * reach), dtype=bool)
        i = np.floor((points - self.origin) / self.resolution).astype(int)
        i = np.unique(i[(i[:, 0] >= 0) & (i[:, 1] >= 0) & (i[:, 0] < self.width) & (i[:, 1] < self.height)], axis=0)
        upto = np.minimum(self.to_the_nearest[i[:, 1], i[:, 0]] + self.config.rather, self.config.beside)
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                so_far = i[math.hypot(dx, dy) * self.resolution <= upto + 1e-6]
                mark[so_far[:, 1] + reach + dy, so_far[:, 0] + reach + dx] = True
        return mark[self.rows[at] + reach, self.columns[at] + reach]

    def close(self, lines) -> bool:
        """lines: ((x, y), (x, y)) across places that the robot leaves alone for now, because another way leads there (door_path.py). For whoever
        plans a way they count as walls, until this is called without them. Has anything changed?"""

        closed = np.zeros_like(self.closed)
        for a, b in lines:
            a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
            points = a + np.linspace(0.0, 1.0, int(2 * math.dist(a, b) / self.resolution) + 2)[:, None] * (b - a)
            i = np.floor((points - self.origin) / self.resolution).astype(int)
            i = i[((i >= 0) & (i < (self.width, self.height))).all(axis=1)]
            closed[i[:, 1], i[:, 0]] = True
        changed = bool((closed != self.closed).any())
        self.closed, self.ever_closed = closed, self.ever_closed | closed
        return changed

    @property
    def told(self) -> bool:
        """There is something to tell, or was."""

        return bool(self.ever.any() or self.ever_closed.any())

    def walls(self) -> np.ndarray:
        """The middle of every cell that counts as occupied now."""

        rows, columns = np.nonzero(self.closed)
        return np.vstack([self.cells[~self.away], self.origin + (np.stack([columns, rows], axis=1) + 0.5) * self.resolution])

    def free(self) -> np.ndarray:
        """[x, y]: where the map shows free floor now, not where it knows nothing."""

        free = (self.grid >= 0) & (self.grid < 65)
        free[self.rows[self.away], self.columns[self.away]] = True
        return (free & ~self.closed).T

    def update(self) -> Optional[tuple]:
        """(column, row, cells): the piece of the map around all that is gone or closed, or was for a while, as it counts now. None if nothing
        ever was."""

        self.ever |= self.away
        if not self.told:
            return None
        rows, columns = np.nonzero(self.ever_closed)
        rows, columns = np.r_[rows, self.rows[self.ever]], np.r_[columns, self.columns[self.ever]]
        top, left = int(rows.min()), int(columns.min())
        piece = self.grid[top:int(rows.max()) + 1, left:int(columns.max()) + 1].copy()
        piece[self.rows[self.away] - top, self.columns[self.away] - left] = 0
        piece[self.closed[top:top + piece.shape[0], left:left + piece.shape[1]]] = 100
        return left, top, piece
