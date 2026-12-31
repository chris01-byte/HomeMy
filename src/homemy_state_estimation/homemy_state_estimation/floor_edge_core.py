"""Edges on the floor that the drive wheels have climbed, felt by the gyro. Pure Python; no ROS.

Why: nobody sees a threshold of 5 mm. The casters, 24 cm behind the drive wheels, climb it only square: at any slant it turns the robot square, its
wheels do not notice, and if it steers against that it jams (docs/decisions/2026-12-30-the-wheels-feel-the-threshold.md). But the drive wheels roll
over the same edge first. One of them on 5 mm tilts the robot by 0.7 degrees to the side, both together by 1.2 degrees backwards.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, NamedTuple, Optional, Tuple


AXES = "xyz"


@dataclass(frozen=True)
class FloorEdgeConfig:
    wheel_separation_m: float = 0.3994       # between the middles of the drive wheels (homemy_drivebase)
    casters_behind_m: float = 0.2406         # so far behind them the casters stand on the floor
    least_roll_rad: float = 0.006            # less than that to the side is no wheel on an edge: 2.3 mm
    least_pitch_rad: float = 0.010           # and backwards or forwards: 2.4 mm
    settled_radps: float = 0.015             # tilting no faster than that ...
    settled_s: float = 0.10                  # ... for so long it has come to rest, on the edge or behind it
    level_again_m: float = 0.45              # so far behind the last change all four wheels stand on the same floor
    level_time_constant_s: float = 4.0       # the gyro drifts, and so does what it takes for level
    bias_after_s: float = 1.0                # so long the wheels have to stand for the zero of the gyro
    bias_time_constant_s: float = 5.0
    holds: float = 0.6                       # it takes so much less for the tilt to end than for it to begin
    apart_m: float = 0.05                    # nearer to each other the same wheel climbs no two edges: jammed at one the robot rocks to and fro
    moved_by_hand_radps: float = 0.03        # its wheels stand, and yet it tilts: nothing to learn from

    def validate(self) -> None:
        for name, value in vars(self).items():
            if not (math.isfinite(value) and value > 0.0):
                raise ValueError(f"{name} must be positive and finite")


class FloorEdge(NamedTuple):
    """A drive wheel has just climbed an edge."""

    stamp_s: float                           # when it was right above it
    wheel: int                               # 1: the left one, -1: the right one
    height_m: float


def axes_of(yaw_axis: str, yaw_sign: float, forward_axis: str, forward_sign: float) -> Tuple[tuple, tuple]:
    """(where the robot looks, where its left side is), each as a direction in the axes of the sensor."""

    if yaw_axis == forward_axis or yaw_axis not in AXES or forward_axis not in AXES or abs(forward_sign) != 1.0:
        raise ValueError("forward_axis must be x, y, or z, another one than yaw_axis, and forward_sign +1 or -1")
    up, ahead = ([sign * (k == AXES.index(axis)) for k in range(3)] for axis, sign in ((yaw_axis, yaw_sign), (forward_axis, forward_sign)))
    return tuple(ahead), tuple(up[(k + 1) % 3] * ahead[(k + 2) % 3] - up[(k + 2) % 3] * ahead[(k + 1) % 3] for k in range(3))


class FloorEdges:
    """``on_wheel`` and ``on_imu`` with what the odometry and the gyro say, in the axes of the robot: roll > 0 lifts its left side, pitch > 0 lowers
    its nose."""

    def __init__(self, config: FloorEdgeConfig = FloorEdgeConfig()) -> None:
        config.validate()
        self.config = config
        self.bias: Optional[Tuple[float, float]] = None
        self._learned = 0                                               # from so many samples
        self.tilt = (0.0, 0.0)                                          # what the gyro has added up, rad
        self.level: Optional[Tuple[float, float]] = None                # the same on a floor without edges
        self.higher = (0, 0)                                            # is the left drive wheel higher than the casters, and the right one? 1, 0, -1
        self.way = 0.0                                                  # m, forwards
        self._changed_at = -math.inf                                    # way at the last change of ``higher``
        self._told_at: Dict[int, float] = {}                            # and where it has told of each wheel last
        self._speed = 0.0
        self._still_since: Optional[float] = None
        self._last: Optional[float] = None
        self._smooth = (0.0, 0.0)
        self._calm_since: Optional[float] = None

    def on_wheel(self, stamp_s: float, linear_mps: float, angular_radps: float) -> None:
        if not all(math.isfinite(v) for v in (stamp_s, linear_mps, angular_radps)):
            self._speed, self._still_since = 0.0, None
            return
        self._speed = linear_mps
        still = abs(linear_mps) <= 0.005 and abs(angular_radps) <= 0.005
        self._still_since = None if not still else stamp_s if self._still_since is None else self._still_since

    def feels(self, now_s: float) -> bool:
        """It knows the zero of the gyro, and the gyro has just told something: an edge would not go unnoticed."""

        return self.bias is not None and self._last is not None and abs(now_s - self._last) < 0.5

    def tilt_deg(self) -> Tuple[float, float]:
        """How far its left side is up and its nose down, against the level floor: for whoever checks by hand how the sensor sits (step I3)."""

        level = self.level or self.tilt
        return tuple(round(math.degrees(a - b), 2) for a, b in zip(self.tilt, level))

    def on_imu(self, stamp_s: float, roll_radps: float, pitch_radps: float) -> List[FloorEdge]:
        """One sample. Returns what the drive wheels have just climbed."""

        c, rates = self.config, (roll_radps, pitch_radps)
        if not all(math.isfinite(v) for v in (stamp_s, *rates)):
            return []
        span, self._last = None if self._last is None else stamp_s - self._last, stamp_s
        if span is None or not 0.0 < span <= 0.2:                       # nobody knows how it has tilted meanwhile
            self.level = self._calm_since = None
            return []
        if self._still_since is not None and stamp_s - self._still_since >= c.bias_after_s and max(map(abs, rates)) < c.moved_by_hand_radps:
            self._learned += 1
            old, part = self.bias or rates, max(1.0 / self._learned, min(1.0, span / c.bias_time_constant_s))
            self.bias = old[0] + part * (rates[0] - old[0]), old[1] + part * (rates[1] - old[1])
        if self.bias is None:
            return []
        rates = rates[0] - self.bias[0], rates[1] - self.bias[1]
        self.tilt = self.tilt[0] + rates[0] * span, self.tilt[1] + rates[1] * span
        self.way += abs(self._speed) * span
        self._smooth = 0.8 * self._smooth[0] + 0.2 * rates[0], 0.8 * self._smooth[1] + 0.2 * rates[1]
        if math.hypot(*self._smooth) > c.settled_radps:
            self._calm_since = None
            return []
        self._calm_since = stamp_s if self._calm_since is None else self._calm_since
        return self._at_rest(span) if stamp_s - self._calm_since >= c.settled_s else []

    def _at_rest(self, span: float) -> List[FloorEdge]:
        c = self.config
        if self.level is None or self.way - self._changed_at > c.level_again_m:
            self.level = self.tilt if self.level is None or self.higher != (0, 0) else self.level
            self.higher = 0, 0
        roll, pitch = self.tilt[0] - self.level[0], self.tilt[1] - self.level[1]
        now = self._which_is_higher(roll, pitch)
        if now == self.higher:
            if now == (0, 0):
                part = min(1.0, span / c.level_time_constant_s)
                self.level = self.level[0] + part * roll, self.level[1] + part * pitch
            return []
        before, self.higher, self._changed_at = self.higher, now, self.way
        if self._speed <= 0.0:
            return []                                                   # backwards the casters came first
        height, told = abs(roll) * c.wheel_separation_m if abs(roll) >= c.least_roll_rad else abs(pitch) * c.casters_behind_m, []
        for wheel, a, b in zip((1, -1), before, now):
            if b == 1 and a < 1 and self.way - self._told_at.get(wheel, -math.inf) > c.apart_m:
                self._told_at[wheel] = self.way
                told.append(FloorEdge(self._calm_since, wheel, height))
        return told

    def _which_is_higher(self, roll: float, pitch: float) -> Tuple[int, int]:
        """(left, right): one of them alone tilts it to the side, and hardly backwards or forwards."""

        c, left_up, right_up = self.config, *self.higher
        if abs(roll) >= c.least_roll_rad * (c.holds if left_up != right_up else 1.0):
            left = roll > 0.0
            if pitch > 0.12 * abs(roll) and self.higher != (1, 1):      # the nose is lower: the other one stands lower than the casters
                return (0, -1) if left else (-1, 0)
            return (1, 0) if left else (0, 1)
        least = c.least_pitch_rad * (c.holds if left_up == right_up != 0 else 1.0)
        if pitch <= -least:
            return 1, 1
        return (-1, -1) if pitch >= least else (0, 0)
