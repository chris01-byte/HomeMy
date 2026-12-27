"""Short ways to a position instead of a speed. Pure Python; no ROS, no Modbus.

A motor that was told a speed keeps it until it is told to stop. When the
computer died, the USB plug came off or the bus broke, the robot rolled on
until somebody pressed the emergency stop. A motor that was told to go to a
position stops there by itself. So it gets a position a little ahead, at the
speed that it shall have, and the next one before it has to brake for the
last. As long as they keep coming it turns evenly; the owner measured it on a
real ESS23-RS (tools/radmotortest, 2026-12-26).

The speed follows from the register, the position is only how far the motor may
go without hearing from anybody. How far is that?

- ``lead_s`` at the told speed.
- When it shall get slower, the way that it needs for that comes on top:
  otherwise the position lies closer than it can brake, and it would run past
  it and come back. It hears the new speed only after ``react_s``, and one that
  was told a moment ago has not arrived yet. So the fastest speed of the last
  ``react_s`` and one ramp counts.

A wheel that shall turn the other way is stopped first and begins anew when it
stands, and the other wheel with it (drivebase_node.py). What the motor makes of
a position behind it, the manual does not say.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Deque, Tuple


class WheelSteps:
    """The positions of one motor. Speeds are those of the motor in rpm, with its own sign; positions are its own counts."""

    def __init__(self, counts_per_turn: float, lead_s: float, react_s: float, ramp_s: float) -> None:
        for name, value in (('counts_per_turn', counts_per_turn), ('lead_s', lead_s), ('react_s', react_s), ('ramp_s', ramp_s)):
            if not (math.isfinite(value) and value > 0.0):
                raise ValueError(f'{name} must be positive and finite')
        self.per_s = counts_per_turn / 60.0             # counts per second at 1 rpm
        self.lead_s, self.react_s, self.ramp_s = lead_s, react_s, ramp_s
        self.told_rpm: Deque[Tuple[float, float]] = deque([(-math.inf, 0.0)])

    @property
    def rpm(self) -> float:
        """What it was told last."""

        return self.told_rpm[-1][1]

    @property
    def since(self) -> float:
        """And when."""

        return self.told_rpm[-1][0]

    def told(self, now: float, rpm: float) -> None:
        """It has confirmed this speed, or its stop as zero."""

        if rpm != self.rpm:
            self.told_rpm.append((now, rpm))
        while len(self.told_rpm) > 1 and self.told_rpm[1][0] < now - 2.0:
            self.told_rpm.popleft()

    def way(self, now: float, rpm: float) -> float:
        """So many counts it may go on from where it is now, always positive."""

        return self.per_s * (abs(rpm) * self.lead_s + max(0.0, self._faster(now, rpm) - abs(rpm)) * (self.react_s + self.ramp_s / 2.0))

    def target(self, now: float, position: int, read_at: float, rpm: float) -> int:
        """Where it may go, in the counts of the motor. ``position`` was read at ``read_at``."""

        forwards = 1 if rpm > 0.0 else -1
        since = min(max(0.0, now - read_at), self.lead_s)
        return position + forwards * round(self._faster(now, rpm) * self.per_s * since + self.way(now, rpm))

    def brakes_after_s(self) -> float:
        """So long after an order the motor certainly has not begun to brake for its position."""

        return self.lead_s - self.ramp_s / 2.0

    def stands_after_s(self, now: float, rpm: float) -> float:
        """So long after an order it stands at the latest, whatever happens to the computer."""

        return self.way(now, rpm) / (abs(rpm) * self.per_s) + self.ramp_s

    def _faster(self, now: float, rpm: float) -> float:
        """The fastest speed in this direction that it may still have, 0 if it stood or turned the other way."""

        forwards, fastest = 1.0 if rpm > 0.0 else -1.0, 0.0
        for at, told in reversed(self.told_rpm):
            fastest = max(fastest, told * forwards)
            if at <= now - self.react_s - self.ramp_s:
                break
        return fastest
