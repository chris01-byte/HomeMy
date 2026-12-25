"""Does each motor turn as it was told? Pure Python; no ROS, no Modbus.

An ESS23-RS that has switched itself off, for example because of too much
current, still answers every question and takes every command. It only stands
still, and the self-locking gear holds its wheel. The other motor went on and
turned the robot about that wheel, by 27 degrees per second at 0.2 m/s, and
the driver reported that all was well (simulation, 2026-12-25).

What a motor has to do at least follows from the slowest speed that it was
told lately. It is only judged after a time in which it can have reached that
speed, and only over a way that is long enough to be sure.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Deque, Optional, Tuple

LEFT, RIGHT, BOTH = 'left', 'right', 'both'


class FollowWatch:
    """Compare the turns of both motors with what they were told.

    ``settle_s``  after a new speed the motor has so much time to reach it: about 0.13 s until it moves (measured on Amadeus), its
                  ramp, and a reserve;
    ``turns``     so far a motor must have been told to turn before it is judged. At 0.12 m/s this takes 0.1 s, at 0.01 m/s 1.2 s;
    ``share``     so much of it is enough. A healthy motor follows exactly, or it switches itself off;
    ``span_s``    but it is judged over at least so much time, several answers.
    """

    def __init__(self, settle_s: float, turns: float = 0.25, share: float = 0.5, span_s: float = 0.12, longest_s: float = 3.0) -> None:
        for name, value in (('settle_s', settle_s), ('turns', turns), ('share', share), ('span_s', span_s), ('longest_s', longest_s)):
            if not (math.isfinite(value) and value > 0.0):
                raise ValueError(f'{name} must be positive and finite')
        if share >= 1.0:
            raise ValueError('share must be below 1')
        self.settle_s, self.turns, self.share, self.span_s, self.longest_s = settle_s, turns, share, span_s, longest_s
        self.told_rpm: Deque[Tuple[float, float, float]] = deque()          # time, left, right
        self.turned: Deque[Tuple[float, float, float]] = deque()            # time, left, right in turns

    def forget(self) -> None:
        """The counters begin anew."""

        self.turned.clear()

    def told(self, now: float, left_rpm: float, right_rpm: float) -> None:
        """Both motors have confirmed these speeds, or their stop as zeros."""

        if not self.told_rpm or self.told_rpm[-1][1:] != (left_rpm, right_rpm):
            self.told_rpm.append((now, left_rpm, right_rpm))

    def measured(self, now: float, left_turns: float, right_turns: float) -> Optional[str]:
        """The counters of both motors, in turns. Returns which motor does not follow, None: both do."""

        if self.turned and now <= self.turned[-1][0]:
            return None
        self.turned.append((now, left_turns, right_turns))
        while len(self.turned) > 1 and now - self.turned[1][0] >= self.longest_s:
            self.turned.popleft()
        while len(self.told_rpm) > 1 and now - self.told_rpm[1][0] >= self.longest_s + self.settle_s:
            self.told_rpm.popleft()
        missing = [name for name, index in ((LEFT, 1), (RIGHT, 2)) if not self._follows(now, index)]
        return BOTH if len(missing) == 2 else missing[0] if missing else None

    def _follows(self, now: float, index: int) -> bool:
        """Over the shortest time that is long enough. One that stood still long ago and turns now is not to blame."""

        for then, *turns in reversed(self.turned):
            if now - then < self.span_s:
                continue
            slowest = self._slowest(then - self.settle_s, index)
            if slowest == 0.0:
                return True                                 # going further back does not make it faster
            told = slowest * (now - then) / 60.0
            if abs(told) >= self.turns:
                return (self.turned[-1][index] - turns[index - 1]) / told >= self.share
        return True

    def _slowest(self, since: float, index: int) -> float:
        """The slowest speed told since then, 0 if it changed its direction or nothing is known about that time."""

        slowest = None
        for at, *rpm in reversed(self.told_rpm):
            speed = rpm[index - 1]
            if slowest is None or abs(speed) < abs(slowest) or speed * slowest <= 0.0:
                slowest = speed if slowest is None or speed * slowest > 0.0 else 0.0
            if slowest == 0.0 or at <= since:
                return slowest
        return 0.0
