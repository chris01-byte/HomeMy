"""The package homemy_way_search, if it is built: the two slow loops of ``true_shape``, twenty times as fast and with the same rules.

Without it numpy does them. Then an answer may take seconds on a slow computer, and meanwhile the robot drives on with what it was told before.
"""

from __future__ import annotations

import ctypes
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np

NAME = "homemy_way_search"
VERSION = 3                             # as in way_search.cpp. Built from another state of the repository, it would crash or go by other rules
MOST = 4096                             # poses of a way


class _Rules(ctypes.Structure):
    _fields_ = [(name, ctypes.c_int32) for name in ("turns", "wide_x", "wide_y", "begin_i", "begin_j", "near_square", "usual", "wide_enough",
                                                    "narrow", "first_straight", "run_up", "turn", "swing_least", "swing_turns", "askew", "felt_askew")]


def _at(array: np.ndarray, kind):
    return array.ctypes.data_as(ctypes.POINTER(kind))


class Compiled:
    def __init__(self, path: Path) -> None:
        self.path, library = path, ctypes.CDLL(str(path))
        if (version := library.homemy_way_search_version()) != VERSION:
            raise ImportError(f"{path} is version {version}, not {VERSION}: build it again")
        self._least, self._way = library.homemy_least_room, library.homemy_cheapest_way
        self._least.restype, self._way.restype = None, ctypes.c_int32

    def least_room(self, room: np.ndarray, lattice: list, offsets: np.ndarray, begins: np.ndarray, ratio: int) -> None:
        """In every place and direction the least of ``room`` and of what lies under the outline."""

        flat = [part for row in lattice for part in row]
        parts = (ctypes.POINTER(ctypes.c_uint8) * len(flat))(*(_at(part, ctypes.c_uint8) for part in flat))
        widths = np.array([part.shape[1] for part in flat], dtype=np.int32)
        self._least(parts, _at(widths, ctypes.c_int32), _at(offsets, ctypes.c_int32), _at(begins, ctypes.c_int32), len(room), ratio, *room.shape[1:],
                    _at(room, ctypes.c_uint8))

    def cheapest_way(self, room: np.ndarray, shape: tuple, stands: tuple, begins: np.ndarray, costs: np.ndarray, usual: int, price: np.ndarray,
                     price_here: np.ndarray, wanted: np.ndarray, left: np.ndarray, swing: Optional[np.ndarray], sill: Optional[np.ndarray],
                     limit: int) -> Optional[tuple]:
        """(the nodes from one of the ``begins`` to one of those wanted, what that way costs), or None: there is none for less than ``limit``."""

        from homemy_navigation import true_shape as rules
        from homemy_navigation.way_off import KEEPS

        what, cost = _Rules(*shape, *stands, round((rules.NEAR / rules.CELL) ** 2), usual, round(1000.0 * KEEPS), rules.NARROW, rules.FIRST_STRAIGHT,
                            rules.RUN_UP, rules.TURN, rules.SWING_LEAST, rules.SWING_TURNS, rules.ASKEW, rules.FELT_ASKEW), ctypes.c_int32()
        steps, longs = np.ascontiguousarray(rules.STEPS, dtype=np.int32), np.ascontiguousarray(rules.LONG, dtype=np.int32)
        prices, way = (np.ascontiguousarray(price, dtype=np.int32), np.ascontiguousarray(price_here, dtype=np.int32)), np.empty(MOST, dtype=np.int64)
        begins, costs = np.ascontiguousarray(begins, dtype=np.int32), np.ascontiguousarray(costs, dtype=np.int32)
        many = self._way(ctypes.byref(what), _at(room, ctypes.c_uint8), _at(begins, ctypes.c_int32), _at(costs, ctypes.c_int32), len(begins),
                         _at(steps, ctypes.c_int32), _at(longs, ctypes.c_int32), _at(prices[0], ctypes.c_int32), _at(prices[1], ctypes.c_int32),
                         _at(wanted.view(np.uint8), ctypes.c_uint8), _at(np.ascontiguousarray(left, dtype=np.int32), ctypes.c_int32),
                         None if swing is None else _at(swing, ctypes.c_uint8), None if sill is None else _at(sill, ctypes.c_uint8), int(limit),
                         _at(way, ctypes.c_int64), MOST, ctypes.byref(cost))
        return (way[:many].copy(), cost.value) if many > 0 else None


@lru_cache(maxsize=1)
def compiled() -> Optional[Compiled]:
    """None: it is not built here, or HOMEMY_WAY_SEARCH says "numpy". Otherwise that variable may name the library itself."""

    said = os.environ.get("HOMEMY_WAY_SEARCH", "")
    if said == "numpy":
        return None
    try:
        if said:
            return Compiled(Path(said))
        from ament_index_python.packages import get_package_prefix

        return Compiled(Path(get_package_prefix(NAME)) / "lib" / NAME / f"lib{NAME}.so")
    except Exception:                   # noqa: BLE001 - not built, or another version, or for another computer: slower, not wrong
        return None
